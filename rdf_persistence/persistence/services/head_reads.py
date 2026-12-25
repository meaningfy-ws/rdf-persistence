"""The reads of aggregates' graphs beside ``AggregateReads.get_graph``: one without the values of a
large slot (listing-query-cost D-3), and many in one query (#1251)."""

from collections.abc import Sequence
from typing import cast

from rdflib import Graph, URIRef

from rdf_persistence.core.domain.exceptions import NotFound, PersistenceError
from rdf_persistence.core.domain.sparql import fill, join, term
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads, Stored
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.schema.services import vocabulary as v

# As READ_GRAPH, with at most one statement of $sample, a literal first.
READ_HEAD_GRAPH = """
CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $graph {
  { ?s ?p ?o FILTER (?p != $sample) }
  UNION { SELECT ?s ?p ?o WHERE { ?s ?p ?o FILTER (?p = $sample) }
          ORDER BY DESC(isLiteral(?o)) LIMIT 1 } } }
"""
READ_GRAPHS = "SELECT ?g ?s ?p ?o WHERE { VALUES ?g { $graphs } GRAPH ?g { ?s ?p ?o } }"


async def head_graph(
    scope: SessionScope, reads: AggregateReads, iri: str, sample: URIRef
) -> Stored:
    """As ``reads.get_graph``, with at most one statement of ``sample``."""
    graph = scope.graph(iri)
    return await reads.constructed(
        graph, fill(READ_HEAD_GRAPH, graph=term(graph), sample=term(sample))
    )


async def read_graphs(
    scope: SessionScope, iris: Sequence[str]
) -> dict[str, Stored | PersistenceError]:
    """What ``Session.get_graph`` answers or raises for each of ``iris``, in one query."""
    names: dict[str, URIRef] = {}
    found: dict[str, Stored | PersistenceError] = {}
    for iri in iris:
        try:
            names[iri] = scope.graph(iri)
        except PersistenceError as error:
            found[iri] = error
    stored = await _triples(scope, list(names.values()))
    for iri, name in names.items():
        found[iri] = _shown(scope, iri, name, stored[name])
    return found


async def _triples(scope: SessionScope, names: list[URIRef]) -> dict[URIRef, Graph]:
    """The stored triples of each named graph; no names send no query."""
    stored = {name: Graph() for name in names}
    if names:
        text = fill(READ_GRAPHS, graphs=join(term(name) for name in names))
        for row in await scope.rows(text):
            stored[cast(URIRef, row.g)].add((row.s, row.p, row.o))
    return stored


def _shown(scope: SessionScope, iri: str, name: URIRef, graph: Graph) -> Stored | NotFound:
    """What the caller sees of the stored ``graph`` of ``iri``; NotFound if it holds no version."""
    version = graph.value(name, v.VERSION)
    if version is None:
        return NotFound(f"no graph {name}")
    guard = scope.checking
    return (graph if guard is None else guard.visible(iri, graph)), name, str(version)
