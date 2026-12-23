"""Attacks on ``OxigraphStore``: names, client queries, hostile terms, INV-1 to INV-3 (stage 1)."""

import contextlib
import sys
import tempfile
from pathlib import Path

import anyio
import pytest
from hypothesis import given
from hypothesis import strategies as st
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    DatabaseGone,
    PersistenceError,
    QueryRefused,
    SparqlError,
    StoreUnavailable,
)
from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore

SPEC = "rp-aggregate-store"
DIRECTORY = "An Oxigraph database is a directory"
CONTRACT = "The Oxigraph store passes the same contract"
pytestmark = pytest.mark.spec(SPEC, DIRECTORY, confidence="medium")

JSON = "application/sparql-results+json"
NQUADS = "application/n-quads"
S, P = URIRef("urn:rp:test:s"), URIRef("urn:rp:test:p")
G1, G3 = URIRef("urn:rp:test:g1"), URIRef("urn:rp:test:g3")
KEPT = f'<{S}> <{P}> "kept" <urn:rp:test:other> .\n'.encode()


def one(value: object, predicate: URIRef = P) -> Graph:
    graph = Graph()
    graph.add((S, predicate, value))
    return graph


async def members(store: OxigraphStore, name: str):
    """Every member that takes a database name, each as a call still to be made."""
    return {
        "create_dataset": lambda: store.create_dataset(name),
        "query": lambda: store.query(name, "ASK {}"),
        "query_within": lambda: store.query_within(
            name, "ASK {}", graphs=[str(G1)], accept=JSON, timeout_seconds=5, max_bytes=1000
        ),
        "update": lambda: store.update(name, "CLEAR ALL"),
        "put_graph": lambda: store.put_graph(name, G1, one(Literal("x"))),
        "export_quads": lambda: store.export_quads(name),
        "import_quads": lambda: store.import_quads(name, KEPT),
        "drop_dataset": lambda: store.drop_dataset(name),
    }


# --- names become paths ---------------------------------------------------------------------------

HOSTILE_NAMES = [
    "..",
    "a/..",
    "/etc",
    "a\x00b",
    "t\r\n",
    "a b",
    "a\u2215b",  # division slash
    "\uff0e\uff0e",  # full-width dots
    "t\u0661",  # an Arabic-Indic digit
    "\u212a",  # the Kelvin sign, which case-folds to k
    ".dropped-x",
    "-rf",
]


@pytest.mark.parametrize("name", HOSTILE_NAMES, ids=ascii)
async def test_every_member_refuses_a_hostile_name(oxigraph_store, tmp_path, name):
    for member, call in (await members(oxigraph_store, name)).items():
        with pytest.raises(ValueError, match="database name"):
            await call()
        assert [p.name for p in tmp_path.iterdir()] == ["oxigraph"], member
        assert list((tmp_path / "oxigraph").iterdir()) == [], member


@given(name=st.one_of(st.text(max_size=12), st.from_regex(r"[A-Za-z0-9./\\_-]{1,12}")))
async def test_inv3_no_name_makes_or_removes_anything_outside_the_root(name):
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        async with OxigraphStore(base / "root") as store:
            try:
                await store.create_dataset(name)
            except ValueError:
                assert list((base / "root").iterdir()) == [], repr(name)
            else:
                assert await store.list_datasets() == [name]
                await store.drop_dataset(name)
            assert [p.name for p in base.iterdir()] == ["root"], repr(name)


async def test_a_dropped_symlink_never_removes_its_target(tmp_path):
    outside, root = tmp_path / "outside", tmp_path / "root"
    outside.mkdir()
    root.mkdir()
    (outside / "precious").write_bytes(b"x")
    (root / ".dropped-link").symlink_to(outside, target_is_directory=True)
    async with OxigraphStore(root) as store:
        assert await store.list_datasets() == []
    assert (outside / "precious").read_bytes() == b"x"


# --- client queries -------------------------------------------------------------------------------


async def two_graphs(store: OxigraphStore) -> None:
    await store.create_dataset("t-1")
    await store.put_graph("t-1", G1, one(Literal("seen")))
    hidden = Graph()
    hidden.add((URIRef("urn:rp:test:secret"), P, Literal("secret")))
    await store.put_graph("t-1", G3, hidden)


async def within(store: OxigraphStore, sparql: str, **limits) -> bytes:
    options = {"accept": JSON, "timeout_seconds": 5, "max_bytes": 10**6} | limits
    body, _ = await store.query_within("t-1", sparql, graphs=[str(G1)], **options)
    return body


ESCAPES = [
    "SELECT ?g WHERE { GRAPH ?g {} }",
    "SELECT * WHERE { GRAPH ?g { ?x <urn:rp:test:p>* ?y } }",
    "SELECT * WHERE { ?x <urn:rp:test:p>? ?y }",
    "SELECT * WHERE { <urn:rp:test:secret> <urn:rp:test:p>+ ?y }",
    "SELECT * WHERE { ?x !<urn:rp:test:q> ?y }",
    f"SELECT * WHERE {{ {{ SELECT * WHERE {{ GRAPH <{G3}> {{ ?x ?p ?y }} }} }} }}",
    f"SELECT * WHERE {{ ?a ?b ?c FILTER EXISTS {{ GRAPH <{G3}> {{ ?x ?p ?y }} }} }}",
]


@pytest.mark.parametrize("sparql", ESCAPES)
async def test_no_query_shape_reads_a_graph_outside_the_dataset(oxigraph_store, sparql):
    await two_graphs(oxigraph_store)
    body = await within(oxigraph_store, sparql)
    assert b"secret" not in body, body
    assert str(G3).encode() not in body, body


@pytest.mark.parametrize(
    "sparql",
    [
        "DESCRIBE <urn:rp:test:secret>",
        f"CONSTRUCT {{ ?s ?p ?o }} FROM <{G3}> WHERE {{ ?s ?p ?o }}",
        f"CONSTRUCT {{ ?s ?p ?o }} FROM NAMED <{G3}> WHERE {{ GRAPH ?g {{ ?s ?p ?o }} }}",
    ],
)
async def test_no_construction_reads_a_graph_outside_the_dataset(oxigraph_store, sparql):
    await two_graphs(oxigraph_store)
    body = await within(oxigraph_store, sparql, accept=NQUADS)
    assert b"secret" not in body, body


async def test_the_answer_may_be_exactly_max_bytes(oxigraph_store):
    await two_graphs(oxigraph_store)
    sparql = "SELECT * WHERE { ?s ?p ?o }"
    size = len(await within(oxigraph_store, sparql))
    assert len(await within(oxigraph_store, sparql, max_bytes=size)) == size
    for limit in (size - 1, 0):
        with pytest.raises(QueryRefused, match="bytes"):
            await within(oxigraph_store, sparql, max_bytes=limit)


async def test_no_refusal_keeps_the_only_slot(tmp_path):
    async with OxigraphStore(tmp_path / "one", client_queries=1) as store:
        await two_graphs(store)
        ask = "ASK { ?s ?p ?o }"
        refused = [
            ({}, "SELEKT", [str(G1)], "t-1"),
            ({"max_bytes": 0}, ask, [str(G1)], "t-1"),
            ({"timeout_seconds": 0}, ask, [str(G1)], "t-1"),
            ({"accept": "text/turtle"}, ask, [str(G1)], "t-1"),
            ({}, ask, ["not an iri"], "t-1"),
            ({}, ask, [str(G1)], "absent"),
        ]
        for limits, sparql, graphs, dataset in refused * 2:
            options = {"accept": JSON, "timeout_seconds": 5, "max_bytes": 1000} | limits
            with pytest.raises((ValueError, PersistenceError)):
                await store.query_within(dataset, sparql, graphs=graphs, **options)
        with anyio.CancelScope() as scope:
            scope.cancel()
            await within(store, ask)
        assert b"true" in await within(store, ask, timeout_seconds=2)


# Run in a child: what is attacked takes the whole process down, and pytest with it.
DEEP = """
import sys, tempfile, anyio
from pathlib import Path
from rdf_persistence.core.domain.client_query import check_client_query
from rdf_persistence.core.domain.exceptions import PersistenceError
from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore

kind = sys.argv[1]
TEXT = {
    "sum": "ASK{FILTER(" + "+".join(["1"] * 8100) + ")}",
    "parentheses": "ASK{FILTER(" + "(" * 8000 + "1" + ")" * 8000 + ")}",
    "braces": "ASK" + "{" * 8000 + "}" * 8000,
}
TRIPLE_TERMS = "<<( <urn:s> <urn:p> " * 100000 + "<urn:o>" + " )>>" * 100000


def braces(length):
    # nested braces need the most stack per byte of any construct measured
    depth = (length - 3) // 2
    return "ASK" + "{" * depth + "}" * depth


TEXT["braces-at-the-limit"] = braces(128 * 1024)
TEXT["the-largest-setting"] = braces(1048576)

async def main(root):
    async with OxigraphStore(root) as store:
        await store.create_dataset("t-1")
        try:
            if kind == "nested-triple-terms":
                line = f"<urn:s> <urn:p> {TRIPLE_TERMS} <urn:g> .\\n"
                await store.import_quads("t-1", line.encode())
            else:
                text = TEXT[kind]
                await store.query_within(
                    "t-1", text, graphs=["urn:g"], accept="application/sparql-results+json",
                    timeout_seconds=5, max_bytes=1000,
                )
        except PersistenceError as error:
            print(type(error).__name__)

if kind == "sum":
    check_client_query(TEXT[kind], served_predicates=frozenset())
    print("the gated surface's check admits this text", flush=True)
with tempfile.TemporaryDirectory() as root:
    anyio.run(main, Path(root))
"""


@pytest.mark.slow
@pytest.mark.spec(SPEC, CONTRACT, confidence="low")
@pytest.mark.parametrize(
    ("kind", "answered"),
    [
        ("sum", ""),
        ("parentheses", ""),
        ("braces", ""),
        ("braces-at-the-limit", ""),
        ("the-largest-setting", "QueryRefused"),
        ("nested-triple-terms", "BadQuery"),
    ],
)
async def test_a_deeply_nested_text_does_not_kill_the_process(kind, answered):
    with anyio.fail_after(90):
        child = await anyio.run_process([sys.executable, "-c", DEEP, kind], check=False)
    said = child.stdout.decode().strip()
    assert child.returncode == 0, f"the process died with {child.returncode}; it said: {said!r}"
    assert answered in said, said


def triple_terms(depth: int) -> str:
    return "<<( <urn:s> <urn:p> " * depth + "<urn:o>" + " )>>" * depth


@pytest.mark.parametrize(
    ("line", "refused"),
    [
        pytest.param(f"<urn:s> <urn:p> {triple_terms(8)} <urn:g> .\n", False, id="depth-8"),
        pytest.param(f"<urn:s> <urn:p> {triple_terms(9)} <urn:g> .\n", True, id="depth-9"),
        pytest.param(f'<urn:s#a> <urn:p> "\\"{"<<(" * 20}" <urn:g> .\n', False, id="in-a-literal"),
        pytest.param(f'<urn:s#a> <urn:p> "x" <urn:g> . # {"<<(" * 20}\n', False, id="in-a-comment"),
        pytest.param(
            f"# c\r<urn:s> <urn:p> {triple_terms(9)} <urn:g> .\n", True, id="after-a-cr-comment"
        ),
    ],
)
async def test_an_import_nests_triple_terms_a_few_deep_at_most(oxigraph_store, line, refused):
    await oxigraph_store.create_dataset("t-1")
    expected = pytest.raises(BadQuery) if refused else contextlib.nullcontext()
    with expected:
        await oxigraph_store.import_quads("t-1", line.encode())


# --- hostile terms --------------------------------------------------------------------------------

HOSTILE_TEXTS = [
    '" } } ; DROP ALL ; INSERT DATA { <urn:a> <urn:b> "',
    '""" . } ; CLEAR ALL ; #',
    "\\",
    "\\u0022 } ; DROP ALL ; #",
    "\\\\U00000022",
    "a\x00b\x7f\r\n\t",
    "\ufffe\U0010ffff",
    "<<( <urn:a> <urn:b> <urn:c> )>>",
]
# No surrogates: they are not text, and no store takes them.
TEXTS = st.one_of(
    st.sampled_from(HOSTILE_TEXTS), st.text(st.characters(exclude_categories=["Cs"]), max_size=40)
)


@given(value=TEXTS, language=st.sampled_from([None, "en", "fr-be"]))
async def test_inv2_a_literal_is_data_never_update_text(value, language):
    graph = one(Literal(value, lang=language))
    with tempfile.TemporaryDirectory() as directory:
        async with OxigraphStore(Path(directory)) as store:
            await store.create_dataset("t-1")
            await store.import_quads("t-1", KEPT)
            await store.put_graph("t-1", G1, graph)
            content = f"CONSTRUCT {{ ?s ?p ?o }} WHERE {{ GRAPH <{G1}> {{ ?s ?p ?o }} }}"
            assert isomorphic((await store.query("t-1", content)).graph, graph), repr(value)
            quads = await store.export_quads("t-1")
            assert KEPT in quads, quads
            assert quads.count(b"\n") == 2, quads
            # and what it exports it imports again
            await store.create_dataset("t-2")
            await store.import_quads("t-2", quads)
            again = (await store.query("t-2", content)).graph
            assert isomorphic(again, graph), repr(value)


HOSTILE_GRAPHS = [
    pytest.param(one(URIRef("urn:a> } } ; DROP ALL ; #")), G1, id="object-iri"),
    pytest.param(one(Literal("x"), URIRef("urn:p> <urn:o")), G1, id="predicate-iri"),
    pytest.param(one(Literal("x")), URIRef("urn:g> {} } ; DROP ALL ; #"), id="graph-iri"),
    pytest.param(one(BNode("a . } } ; DROP ALL ; #")), G1, id="blank-label"),
    pytest.param(one(BNode("trailing.")), G1, id="blank-label-dot"),
    pytest.param(one(Literal("x", datatype=URIRef("urn:d> . <urn:e"))), G1, id="datatype"),
]


@pytest.mark.parametrize(("graph", "iri"), HOSTILE_GRAPHS)
async def test_a_hostile_term_is_refused_and_changes_nothing(oxigraph_store, graph, iri):
    await oxigraph_store.create_dataset("t-1")
    await oxigraph_store.import_quads("t-1", KEPT)
    with pytest.raises(SparqlError):
        await oxigraph_store.put_graph("t-1", iri, graph)
    assert await oxigraph_store.export_quads("t-1") == KEPT


async def test_equal_blank_labels_of_two_graphs_are_two_nodes(oxigraph_store):
    await oxigraph_store.create_dataset("t-1")
    for iri in (G1, G3):
        await oxigraph_store.put_graph("t-1", iri, one(BNode("same")))
    answer = await oxigraph_store.query("t-1", "SELECT DISTINCT ?o WHERE { GRAPH ?g { ?s ?p ?o } }")
    assert len(answer) == 2


# --- invariants -----------------------------------------------------------------------------------


@given(
    good=st.lists(
        st.sampled_from(
            [
                'INSERT DATA { GRAPH <urn:n> { <urn:a> <urn:p> "new" } }',
                "DROP SILENT GRAPH <urn:rp:test:other>",
                "CLEAR ALL",
            ]
        ),
        min_size=1,
        max_size=3,
    ),
    failing=st.sampled_from(["DROP GRAPH <urn:absent>", "CREATE GRAPH <urn:twice>", "SELEKT"]),
    at=st.integers(0, 3),
)
async def test_inv2_a_request_with_a_failing_operation_applies_nothing(good, failing, at):
    if failing.startswith("CREATE"):
        failing = f"{failing} ; {failing}"
    request = " ; ".join([*good[:at], failing, *good[at:]])
    # ignore_cleanup_errors: the caught error's traceback keeps the database open.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        async with OxigraphStore(Path(directory)) as store:
            await store.create_dataset("t-1")
            await store.import_quads("t-1", KEPT)
            with pytest.raises((BadQuery, StoreUnavailable)):
                await store.update("t-1", request)
            assert await store.export_quads("t-1") == KEPT, request


@given(value=TEXTS, names=st.permutations(["t-1", "T-1", "t-1.", "t-10"]))
async def test_inv1_what_is_written_to_one_database_is_in_no_other(value, names):
    written, *others = names
    with tempfile.TemporaryDirectory() as directory:
        async with OxigraphStore(Path(directory)) as store:
            for name in names:
                await store.create_dataset(name)
            await store.put_graph(written, G1, one(Literal(value)))
            await store.import_quads(written, KEPT)
            await store.update(written, "INSERT DATA { <urn:a> <urn:p> 1 }")
            for other in others:
                assert await store.export_quads(other) == b"", other
            await store.drop_dataset(written)
            assert await store.list_datasets() == sorted(others)
            with pytest.raises(DatabaseGone):
                await store.query(written, "ASK {}")
