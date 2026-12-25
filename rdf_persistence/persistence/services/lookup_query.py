"""The lookup query (catalogue-port D-14, D-17): one SELECT over the tenant's aggregates, ranked.

A root's best rank is ``0`` when its IRI is a candidate, ``1`` to ``3`` when a label slot equals, starts
with or contains the text, ``4`` when another marked slot contains it. Every branch joins the root to
``VALUES ?type`` of the classes in scope, so an aggregate of any other type is never answered. Case
folding is SPARQL's ``LCASE`` on both sides.
"""

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    count,
    fill_terms,
    fragment,
    join,
    term,
    term_list,
    union,
)
from rdf_persistence.core.domain.sparql_patterns import order_by
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    LookupKind,
    LookupPlan,
    LookupRow,
)
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v

# The outer SELECT orders what the grouped one ranks: a root with no label value after those with one
# (the ``order_by`` of D-10 takes plain variables), then by its IRI. HAVING: with no match the engine
# still answers one group with no root.
_LOOKUP = """
SELECT ?root WHERE {
  { SELECT ?root (MIN(?rank) AS ?best) (MIN(?k) AS ?key) WHERE {
      GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
      FILTER (?graph NOT IN ($hidden) && IRI(CONCAT(STR(?root), $suffix)) NOT IN ($hidden))
      $branches
      $key
    } GROUP BY ?root HAVING (BOUND(?root)) }
  BIND (STR(?root) AS ?root_key)
  BIND (!BOUND(?key) AS ?key_absent)
} ORDER BY $order LIMIT $limit
"""
# The exact IRI: rank 0. The engines refuse (rdflib) or answer nothing for an empty VALUES, so a
# branch with nothing to match is left out (``lookup_query``).
_EXACT = """{ VALUES ?root { $candidates } GRAPH ?graph { ?root a ?type } VALUES ?type { $types }
        BIND (0 AS ?rank) }"""
_SLOTS = """{ GRAPH ?graph { ?root a ?type ; ?p ?value } VALUES (?type ?p ?kind) { $rows }
        BIND (LCASE(STR(?value)) AS ?v)
        FILTER (CONTAINS(?v, LCASE($text)))
        BIND (IF(?kind = "marked", 4, IF(?v = LCASE($text), 1, IF(STRSTARTS(?v, LCASE($text)), 2, 3)))
              AS ?rank) }"""
_KEY = """OPTIONAL { GRAPH ?graph { ?root ?lp ?l } VALUES (?type ?lp) { $labels }
                 BIND (LCASE(STR(?l)) AS ?k) }"""


def _row(row: LookupRow) -> SparqlTerm:
    kind = term(Literal(LookupKind(row.row_kind).value))
    return SparqlTerm(f"({term(URIRef(row.class_iri))} {term(URIRef(row.row_predicate))} {kind})")


def _label(row: LookupRow) -> SparqlTerm:
    return SparqlTerm(f"({term(URIRef(row.class_iri))} {term(URIRef(row.row_predicate))})")


def is_empty(plan: LookupPlan) -> bool:
    """Whether ``plan`` can match nothing: no candidate IRI and no slot to read."""
    return not plan.candidates and not plan.rows


def lookup_query(registry: URIRef, plan: LookupPlan) -> str:
    """The query for ``plan`` over the tenant's registry graph ``registry``: the roots in rank order, at most ``plan.limit``.

    ``plan`` is not ``is_empty``.

    Raises:
        SparqlError: An IRI of the plan could change the meaning of the text around it.
    """
    return fill_terms(
        _LOOKUP,
        template_terms.registry_terms(registry),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        hidden=term_list(URIRef(graph) for graph in plan.hidden_graphs or []),
        suffix=term(Literal(GRAPH_SUFFIX)),  # a root's own graph decides (#1193)
        branches=_branches(plan),
        key=_key(plan),
        order=order_by(("best", False), ("key_absent", False), ("key", False), ("root_key", False)),
        limit=count(plan.limit),
    )


def _branches(plan: LookupPlan) -> SparqlTerm:
    """The alternatives that rank a root: the exact IRI, and the slots to read; each only when the plan holds something to match."""
    branches = []
    if plan.candidates:
        candidates = join(term(URIRef(iri)) for iri in plan.candidates)
        types = join(term(URIRef(iri)) for iri in plan.types or [])
        branches.append(fragment(_EXACT, candidates=candidates, types=types))
    if plan.rows:
        rows = join(_row(row) for row in plan.rows)
        branches.append(fragment(_SLOTS, rows=rows, text=term(Literal(plan.lookup_text))))
    return union(branches)


def _key(plan: LookupPlan) -> SparqlTerm:
    """The lowest-label key of a root; none when the plan reads no label slot."""
    labels = [_label(row) for row in plan.rows or [] if row.row_kind == LookupKind.LABEL]
    return fragment(_KEY, labels=join(labels)) if labels else SparqlTerm("")
