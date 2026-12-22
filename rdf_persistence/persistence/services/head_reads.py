"""The read of an aggregate's graph without the values of one large slot (listing-query-cost D-3)."""

from rdflib import URIRef

from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads, Stored
from rdf_persistence.persistence.services.session_scope import SessionScope

# As READ_GRAPH, with at most one statement of $sample, a literal first.
READ_HEAD_GRAPH = """
CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $graph {
  { ?s ?p ?o FILTER (?p != $sample) }
  UNION { SELECT ?s ?p ?o WHERE { ?s ?p ?o FILTER (?p = $sample) }
          ORDER BY DESC(isLiteral(?o)) LIMIT 1 } } }
"""


async def head_graph(
    scope: SessionScope, reads: AggregateReads, iri: str, sample: URIRef
) -> Stored:
    """As ``reads.get_graph``, with at most one statement of ``sample``."""
    graph = scope.graph(iri)
    return await reads.constructed(
        graph, fill(READ_HEAD_GRAPH, graph=term(graph), sample=term(sample))
    )
