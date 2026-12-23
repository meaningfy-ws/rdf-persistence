"""``query_within`` on Oxigraph: a client's read within its dataset, size and time (second-store D-5)."""

import time
from collections.abc import AsyncIterator, Sequence
from io import BytesIO
from pathlib import Path

import anyio
import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.query import Result

from rdf_persistence.core.domain.exceptions import BadQuery, DatabaseGone, QueryRefused
from rdf_persistence.core.domain.media import TURTLE
from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "The Oxigraph store passes the same contract", confidence="medium"
)
PAST_ITS_TIME = (
    "rp-aggregate-store",
    "The Oxigraph store passes the same contract",
    "a client query past its time",
)

RESULTS_JSON = "application/sparql-results+json"
P = URIRef("urn:rp:test:p")
G1, G2, G3 = (URIRef(f"urn:rp:test:g{n}") for n in (1, 2, 3))
ALL_VALUES = "SELECT ?v WHERE { GRAPH ?g { ?s ?p ?v } }"
# An aggregate over a join produces nothing until its end, so it cannot be stopped.
SLOW = f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{G3}> {{ ?a <{P}> ?x . ?b <{P}> ?y . ?c <{P}> ?z }} }}"
SLOW_SIZE = 370  # 370^3 joined rows: about three seconds


def graph_of(*values: str | int) -> Graph:
    graph = Graph()
    for value in values:
        graph.add((URIRef(f"urn:rp:test:s{value}"), P, Literal(value)))
    return graph


async def filled(store: OxigraphStore) -> str:
    await store.create_dataset("t-1")
    for iri, value in ((G1, "v1"), (G2, "v2"), (G3, "v3")):
        await store.put_graph("t-1", iri, graph_of(value))
    return "t-1"


@pytest.fixture
async def dataset(oxigraph_store: OxigraphStore) -> str:
    return await filled(oxigraph_store)


async def answer(
    store: OxigraphStore,
    sparql: str,
    *,
    graphs: Sequence[URIRef] = (G1,),
    accept: str = RESULTS_JSON,
    timeout_seconds: int = 30,
    max_bytes: int = 10**6,
    dataset: str = "t-1",
) -> tuple[bytes, str]:
    return await store.query_within(
        dataset,
        sparql,
        graphs=[str(g) for g in graphs],
        accept=accept,
        timeout_seconds=timeout_seconds,
        max_bytes=max_bytes,
    )


def values(body: bytes) -> set[str]:
    return {str(row[0]) for row in Result.parse(BytesIO(body), format="json")}


DATASET_CASES = [
    pytest.param(ALL_VALUES, {"v1", "v2"}, id="only-the-named-graphs"),
    pytest.param("SELECT ?v WHERE { ?s ?p ?v }", {"v1", "v2"}, id="default-graph-is-the-merge"),
    pytest.param(f"SELECT ?v WHERE {{ GRAPH <{G3}> {{ ?s ?p ?v }} }}", set(), id="unnamed-graph"),
    pytest.param(f"SELECT ?v FROM <{G3}> WHERE {{ ?s ?p ?v }}", {"v1", "v2"}, id="from-ignored"),
    pytest.param(
        f"SELECT ?v FROM NAMED <{G3}> WHERE {{ GRAPH ?g {{ ?s ?p ?v }} }}",
        {"v1", "v2"},
        id="from-named-ignored",
    ),
    pytest.param(
        "SELECT ?v WHERE { GRAPH <urn:x-arq:UnionGraph> { ?s ?p ?v } }", set(), id="arq-union"
    ),
    pytest.param(
        "SELECT ?v WHERE { GRAPH <urn:x-arq:DefaultGraph> { ?s ?p ?v } }", set(), id="arq-default"
    ),
]


@pytest.mark.parametrize(("sparql", "expected"), DATASET_CASES)
async def test_the_dataset_is_the_named_graphs_whatever_the_text_says(
    oxigraph_store, dataset, sparql, expected
):
    body, _ = await answer(oxigraph_store, sparql, graphs=(G1, G2))
    assert values(body) == expected


async def test_rows_come_as_sparql_json_and_a_construction_as_turtle(oxigraph_store, dataset):
    body, media = await answer(oxigraph_store, ALL_VALUES)
    assert (values(body), media) == ({"v1"}, RESULTS_JSON)
    body, media = await answer(
        oxigraph_store, "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", accept=TURTLE
    )
    assert media == TURTLE, "accept is the media type"
    assert set(Graph().parse(data=body, format="turtle")) == set(graph_of("v1"))


@pytest.mark.parametrize(
    ("error", "match", "sparql", "options"),
    [
        pytest.param(ValueError, "graphs", ALL_VALUES, {"graphs": ()}, id="no-graphs"),
        pytest.param(
            ValueError, "text/html", ALL_VALUES, {"accept": "text/html"}, id="unknown-accept"
        ),
        pytest.param(BadQuery, "media type", ALL_VALUES, {"accept": TURTLE}, id="rows-as-turtle"),
        pytest.param(BadQuery, "malformed", "SELEKT nothing", {}, id="malformed-text"),
        pytest.param(DatabaseGone, "t-0", ALL_VALUES, {"dataset": "t-0"}, id="absent-database"),
        pytest.param(
            QueryRefused,
            "the answer passed 40 bytes",
            ALL_VALUES,
            {"max_bytes": 40},
            id="past-max-bytes",
        ),
    ],
)
async def test_a_query_that_is_refused(oxigraph_store, dataset, error, match, sparql, options):
    with pytest.raises(error, match=match):
        await answer(oxigraph_store, sparql, **options)


async def slow_database(store: OxigraphStore) -> str:
    """A database whose ``SLOW`` query needs a few seconds, or a failure that says it does not."""
    dataset = await filled(store)
    await store.put_graph(dataset, G3, graph_of(*range(SLOW_SIZE)))
    started = time.monotonic()
    await store.query(dataset, SLOW)
    took = time.monotonic() - started
    assert 2 < took < 10, f"the slow query took {took:.1f} s: change SLOW_SIZE for this machine"
    return dataset


@pytest.fixture
async def two_slots(tmp_path: Path) -> AsyncIterator[OxigraphStore]:
    async with OxigraphStore(tmp_path / "slots", client_queries=2) as store:
        await slow_database(store)
        yield store
        # An abandoned query holds its slot until it ends: taking both waits for its thread.
        for _ in range(2):
            await anyio.to_thread.run_sync(store._slots.acquire)


@pytest.mark.slow
@pytest.mark.spec(*PAST_ITS_TIME)
async def test_a_query_past_its_time_is_refused_and_the_next_is_answered(two_slots):
    started = time.monotonic()
    with pytest.raises(QueryRefused, match="the query ran past 1 s"):
        await answer(two_slots, SLOW, graphs=(G3,), timeout_seconds=1)
    assert time.monotonic() - started < 3, "refused within three seconds"
    body, _ = await answer(two_slots, ALL_VALUES)
    assert values(body) == {"v1"}, "a second query sent at once is answered"


@pytest.mark.slow
@pytest.mark.spec(*PAST_ITS_TIME)
async def test_a_query_waits_for_a_slot_no_longer_than_its_time(tmp_path):
    async with OxigraphStore(tmp_path / "one", client_queries=1) as store:
        await slow_database(store)
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(lambda: answer(store, SLOW, graphs=(G3,)))
            await anyio.wait_all_tasks_blocked()  # the slow query holds the one slot
            with pytest.raises(QueryRefused, match="the query ran past 1 s"):
                await answer(store, ALL_VALUES, timeout_seconds=1)
        body, _ = await answer(store, ALL_VALUES)
        assert values(body) == {"v1"}, "answered once the first has ended"
