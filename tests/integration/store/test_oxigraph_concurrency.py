"""Writers, a second process and a drop under a read on Oxigraph (second-store D-2 to D-4)."""

import sys
import threading
from pathlib import Path

import anyio
import pytest
from rdflib import Literal

from rdf_persistence.core.domain.exceptions import DatabaseGone
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.testkit.store_conformance import GUARDED_BUMP, INSERT, A, G, P, triple_text
from tests.integration.store.test_oxigraph_query_within import SLOW, slow_database

DIRECTORY = ("rp-aggregate-store", "An Oxigraph database is a directory")
pytestmark = pytest.mark.spec(*DIRECTORY, confidence="high")

OBJECTS = "SELECT ?o WHERE { GRAPH ?g { ?s ?p ?o } }"
SECOND_PROCESS = """
import sys, anyio
from pathlib import Path
from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore

async def main():
    async with OxigraphStore(Path(sys.argv[1])) as store:
        if sys.argv[2:] == ["drop"]:
            await store.drop_dataset("t-1")
        else:
            await store.query("t-1", "ASK {}")

try:
    anyio.run(main)
except Exception as error:
    print(f"{type(error).__name__}: {error}")
"""


def bump(new: str) -> str:
    return fill(
        GUARDED_BUMP,
        graph=term(G),
        s=term(A),
        p=term(P),
        new=term(Literal(new)),
        expected=term(Literal("old")),
    )


@pytest.mark.spec(
    "rp-aggregate-store",
    "The Oxigraph store passes the same contract",
    "two writers on one version",
)
async def test_of_guarded_writers_on_one_version_exactly_one_applies(oxigraph_store):
    for round_ in range(10):
        dataset = f"t-{round_}"
        await oxigraph_store.create_dataset(dataset)
        await oxigraph_store.update(dataset, triple_text(INSERT, Literal("old")))
        async with anyio.create_task_group() as writers:
            for writer in range(20):
                writers.start_soon(oxigraph_store.update, dataset, bump(f"new-{writer}"))
        values = [str(row.o) for row in await oxigraph_store.query(dataset, OBJECTS)]
        assert len(values) == 1, f"round {round_}: {len(values)} writers applied"
        assert values[0].startswith("new-"), f"round {round_}: none applied"


@pytest.mark.spec(*DIRECTORY, "a second process on the same directory")
@pytest.mark.parametrize("member", ["query", "drop"])
async def test_a_second_process_is_refused_naming_the_directory(
    oxigraph_store, tmp_path: Path, member
):
    await oxigraph_store.create_dataset("t-1")
    root = tmp_path / "oxigraph"
    with anyio.fail_after(60):
        child = await anyio.run_process([sys.executable, "-c", SECOND_PROCESS, str(root), member])
    answered = child.stdout.decode()
    assert answered.startswith("StoreUnavailable:"), answered
    assert str(root / "t-1") in answered, "the directory is named"
    assert [path.name for path in root.iterdir()] == ["t-1"], "nothing is renamed"
    await oxigraph_store.update("t-1", triple_text(INSERT, Literal("kept")))


async def test_a_damaged_database_is_still_dropped(oxigraph_store, tmp_path: Path):
    generation = tmp_path / "oxigraph" / "t-1" / "0"
    generation.mkdir(parents=True)
    (generation / "CURRENT").write_bytes(b"\x00garbage")
    await oxigraph_store.drop_dataset("t-1")
    assert await oxigraph_store.list_datasets() == []


@pytest.mark.slow
@pytest.mark.spec(*DIRECTORY, "a dropped database is not listed")
async def test_a_database_dropped_under_a_query_is_not_listed(oxigraph_store, monkeypatch):
    dataset = await slow_database(oxigraph_store)
    looked_up, answered = threading.Event(), []
    look_up = oxigraph_store._store

    def signalled(name: str):
        store = look_up(name)
        looked_up.set()
        return store

    monkeypatch.setattr(oxigraph_store, "_store", signalled)

    async def read() -> None:
        answered.extend(await oxigraph_store.query(dataset, SLOW))

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(read)
        assert await anyio.to_thread.run_sync(looked_up.wait, 10), "the query has the database"
        await oxigraph_store.drop_dataset(dataset)
        assert await oxigraph_store.list_datasets() == []
        await oxigraph_store.create_dataset(dataset)
        assert not answered, "the query was still running under the drop"
    assert len(answered) == 1, "the query ends without error"
    assert await oxigraph_store.list_datasets() == [dataset], "the name is created again"


async def test_an_update_that_waits_behind_a_drop_is_gone(oxigraph_store, tmp_path, monkeypatch):
    await oxigraph_store.create_dataset("t-1")
    dropping, go_on = threading.Event(), threading.Event()
    rename = Path.rename

    def held(path: Path, target: Path) -> Path:
        dropping.set()
        go_on.wait(10)
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", held)

    async def update() -> None:
        with pytest.raises(DatabaseGone):
            await oxigraph_store.update("t-1", triple_text(INSERT, Literal("late")))

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(oxigraph_store.drop_dataset, "t-1")
        assert await anyio.to_thread.run_sync(dropping.wait, 10), "the drop holds the database"
        tasks.start_soon(update)
        await anyio.wait_all_tasks_blocked()
        go_on.set()
    assert list((tmp_path / "oxigraph").iterdir()) == [], "nothing written to the dropped tree"
