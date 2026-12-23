"""``OxigraphStore``: each database is a directory under the adapter's root (second-store D-1)."""

from pathlib import Path

import pyoxigraph
import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    Conflict,
    NotFound,
    StoreUnavailable,
)
from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore

REQUIREMENT = ("rp-aggregate-store", "An Oxigraph database is a directory")
pytestmark = pytest.mark.spec(*REQUIREMENT, confidence="high")

G, P = URIRef("urn:rp:test:g"), URIRef("urn:rp:test:p")
CONTENT = "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH <urn:rp:test:g> { ?s ?p ?o } }"
GRAPH_EXISTS = "ASK { GRAPH <urn:rp:test:g> {} }"


def linked(value: str) -> Graph:
    """A blank node with a language-tagged literal, linked from a named node."""
    graph, node = Graph(), BNode()
    graph.add((URIRef("urn:rp:test:s"), P, node))
    graph.add((node, P, Literal(value, lang="fr")))
    return graph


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


@pytest.mark.spec(*REQUIREMENT, "a name that would leave the root")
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


async def test_a_create_that_fails_leaves_no_database(oxigraph_store, root, monkeypatch):
    def refuse(path: Path) -> None:
        raise OSError("no space left")

    monkeypatch.setattr(pyoxigraph, "Store", refuse)
    with pytest.raises(StoreUnavailable):
        await oxigraph_store.create_dataset("t-1")
    assert await oxigraph_store.list_datasets() == [], "nothing half made is listed"
    assert list(root.iterdir()) == [], "nothing of it is left on disk"


async def test_an_empty_directory_opens_as_one_store_for_every_adapter(oxigraph_store, root):
    (root / "cut-short").mkdir()
    await oxigraph_store.query("cut-short", "ASK {}")
    async with OxigraphStore(root) as other:
        with pytest.raises(StoreUnavailable):
            await other.query("cut-short", "ASK {}")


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


async def _content(store: OxigraphStore, dataset: str) -> Graph:
    return (await store.query(dataset, CONTENT)).graph


async def test_put_graph_replaces_a_graph_and_reads_it_back(oxigraph_store):
    await oxigraph_store.create_dataset("t-1")
    await oxigraph_store.put_graph("t-1", G, linked("ancien"))
    await oxigraph_store.put_graph("t-1", G, linked("nouveau"))
    read = await _content(oxigraph_store, "t-1")
    assert isomorphic(read, linked("nouveau")), sorted(read)


async def test_putting_an_empty_graph_removes_the_graph(oxigraph_store):
    await oxigraph_store.create_dataset("t-1")
    await oxigraph_store.put_graph("t-1", G, linked("v"))
    await oxigraph_store.put_graph("t-1", G, Graph())
    assert (await oxigraph_store.query("t-1", GRAPH_EXISTS)).askAnswer is False


async def test_a_put_graph_that_fails_leaves_the_old_graph(oxigraph_store):
    await oxigraph_store.create_dataset("t-1")
    await oxigraph_store.put_graph("t-1", G, linked("v"))
    relative = Graph()
    relative.add((URIRef("relative"), P, Literal("x")))  # no base: the request does not parse
    with pytest.raises(BadQuery):
        await oxigraph_store.put_graph("t-1", G, relative)
    assert isomorphic(await _content(oxigraph_store, "t-1"), linked("v")), "the DROP is undone"


async def test_malformed_nquads_are_refused_and_import_nothing(oxigraph_store):
    await oxigraph_store.create_dataset("t-1")
    nquads = b'<urn:rp:test:s> <urn:rp:test:p> "v" <urn:rp:test:g> .\nnot a quad\n'
    with pytest.raises(BadQuery):
        await oxigraph_store.import_quads("t-1", nquads)
    assert await oxigraph_store.export_quads("t-1") == b"", "not even the good first line"


@pytest.mark.spec(*REQUIREMENT, "the data outlives the process")
async def test_the_data_is_there_after_the_adapter_is_entered_again(root):
    async with OxigraphStore(root) as first:
        await first.create_dataset("t-1")
        await first.put_graph("t-1", G, linked("v"))
    async with OxigraphStore(root) as second:
        assert await second.list_datasets() == ["t-1"]
        assert isomorphic(await _content(second, "t-1"), linked("v")), "the same graph"
