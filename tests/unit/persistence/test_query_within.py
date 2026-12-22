"""``query_within`` on the port's fake and wrappers: the protocol dataset restricts what a query reads."""

from io import BytesIO

import pytest
from opentelemetry.trace import SpanKind
from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.query import Result

from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    DatabaseGone,
    QueryRefused,
    SparqlError,
)
from rdf_persistence.core.domain.media import TURTLE
from rdf_persistence.persistence.services.store import ToolkitStore, TracedStore
from rdf_persistence.testkit import FakeStore
from tests.spans import assert_no_text_in_spans

pytestmark = pytest.mark.spec("rp-sparql-surface", confidence="medium")

RESULTS_JSON = "application/sparql-results+json"
DATASET = "d"
P = URIRef("urn:rp:test:p")
G1, G2, G3, REGISTRY = (URIRef(f"urn:rp:test:g{n}") for n in range(4))
NO_GRAPH = "urn:rp:gated-sparql:no-graph"
ALL_VALUES = "SELECT ?v WHERE { GRAPH ?g { ?s ?p ?v } }"


def graph_of(n: int | str) -> Graph:
    graph = Graph()
    graph.add((URIRef(f"urn:rp:test:s{n}"), P, Literal(f"v{n}")))
    return graph


@pytest.fixture
async def fake() -> FakeStore:
    store = FakeStore()
    await store.create_dataset(DATASET)
    for n, iri in enumerate((G1, G2, G3, REGISTRY), start=1):
        await store.put_graph(DATASET, iri, graph_of("registry" if iri == REGISTRY else n))
    return store


async def within(store, sparql: str, graphs: list[str], accept=RESULTS_JSON, max_bytes=10**7):
    return await store.query_within(
        DATASET, sparql, graphs=graphs, accept=accept, timeout_seconds=5, max_bytes=max_bytes
    )


GRAPH_RESTRICTION = [
    pytest.param(
        ALL_VALUES, [G1, G2], {"v1", "v2"}, id="TC-1.4-1-only-the-named-graphs-not-the-registry"
    ),
    pytest.param(
        "SELECT ?v WHERE { ?s ?p ?v }", [G1], {"v1"}, id="TC-1.4-2-default-graph-is-the-merge"
    ),
    pytest.param(
        f"SELECT ?v WHERE {{ GRAPH <{G3}> {{ ?s ?p ?v }} }}",
        [G1],
        set(),
        id="TC-1.4-2-unnamed-graph",
    ),
    pytest.param(ALL_VALUES, [NO_GRAPH], set(), id="TC-1.4-2-empty-dataset"),
]


@pytest.mark.parametrize(("sparql", "graphs", "expected"), GRAPH_RESTRICTION)
async def test_the_dataset_restricts_what_a_query_reads(fake, sparql, graphs, expected):
    body, media = await within(fake, sparql, [str(g) for g in graphs])
    assert media == RESULTS_JSON, "a SELECT answers as SPARQL results JSON"
    answered = {str(row[0]) for row in Result.parse(BytesIO(body), format=RESULTS_JSON)}
    assert answered == expected, "only the values of the listed graphs are read"


async def test_a_construct_answers_turtle_that_parses_to_the_graph(fake):
    body, media = await within(
        fake, "CONSTRUCT { ?s ?p ?v } WHERE { GRAPH ?g { ?s ?p ?v } }", [str(G1)], accept=TURTLE
    )
    assert media == TURTLE, "a CONSTRUCT answers as Turtle"
    assert isomorphic(Graph().parse(data=body, format="turtle"), graph_of(1)), "the one graph"


async def test_an_answer_past_max_bytes_is_refused(fake):
    with pytest.raises(QueryRefused, match="10 bytes"):
        await within(fake, ALL_VALUES, [str(G1)], max_bytes=10)


async def test_an_empty_graph_list_is_refused_before_any_work(fake):
    with pytest.raises(ValueError, match="graphs"):
        await within(fake, ALL_VALUES, [])
    assert fake.sent("query_within") == [], "nothing was recorded: no work was done"


@pytest.mark.parametrize(
    ("dataset", "sparql", "error"),
    [("missing", ALL_VALUES, DatabaseGone), (DATASET, "SELEKT nothing", BadQuery)],
    ids=["an-absent-database", "malformed-text"],
)
async def test_the_fake_raises_as_the_store_does(fake, dataset, sparql, error):
    with pytest.raises(error):
        await fake.query_within(
            dataset, sparql, graphs=[str(G1)], accept=RESULTS_JSON, timeout_seconds=5, max_bytes=99
        )


async def test_the_toolkit_store_passes_a_bad_query_through_unwrapped(fake):
    fake.on("query_within", BadQuery("the client's typo"))
    with pytest.raises(BadQuery) as raised:
        await within(ToolkitStore(fake), ALL_VALUES, [str(G1)])
    assert not isinstance(raised.value, SparqlError), "a client's refusal is not a service fault"


async def test_the_traced_store_counts_the_graphs_and_never_names_them(fake, spans):
    await within(TracedStore(fake, "rdflib"), ALL_VALUES, [str(G1), str(G2), str(G3)])
    (span,) = [s for s in spans() if s.name == "query_within"]
    assert span.kind is SpanKind.CLIENT, "a client span"
    assert span.attributes["rp.sparql.graphs"] == 3, "the count of the graphs"
    assert_no_text_in_spans([span], "urn:rp:test:g")
