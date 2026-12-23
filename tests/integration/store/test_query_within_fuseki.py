"""``query_within`` against a real Fuseki: the protocol dataset restricts what a query reads (RISK-1)."""

import time
import uuid
from collections.abc import AsyncIterator
from io import BytesIO

import httpx
import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.query import Result

from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    DatabaseGone,
    QueryRefused,
    StoreUnavailable,
)
from rdf_persistence.core.domain.media import ACCEPT, TURTLE
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.adapters.fuseki import FusekiStore

pytestmark = pytest.mark.spec("rp-sparql-surface", confidence="medium")

RESULTS_JSON = "application/sparql-results+json"
P = URIRef("urn:rp:test:p")
G1, G2, G3, REGISTRY = (URIRef(f"urn:uuid:{uuid.uuid4()}") for _ in range(4))
TIMEOUT_SECONDS = 30
NO_GRAPH = "urn:rp:gated-sparql:no-graph"
ALL_VALUES = "SELECT ?v WHERE { GRAPH ?g { ?s ?p ?v } }"


def graph_of(n: int | str) -> Graph:
    graph = Graph()
    graph.add((URIRef(f"urn:rp:test:s{n}"), P, Literal(f"v{n}")))
    return graph


@pytest.fixture
async def dataset(store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    for n, iri in enumerate((G1, G2, G3, REGISTRY), start=1):
        await store.put_graph(name, iri, graph_of("registry" if iri == REGISTRY else n))
    yield name
    await store.drop_dataset(name)


async def values(store: FusekiStore, dataset: str, sparql: str, graphs: list[str]) -> set[str]:
    body, media = await store.query_within(
        dataset,
        sparql,
        graphs=graphs,
        accept=RESULTS_JSON,
        timeout_seconds=TIMEOUT_SECONDS,
        max_bytes=10**7,
    )
    assert media.startswith(RESULTS_JSON), "the store answers the media type asked"
    result = Result.parse(BytesIO(body), format=RESULTS_JSON)
    return {str(row[0]) for row in result}


GRAPH_RESTRICTION = [
    pytest.param(
        ALL_VALUES,
        [G1, G2],
        {"v1", "v2"},
        id="TC-1.1-1-and-5-only-the-named-graphs-not-the-registry",
    ),
    pytest.param(
        "SELECT ?v WHERE { ?s ?p ?v }", [G1], {"v1"}, id="TC-1.1-2-default-graph-is-the-merge"
    ),
    pytest.param(
        f"SELECT ?v WHERE {{ GRAPH <{G3}> {{ ?s ?p ?v }} }}",
        [G1],
        set(),
        id="TC-1.1-3-unnamed-graph",
    ),
    pytest.param(ALL_VALUES, [NO_GRAPH], set(), id="TC-1.1-6-empty-dataset"),
]


@pytest.mark.parametrize(("sparql", "graphs", "expected"), GRAPH_RESTRICTION)
async def test_the_dataset_restricts_what_a_query_reads(store, dataset, sparql, graphs, expected):
    answered = await values(store, dataset, sparql, [str(g) for g in graphs])
    assert answered == expected, "only the values of the named graphs are read"


@pytest.mark.parametrize("name", ["urn:x-arq:UnionGraph", "urn:x-arq:DefaultGraph"])
async def test_the_union_graph_names_read_no_more_than_the_dataset(store, dataset, name):
    """Record (Fuseki 5.6.0, TDB2): both names answer the dataset's own merge, ``v1`` with graphs [g1]."""
    answered = await values(
        store, dataset, f"SELECT ?v WHERE {{ GRAPH <{name}> {{ ?s ?p ?v }} }}", [str(G1)]
    )
    assert answered == {"v1"}, "a union-graph name reaches no graph beyond the dataset"


async def test_an_empty_graph_list_is_refused_before_any_request(store, dataset):
    with pytest.raises(ValueError, match="graphs"):
        await values(store, dataset, ALL_VALUES, [])


async def test_an_answer_past_max_bytes_is_refused(store, dataset):
    with pytest.raises(QueryRefused, match="100 bytes"):
        await store.query_within(
            dataset,
            "CONSTRUCT { ?s ?p ?v } WHERE { GRAPH ?g { ?s ?p ?v } }",
            graphs=[str(G1), str(G2), str(G3), str(REGISTRY)],
            accept=TURTLE,
            timeout_seconds=30,
            max_bytes=100,
        )


async def test_malformed_text_is_a_bad_query(store, dataset):
    with pytest.raises(BadQuery):
        await values(store, dataset, "SELEKT nothing", [str(G1)])


async def test_an_absent_database_is_gone(store):
    with pytest.raises(DatabaseGone):
        await values(store, f"t-{uuid.uuid4().hex}", ALL_VALUES, [str(G1)])


JOIN = "SELECT (COUNT(*) AS ?n) WHERE { ?a ?p ?x . ?b ?p ?y . ?c ?p ?z . ?d ?p ?w }"


async def test_a_query_past_its_timeout_is_refused_and_stops(store, dataset):
    """Record (Fuseki 5.6.0): ``timeout`` is read in seconds (``timeout=1`` ends the query at
    1.0 s), Fuseki answers 503 with the body "Query timed out" and the query stops with the
    answer. The container sets no ``arq:queryTimeout``, so a cap by it is not measured here.
    """
    big = Graph()
    for n in range(2000):
        big.add((URIRef(f"urn:rp:test:big{n}"), P, Literal(n)))
    await store.put_graph(dataset, G3, big)
    started = time.monotonic()
    with pytest.raises(QueryRefused, match="1 s"):
        await store.query_within(
            dataset,
            JOIN,
            graphs=[str(G3)],
            accept=RESULTS_JSON,
            timeout_seconds=1,
            max_bytes=10**6,
        )
    assert time.monotonic() - started < 3, "the refusal comes within three seconds"
    raw_started = time.monotonic()
    raw = await store.request(
        "POST",
        store.query_path(dataset),
        data={"query": JOIN, "timeout": "1", "default-graph-uri": str(G3)},
        headers={ACCEPT: RESULTS_JSON},
        timeout=30,
    )
    assert (raw.status_code, raw.text.strip()) == (503, "Query timed out"), "Fuseki's own answer"
    assert time.monotonic() - raw_started < 3, "Fuseki stops the query itself, at about 1 s"


# Rows at once, then a join that finds none and never ends: the timeout comes after the 200.
ROWS_THEN_NOTHING = (
    "{ ?s ?p ?v } UNION "
    "{ ?s ?p ?v . ?b ?q ?x . ?c ?r ?y . ?d ?t ?z FILTER (?v + ?x + ?y + ?z < 0) }"
)


@pytest.mark.parametrize(
    ("form", "accept"),
    [("SELECT ?s ?p ?v", RESULTS_JSON), ("CONSTRUCT { ?s ?p ?v }", TURTLE)],
    ids=["rows", "turtle"],
)
async def test_an_answer_cut_by_the_timeout_is_refused(store, dataset, form, accept):
    """#1198: Fuseki has sent its 200 when the time ends, so it cuts the answer and says so at the end."""
    big = Graph()
    for n in range(12_000):
        big.add((URIRef(f"urn:rp:test:big{n}"), P, Literal(n)))
    await store.put_graph(dataset, G3, big)
    with pytest.raises(QueryRefused, match="2 s"):
        await store.query_within(
            dataset,
            f"{form} WHERE {{ {ROWS_THEN_NOTHING} }}",
            graphs=[str(G3)],
            accept=accept,
            timeout_seconds=2,
            max_bytes=10**8,
        )


CUT = b"##  Query cancelled due to timeout during execution   ##\n##  ****          Incomplete results           ****   ##\n"


@pytest.mark.parametrize(
    ("body", "refused"),
    [
        pytest.param(b"<urn:s> <urn:p> 1 .\n" + CUT, True, id="cut"),
        pytest.param(
            b'<urn:s> <urn:p> "## Incomplete results" .\n', False, id="data-says-the-same"
        ),
    ],
)
async def test_only_the_stores_own_last_line_marks_a_cut_turtle_answer(body, refused):
    """#1198: to a Turtle parser the marker is a comment, so nobody after this would notice the cut."""
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, content=body, headers={"content-type": TURTLE})
    )

    async def ask(store: FusekiStore) -> tuple[bytes, str]:
        return await store.query_within(
            "ds",
            ALL_VALUES,
            graphs=[str(G1)],
            accept=TURTLE,
            timeout_seconds=5,
            max_bytes=10**6,
        )

    async with FusekiStore("http://store.test", "u", "p", transport=transport) as store:
        if refused:
            with pytest.raises(QueryRefused, match="5 s"):
                await ask(store)
        else:
            assert await ask(store) == (body, TURTLE), "a whole answer is passed on as it came"


class Broken(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b'{"head": {"vars": ["v"]}, "results": {"bind'
        raise httpx.RemoteProtocolError("peer closed connection")


async def test_an_answer_that_breaks_off_is_never_passed_on():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, stream=Broken()))
    async with FusekiStore("http://store.test", "u", "p", transport=transport) as broken:
        with pytest.raises(StoreUnavailable):
            await broken.query_within(
                "ds",
                ALL_VALUES,
                graphs=[str(G1)],
                accept=RESULTS_JSON,
                timeout_seconds=5,
                max_bytes=10**6,
            )


@pytest.mark.parametrize("count", [1000, 5000, 10000])
async def test_a_list_of_graphs_is_answered_within_the_timeout(store, dataset, count):
    """Record (Fuseki 5.6.0, TDB2, graph IRIs ``urn:uuid:<uuid>/graph`` sent as both
    ``default-graph-uri`` and ``named-graph-uri``): 1000 graphs 0.03-0.05 s, 5000 0.14-0.47 s, 10000
    0.49-0.60 s; also 20000 2.2 s, 50000 9.0 s, 100000 27 s (a form body of about 21 MB). 200000
    (about 42 MB) breaks the connection. No form limit shows below 100000 graphs.
    """
    graphs = [str(graph_iri(f"urn:uuid:{uuid.uuid4()}")) for _ in range(count)]
    started = time.monotonic()
    answered = await values(store, dataset, ALL_VALUES, graphs)
    assert time.monotonic() - started < TIMEOUT_SECONDS, "answered within the timeout"
    assert answered == set(), "graphs that hold nothing answer nothing"


async def test_service_to_an_unreachable_host_is_attempted_by_the_store(store, dataset):
    """Record (Fuseki 5.6.0 as the test container is configured): a ``SERVICE`` clause is not
    refused; Fuseki tries the call (answer 502 "Unexpected error making the query: GET
    http://localhost:1/?query=..."), so only the toolkit's own subset check keeps it out.
    """
    raw = await store.request(
        "POST",
        store.query_path(dataset),
        data={"query": "SELECT * WHERE { SERVICE <http://localhost:1/> { ?s ?p ?o } }"},
        headers={ACCEPT: RESULTS_JSON},
    )
    assert "http://localhost:1/" in raw.text, "the store attempted the call"
