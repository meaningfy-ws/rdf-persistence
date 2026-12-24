"""The ``Store`` suite's cases for ``query_within``; ``store_conformance.CASES`` runs them."""

import io
from collections.abc import Awaitable, Callable, Iterable
from typing import cast

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.query import Result, ResultRow

from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.persistence.adapters.sparql_protocol import RESULTS_JSON
from rdf_persistence.persistence.services.store import Store

EX = "http://example.org/"
A, P, NAMED, UNNAMED = (URIRef(f"{EX}{n}") for n in ("a", "p", "named", "unnamed"))


async def _write(store: Store, dataset: str, graph_iri: URIRef, value: str) -> None:
    graph = Graph()
    graph.add((A, P, Literal(value)))
    await store.put_graph(dataset, graph_iri, graph)


async def _read_within(
    store: Store, dataset: str, graphs: list[str], max_bytes: int = 100_000
) -> bytes:
    body, _ = await store.query_within(
        dataset,
        "SELECT ?o WHERE { { ?s ?p ?o } UNION { GRAPH ?g { ?s ?p ?o } } }",
        graphs=graphs,
        accept=RESULTS_JSON,
        timeout_seconds=30,
        max_bytes=max_bytes,
    )
    return body


async def a_scoped_read_names_a_graph(store: Store, dataset: str) -> None:
    with pytest.raises(ValueError, match="graphs"):
        await _read_within(store, dataset, graphs=[])


async def a_scoped_read_sees_only_the_named_graphs(store: Store, dataset: str) -> None:
    await _write(store, dataset, NAMED, "named")
    await _write(store, dataset, UNNAMED, "unnamed")
    body = await _read_within(store, dataset, graphs=[str(NAMED)])
    rows = cast(Iterable[ResultRow], Result.parse(io.BytesIO(body), format=RESULTS_JSON))
    assert {str(row.o) for row in rows} == {"named"}, "nothing of the graph that was not named"


async def a_scoped_read_past_the_byte_limit_is_refused(store: Store, dataset: str) -> None:
    await _write(store, dataset, NAMED, "x" * 100)
    with pytest.raises(QueryRefused):
        await _read_within(store, dataset, graphs=[str(NAMED)], max_bytes=10)


CASES: tuple[Callable[[Store, str], Awaitable[None]], ...] = (
    a_scoped_read_names_a_graph,
    a_scoped_read_sees_only_the_named_graphs,
    a_scoped_read_past_the_byte_limit_is_refused,
)
