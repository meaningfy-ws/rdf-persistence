"""INV-1: a commit of several aggregates of one tenant applies every change or none, and a stale
version refuses it (assurance-retrofit)."""

import asyncio

import pytest
from hypothesis import given
from hypothesis import strategies as st
from icontract import ViolationError

from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.persistence.services.write_request import at_version
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import book_iri
from tests.unit.persistence.conftest import CommitParts
from tests.unit.persistence.dependent_helpers import (
    A1,
    R1,
    audit,
    iri,
    is_stored,
    new_store,
    opened,
    result,
)

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Several aggregates of one tenant commit atomically"
)

BOOK = book_iri(1)


async def _quads(store) -> set[bytes]:
    return set((await store.export_quads(FAKE_DATABASE)).splitlines())


async def _collect(tx, changes: list[tuple[str, str]], seeded: dict, wrote: dict) -> None:
    for kind, root in changes:
        if kind == "add":
            wrote[root] = await tx.add_graph(root, audit(root))
        elif kind == "replace":
            wrote[root] = await tx.replace_graph(root, audit(root), seeded[root])
        else:
            await tx.remove(root, seeded[root])


async def _take(other, root: str, seeded: dict) -> None:
    """Another writer makes the root stale (a stored one) or taken (one to be added)."""
    if root in seeded:
        await other.replace_graph(root, audit(root), seeded[root])
    else:
        await other.add_graph(root, audit(root))


async def _commit_a_batch(kinds: list[str], spoiled: int | None) -> None:
    """One transaction of ``kinds``; before it commits, another session takes the root ``spoiled``."""
    store = await new_store()
    roots = [iri("audits", n) for n in range(1, len(kinds) + 1)]
    changes = list(zip(kinds, roots, strict=True))
    seeded, wrote, before = {}, {}, set()
    async with opened(store, links=()) as session, opened(store, "bob", links=()) as other:
        for kind, root in changes:
            if kind != "add":
                seeded[root] = await session.add_graph(root, audit(root))

        async def commit() -> None:
            async with session.transaction() as tx:
                await _collect(tx, changes, seeded, wrote)
                if spoiled is not None:
                    await _take(other, roots[spoiled], seeded)
                before.update(await _quads(store))

        if spoiled is not None:
            with pytest.raises(Conflict):
                await commit()
            assert await _quads(store) == before, "a refused commit changes nothing"
            return
        await commit()
        for kind, root in changes:
            if kind == "remove":
                assert not await is_stored(session, root), f"{root} is removed"
            else:
                assert (await session.get_graph(root))[2] == wrote[root], f"{root} is written"


@given(
    batch=st.lists(st.sampled_from(["add", "replace", "remove"]), min_size=1, max_size=4).flatmap(
        lambda kinds: st.tuples(
            st.just(kinds), st.none() | st.integers(min_value=0, max_value=len(kinds) - 1)
        )
    )
)
def test_a_batch_applies_whole_or_not_at_all(batch):
    asyncio.run(_commit_a_batch(*batch))


@pytest.mark.spec("rp-aggregate-store", "Deleting a whole deletes its dependent parts")
async def test_a_part_changed_between_discovery_and_commit_refuses_the_removal():
    store = await new_store()
    async with opened(store) as session, opened(store, "bob") as other:
        whole = await session.add_graph(A1, audit(A1))
        part = await session.add_graph(R1, result(R1, A1))
        before: set[bytes] = set()

        async def change_the_part() -> None:  # after the cascade read it, before the request
            await other.replace_graph(R1, result(R1, A1), part)
            before.update(await _quads(store))

        store.before_update = change_the_part
        with pytest.raises(Conflict):
            await session.remove(A1, whole)

        assert await _quads(store) == before, "neither the whole nor the part is removed"


def test_a_change_without_the_guard_of_the_version_read_breaks_inv_1(commit_parts: CommitParts):
    ledger = commit_parts.ledger
    graph = ledger.claim(BOOK)
    parts = (at_version(graph, "another"), "INSERT DATA {}")

    with pytest.raises(ViolationError, match="INV-1"):
        ledger.collect(BOOK, graph, "v1", "v2", parts, at_version(graph, "v2"), (None, None))

    assert not ledger.roots, "nothing of the refused change is kept"
