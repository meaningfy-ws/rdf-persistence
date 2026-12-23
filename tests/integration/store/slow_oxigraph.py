"""A small Oxigraph database, and one with a query that takes seconds (second-store D-5)."""

import time

from rdflib import Graph, Literal, URIRef

from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore

P = URIRef("urn:rp:test:p")
G1, G2, G3 = (URIRef(f"urn:rp:test:g{n}") for n in (1, 2, 3))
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


async def slow_database(store: OxigraphStore) -> str:
    """A database whose ``SLOW`` query needs a few seconds, or a failure that says it does not."""
    dataset = await filled(store)
    await store.put_graph(dataset, G3, graph_of(*range(SLOW_SIZE)))
    started = time.monotonic()
    await store.query(dataset, SLOW)
    took = time.monotonic() - started
    assert 2 < took < 10, f"the slow query took {took:.1f} s: change SLOW_SIZE for this machine"
    return dataset
