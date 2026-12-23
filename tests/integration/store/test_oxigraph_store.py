"""``OxigraphStore``: each database is a directory under the adapter's root (second-store D-1)."""

from pathlib import Path

import pytest

from rdf_persistence.core.domain.exceptions import Conflict, NotFound
from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "An Oxigraph database is a directory", confidence="high"
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """The directory ``oxigraph_store`` keeps its databases in."""
    return tmp_path / "oxigraph"


async def test_create_list_and_drop_a_database(oxigraph_store, root):
    await oxigraph_store.create_dataset("t-2")
    await oxigraph_store.create_dataset("t-1.a_b")
    assert await oxigraph_store.list_datasets() == ["t-1.a_b", "t-2"], "both listed, sorted"
    assert (root / "t-2").is_dir(), "one directory per database"
    await oxigraph_store.drop_dataset("t-2")
    assert await oxigraph_store.list_datasets() == ["t-1.a_b"], "the dropped one is gone"
    assert [p.name for p in root.iterdir()] == ["t-1.a_b"], "nothing of it is left on disk"


async def test_creating_an_existing_database_is_a_conflict(oxigraph_store):
    await oxigraph_store.create_dataset("t-1")
    with pytest.raises(Conflict):
        await oxigraph_store.create_dataset("t-1")


async def test_dropping_a_missing_database_is_not_found(oxigraph_store):
    with pytest.raises(NotFound):
        await oxigraph_store.drop_dataset("missing")


@pytest.mark.parametrize(
    ("member", "arguments"),
    [
        ("create_dataset", ()),
        ("drop_dataset", ()),
        ("query", ("ASK {}",)),
        ("update", ("CLEAR ALL",)),
    ],
)
@pytest.mark.parametrize("name", ["../outside", "a/b", ".hidden", "", "a\n"])
async def test_a_name_that_would_leave_the_root_is_refused(
    oxigraph_store, root, tmp_path, name, member, arguments
):
    with pytest.raises(ValueError, match="database name"):
        await getattr(oxigraph_store, member)(name, *arguments)
    assert list(tmp_path.iterdir()) == [root], "nothing made beside the root"
    assert list(root.iterdir()) == [], "nothing made inside the root"


async def test_an_empty_directory_left_under_the_root_is_a_database(oxigraph_store, root):
    (root / "cut-short").mkdir()
    assert await oxigraph_store.list_datasets() == ["cut-short"]
    answer = await oxigraph_store.query("cut-short", "ASK { { ?s ?p ?o } UNION { GRAPH ?g {} } }")
    assert answer.askAnswer is False, "it opens as an empty database"


async def test_a_dropped_tree_is_not_listed_and_is_removed_on_entering(root):
    leftover = root / ".dropped-x"
    leftover.mkdir(parents=True)
    (leftover / "data").write_bytes(b"x")
    outside = OxigraphStore(root)
    assert await outside.list_datasets() == [], "never listed"
    async with outside:
        assert not leftover.exists(), "removed on entering"


async def test_a_second_adapter_on_the_root_lists_the_database(root):
    async with OxigraphStore(root) as first:
        await first.create_dataset("t-1")
    async with OxigraphStore(root) as second:
        assert await second.list_datasets() == ["t-1"]
