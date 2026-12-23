"""FusekiStore against a real Fuseki; each test works in a dataset of its own."""

import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    Conflict,
    DatabaseGone,
    NotFound,
    StoreUnavailable,
)
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.testkit import assert_isomorphic

pytestmark = pytest.mark.spec("rp-aggregate-store", confidence="medium")

EX = "http://example.org/"
A, B, P, G = (URIRef(f"{EX}{n}") for n in "abpg")
ASK_TRIPLE = "ASK { GRAPH $graph { $s $p $o } }"
INSERT = "INSERT DATA { GRAPH $graph { $s $p $o } }"


def triple_text(template: str, obj: Literal | URIRef, graph: URIRef = G) -> str:
    return fill(template, graph=term(graph), s=term(A), p=term(P), o=term(obj))


@pytest.fixture
async def dataset(fuseki_store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await fuseki_store.create_dataset(name)
    yield name
    await fuseki_store.drop_dataset(name)


async def test_create_list_and_drop_a_dataset(fuseki_store):
    name = f"t-{uuid.uuid4().hex}"
    await fuseki_store.create_dataset(name)
    assert name in await fuseki_store.list_datasets(), "created"
    await fuseki_store.drop_dataset(name)
    assert name not in await fuseki_store.list_datasets(), "dropped"


async def test_creating_an_existing_dataset_is_a_conflict(fuseki_store, dataset):
    with pytest.raises(Conflict):
        await fuseki_store.create_dataset(dataset)


async def test_dropping_a_missing_dataset_is_not_found(fuseki_store):
    with pytest.raises(NotFound):
        await fuseki_store.drop_dataset(f"t-{uuid.uuid4().hex}")


async def test_update_then_ask(fuseki_store, dataset):
    obj = Literal('a "quoted"\nvalue\\')
    assert (await fuseki_store.query(dataset, triple_text(ASK_TRIPLE, obj))).askAnswer is False, (
        "the triple is absent before the update"
    )
    await fuseki_store.update(dataset, triple_text(INSERT, obj))
    assert (await fuseki_store.query(dataset, triple_text(ASK_TRIPLE, obj))).askAnswer is True, (
        "the triple is present after the update"
    )


async def test_select_returns_rdflib_terms(fuseki_store, dataset):
    await fuseki_store.update(dataset, triple_text(INSERT, Literal(7)))
    result = await fuseki_store.query(dataset, "SELECT ?s ?o WHERE { GRAPH ?g { ?s ?p ?o } }")
    assert [(row.s, row.o) for row in result] == [(A, Literal(7))], (
        "the select returns the bound RDF terms"
    )


async def test_construct_returns_a_graph(fuseki_store, dataset):
    await fuseki_store.update(dataset, triple_text(INSERT, B))
    result = await fuseki_store.query(
        dataset, "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH ?g { ?s ?p ?o } }"
    )
    expected = Graph()
    expected.add((A, P, B))
    assert_isomorphic(result.graph, expected)


async def test_put_graph_replaces_the_named_graph_and_only_it(fuseki_store, dataset):
    other = URIRef(f"{EX}other")
    await fuseki_store.update(dataset, triple_text(INSERT, Literal("old")))
    await fuseki_store.update(dataset, triple_text(INSERT, Literal("elsewhere"), graph=other))
    replacement = Graph()
    replacement.add((A, P, Literal("new")))
    await fuseki_store.put_graph(dataset, G, replacement)
    assert (await fuseki_store.query(dataset, triple_text(ASK_TRIPLE, Literal("new")))).askAnswer, (
        "the replaced graph holds the new value"
    )
    assert not (
        await fuseki_store.query(dataset, triple_text(ASK_TRIPLE, Literal("old")))
    ).askAnswer, "the replaced graph no longer holds the old value"
    assert (
        await fuseki_store.query(
            dataset, triple_text(ASK_TRIPLE, Literal("elsewhere"), graph=other)
        )
    ).askAnswer, "the other graph is untouched"


async def test_a_graph_iri_with_reserved_characters_is_one_graph(fuseki_store, dataset):
    graph_iri = URIRef(f"{EX}g?x=1&y=2#z")
    replacement = Graph()
    replacement.add((A, P, Literal("v")))
    await fuseki_store.put_graph(dataset, graph_iri, replacement)
    assert (
        await fuseki_store.query(dataset, triple_text(ASK_TRIPLE, Literal("v"), graph=graph_iri))
    ).askAnswer, "a graph IRI with reserved characters names one graph"


async def test_a_malformed_query_is_bad_query(fuseki_store, dataset):
    with pytest.raises(BadQuery):
        await fuseki_store.query(dataset, "SELEKT nothing")


@pytest.mark.parametrize("operation", ["query", "update", "put_graph"])
async def test_a_dropped_dataset_is_gone(fuseki_store, operation):
    name = f"t-{uuid.uuid4().hex}"
    await fuseki_store.create_dataset(name)
    await fuseki_store.drop_dataset(name)
    calls = {
        "query": lambda: fuseki_store.query(name, "ASK {}"),
        "update": lambda: fuseki_store.update(name, "CLEAR ALL"),
        "put_graph": lambda: fuseki_store.put_graph(name, G, Graph()),
    }
    with pytest.raises(DatabaseGone):
        await calls[operation]()


async def test_an_unreachable_store_is_unavailable(fuseki, toolkit):
    async with FusekiStore(
        "http://127.0.0.1:9", fuseki.user, fuseki.password, http=toolkit.http
    ) as unreachable:
        with pytest.raises(StoreUnavailable):
            await unreachable.list_datasets()
