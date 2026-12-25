"""The ``Store`` conformance suite: one set of cases, run against the fake and against Fuseki.

Each case takes a store and the name of a fresh dataset. A divergence between the fake and Fuseki
is a bug in the fake. Run a case with ``run_case``, which creates the dataset and drops it (and
any ``<dataset>-*`` the case made) afterwards.
"""

import uuid
from collections.abc import Awaitable, Callable, Iterable
from typing import cast

import pytest
from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.compare import graph_diff, isomorphic
from rdflib.namespace import XSD
from rdflib.query import ResultRow

from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    Conflict,
    DatabaseGone,
    NotFound,
    StoreUnavailable,
)
from rdf_persistence.core.domain.media import N_QUADS
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.testkit import store_scoped_reads

EX = "http://example.org/"
A, B, P, G, OTHER = (URIRef(f"{EX}{n}") for n in ("a", "b", "p", "g", "other"))
MISSING_FILE = URIRef("file:///nonexistent/none.ttl")
ASK_TRIPLE = "ASK { GRAPH $graph { $s $p $o } }"
INSERT = "INSERT DATA { GRAPH $graph { $s $p $o } }"
GUARDED_BUMP = """
DELETE { GRAPH $graph { $s $p ?old } }
INSERT { GRAPH $graph { $s $p $new } }
WHERE { GRAPH $graph { $s $p ?old . FILTER(?old = $expected) } }
"""

Case = Callable[[Store, str], Awaitable[None]]


def triple_text(template: str, obj: Literal | URIRef, graph: URIRef = G) -> str:
    """Fill a template that uses ``$graph``, ``$s``, ``$p`` and ``$o`` with the suite's terms."""
    return fill(template, graph=term(graph), s=term(A), p=term(P), o=term(obj))


async def _holds(store: Store, dataset: str, obj: Literal | URIRef, graph: URIRef = G) -> bool:
    return bool((await store.query(dataset, triple_text(ASK_TRIPLE, obj, graph))).askAnswer)


async def create_list_and_drop(store: Store, dataset: str) -> None:
    name = f"{dataset}-second"
    await store.create_dataset(name)
    assert name in await store.list_datasets(), "created"
    await store.drop_dataset(name)
    assert name not in await store.list_datasets(), "dropped"


async def create_existing_is_conflict(store: Store, dataset: str) -> None:
    with pytest.raises(Conflict):
        await store.create_dataset(dataset)


async def drop_missing_is_not_found(store: Store, dataset: str) -> None:
    with pytest.raises(NotFound):
        await store.drop_dataset(f"{dataset}-missing")


async def update_then_ask(store: Store, dataset: str) -> None:
    obj = Literal('a "quoted"\nvalue\\')
    assert not await _holds(store, dataset, obj), "absent before"
    await store.update(dataset, triple_text(INSERT, obj))
    assert await _holds(store, dataset, obj), "present after"


async def select_returns_rdflib_terms(store: Store, dataset: str) -> None:
    await store.update(dataset, triple_text(INSERT, Literal(7)))
    result = await store.query(dataset, "SELECT ?s ?o WHERE { GRAPH ?g { ?s ?p ?o } }")
    rows = [(row.s, row.o) for row in cast(Iterable[ResultRow], result)]
    assert rows == [(A, Literal(7))]


async def a_literal_with_codepoint_escape_text_is_stored_as_sent(
    store: Store, dataset: str
) -> None:
    """SPARQL expands ``\\u`` escapes over the whole request; the text sent must come back (#108)."""
    sent = {Literal("a\\u0041b"), Literal("q\\u0022"), Literal("w\\U00000041")}
    for obj in sent:
        await store.update(dataset, triple_text(INSERT, obj))
    result = await store.query(dataset, "SELECT ?o WHERE { GRAPH ?g { ?s ?p ?o } }")
    assert {row.o for row in cast(Iterable[ResultRow], result)} == sent


async def a_keyset_filter_compares_dates(store: Store, dataset: str) -> None:
    """The keyset filter of a summary page tests ``?key > <date>``: ``xsd:date`` ``<`` is a Jena extension (RISK-8)."""
    for day in ("2020-01-01", "2020-06-01", "2021-01-01"):
        await store.update(dataset, triple_text(INSERT, Literal(day, datatype=XSD.date)))
    after = term(Literal("2020-06-01", datatype=XSD.date))
    result = await store.query(
        dataset,
        # nosemgrep: mfy-sparql-built-from-strings -- interpolates only `after`, escaped by term()
        f"SELECT ?o WHERE {{ GRAPH ?g {{ ?s ?p ?o FILTER (?o > {after}) }} }}",
    )
    assert {str(row.o) for row in cast(Iterable[ResultRow], result)} == {"2021-01-01"}, (
        "only the later date is past the key"
    )


async def construct_returns_a_graph(store: Store, dataset: str) -> None:
    await store.update(dataset, triple_text(INSERT, B))
    result = await store.query(dataset, "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH ?g { ?s ?p ?o } }")
    expected = Graph()
    expected.add((A, P, B))
    assert result.graph is not None, "a CONSTRUCT carries a graph"
    assert isomorphic(result.graph, expected), graph_diff(result.graph, expected)


async def put_graph_replaces_the_named_graph_and_only_it(store: Store, dataset: str) -> None:
    await store.update(dataset, triple_text(INSERT, Literal("old")))
    await store.update(dataset, triple_text(INSERT, Literal("elsewhere"), graph=OTHER))
    replacement = Graph()
    replacement.add((A, P, Literal("new")))
    await store.put_graph(dataset, G, replacement)
    assert await _holds(store, dataset, Literal("new")), "replacement present"
    assert not await _holds(store, dataset, Literal("old")), "old content gone"
    assert await _holds(store, dataset, Literal("elsewhere"), graph=OTHER), "other graph kept"


async def graph_iri_with_reserved_characters_is_one_graph(store: Store, dataset: str) -> None:
    graph_iri = URIRef(f"{EX}g?x=1&y=2#z")
    replacement = Graph()
    replacement.add((A, P, Literal("v")))
    await store.put_graph(dataset, graph_iri, replacement)
    assert await _holds(store, dataset, Literal("v"), graph=graph_iri)


async def datasets_are_isolated(store: Store, dataset: str) -> None:
    other = f"{dataset}-other"
    await store.create_dataset(other)
    await store.update(dataset, triple_text(INSERT, B))
    assert not await _holds(store, other, B), "the other dataset stays empty"


async def malformed_query_is_bad_query(store: Store, dataset: str) -> None:
    with pytest.raises(BadQuery):
        await store.query(dataset, "SELEKT nothing")


async def malformed_update_is_bad_query(store: Store, dataset: str) -> None:
    with pytest.raises(BadQuery):
        await store.update(dataset, "INSERT nothing")


async def guarded_update_that_matches_changes_the_data(store: Store, dataset: str) -> None:
    await store.update(dataset, triple_text(INSERT, Literal("1")))
    await store.update(dataset, _bump(expected="1", new="2"))
    assert await _holds(store, dataset, Literal("2")), "new token present"
    assert not await _holds(store, dataset, Literal("1")), "old token gone"


async def guarded_update_that_matches_nothing_changes_nothing(store: Store, dataset: str) -> None:
    await store.update(dataset, triple_text(INSERT, Literal("1")))
    await store.update(dataset, _bump(expected="9", new="2"))
    assert not await _holds(store, dataset, Literal("2")), "ASK reports the guard lost"
    assert await _holds(store, dataset, Literal("1")), "old token kept"


def _bump(expected: str, new: str) -> str:
    return fill(
        GUARDED_BUMP,
        graph=term(G),
        s=term(A),
        p=term(P),
        new=term(Literal(new)),
        expected=term(Literal(expected)),
    )


async def _dropped(store: Store, dataset: str) -> str:
    name = f"{dataset}-dropped"
    await store.create_dataset(name)
    await store.drop_dataset(name)
    return name


async def a_request_that_fails_at_run_time_applies_none_of_it(store: Store, dataset: str) -> None:
    """One update request is one transaction (atomic-commit PD-13, RISK-1).

    The request parses, so the failure comes from the second operation at run time: a ``LOAD`` of a
    file that does not exist. Fuseki answers 500 (``StoreUnavailable``), the fake ``BadQuery``; the
    case pins only that the request fails and that none of it is applied.
    """
    first = triple_text(INSERT, Literal("first"), graph=OTHER)
    with pytest.raises((BadQuery, StoreUnavailable)):
        await store.update(dataset, f"{first} ; {fill('LOAD $f', f=term(MISSING_FILE))}")
    assert not await _holds(store, dataset, Literal("first"), graph=OTHER), "first op not applied"


async def query_on_a_dropped_dataset_is_gone(store: Store, dataset: str) -> None:
    with pytest.raises(DatabaseGone):
        await store.query(await _dropped(store, dataset), "ASK {}")


async def update_on_a_dropped_dataset_is_gone(store: Store, dataset: str) -> None:
    with pytest.raises(DatabaseGone):
        await store.update(await _dropped(store, dataset), "CLEAR ALL")


async def put_graph_on_a_dropped_dataset_is_gone(store: Store, dataset: str) -> None:
    with pytest.raises(DatabaseGone):
        await store.put_graph(await _dropped(store, dataset), G, Graph())


def _two_graphs() -> Dataset:
    """Two named graphs: language-tagged and typed literals; a blank node subject of two triples."""
    data = Dataset()
    first, second = data.graph(G), data.graph(OTHER)
    first.add((A, P, Literal("bonjour", lang="fr")))
    first.add((A, P, Literal(7)))
    node = BNode()
    second.add((node, P, B))
    second.add((node, P, Literal("x")))
    return data


async def export_then_import_round_trips_every_named_graph(store: Store, dataset: str) -> None:
    """TC-01 of tenant-dump-restore."""
    source, copy = _two_graphs(), f"{dataset}-copy"
    for graph in source.graphs():
        await store.put_graph(dataset, cast(URIRef, graph.identifier), graph)
    await store.create_dataset(copy)
    await store.import_quads(copy, await store.export_quads(dataset))
    restored = Dataset()
    restored.parse(data=await store.export_quads(copy), format=N_QUADS)
    for graph in source.graphs():
        copied = restored.graph(graph.identifier)
        _, only_in_copy, only_in_source = graph_diff(copied, graph)
        assert isomorphic(copied, graph), (
            f"{graph.identifier} differs after the round trip: "
            f"only in the copy {sorted(only_in_copy)}, only in the source {sorted(only_in_source)}"
        )
    assert len(restored.default_graph) == 0, "no default-graph triple"
    blank = {s for s in restored.graph(OTHER).subjects() if isinstance(s, BNode)}
    assert len(blank) == 1, "the blank node still links its two triples"


async def export_of_a_dropped_dataset_is_gone(store: Store, dataset: str) -> None:
    """TC-02 of tenant-dump-restore."""
    with pytest.raises(DatabaseGone):
        await store.export_quads(await _dropped(store, dataset))


async def import_into_a_dropped_dataset_is_gone(store: Store, dataset: str) -> None:
    """TC-03 of tenant-dump-restore."""
    with pytest.raises(DatabaseGone):
        await store.import_quads(await _dropped(store, dataset), b"")


CASES: tuple[Case, ...] = (
    *store_scoped_reads.CASES,
    create_list_and_drop,
    create_existing_is_conflict,
    drop_missing_is_not_found,
    update_then_ask,
    select_returns_rdflib_terms,
    a_literal_with_codepoint_escape_text_is_stored_as_sent,
    a_keyset_filter_compares_dates,
    construct_returns_a_graph,
    put_graph_replaces_the_named_graph_and_only_it,
    graph_iri_with_reserved_characters_is_one_graph,
    datasets_are_isolated,
    malformed_query_is_bad_query,
    malformed_update_is_bad_query,
    guarded_update_that_matches_changes_the_data,
    guarded_update_that_matches_nothing_changes_nothing,
    a_request_that_fails_at_run_time_applies_none_of_it,
    query_on_a_dropped_dataset_is_gone,
    update_on_a_dropped_dataset_is_gone,
    put_graph_on_a_dropped_dataset_is_gone,
    export_then_import_round_trips_every_named_graph,
    export_of_a_dropped_dataset_is_gone,
    import_into_a_dropped_dataset_is_gone,
)


async def run_case(case: Case, store: Store) -> None:
    """Run one case in a fresh dataset, then drop it and every ``<dataset>-*`` the case left."""
    dataset = f"conf-{uuid.uuid4().hex}"
    await store.create_dataset(dataset)
    try:
        await case(store, dataset)
    finally:
        for name in await store.list_datasets():
            if name.startswith(dataset):
                await store.drop_dataset(name)
