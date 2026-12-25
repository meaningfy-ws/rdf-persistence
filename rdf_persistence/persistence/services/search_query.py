"""The search query (search D-4): one SELECT over the tenant's aggregates, every word required, ranked.

A root answers when, for each word, some value of some search slot of its type contains the word, ignoring
case (``LCASE`` on both sides). Its group is ``1`` when the label slots alone hold every word, else ``2``;
inside a group the roots come by their lowest label value, as lookup's, then by IRI. Every word and the
language go in through ``term(Literal(...))``, so no text can change the query. The helpers and the label
key are lookup's, imported as they are.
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
)
from rdf_persistence.core.domain.sparql_patterns import order_by
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    LookupKind,
    LookupRow,
    SearchHits,
    SearchPlan,
)
from rdf_persistence.persistence.services.lookup_query import _key, _label
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v

# The words filter in an inner SELECT DISTINCT, so each runs once per matched root and type, not once per
# label value the key adds. HAVING: with no match the engine still answers one group with no root.
_SEARCH = """
SELECT ?root WHERE {
  { SELECT ?root (MIN(?group) AS ?best) (MIN(?k) AS ?key) WHERE {
      { SELECT DISTINCT ?root ?graph ?type ?group WHERE {
          GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
          FILTER (?graph NOT IN ($hidden) && IRI(CONCAT(STR(?root), $suffix)) NOT IN ($hidden))
          GRAPH ?graph { ?root a ?type } VALUES ?type { $types }
          $words
          BIND ($group AS ?group)
      } }
      $key
    } GROUP BY ?root HAVING (BOUND(?root)) }
  BIND (STR(?root) AS ?root_key)
  BIND (!BOUND(?key) AS ?key_absent)
} ORDER BY $order OFFSET $offset LIMIT $limit
"""
# Some value of one of the given (type, slot) pairs holds the word.
_HOLDS = """{ GRAPH ?graph { ?root ?p ?v } VALUES (?type ?p) { $pairs } $language
          FILTER (CONTAINS(LCASE(STR(?v)), LCASE($word))) }"""
# Untagged values are always read; a tagged one when its tag is the language or a sub-tag of it.
_LANGUAGE = 'FILTER (LANG(?v) = "" || LANGMATCHES(LANG(?v), $tag))'


def _pairs(rows: list[LookupRow]) -> SparqlTerm:
    return join(_label(row) for row in rows)


def _holds(plan: SearchPlan, rows: list[LookupRow], word: str) -> SparqlTerm:
    language = (
        fragment(_LANGUAGE, tag=term(Literal(plan.search_language)))
        if plan.search_language
        else SparqlTerm("")
    )
    return fragment(_HOLDS, pairs=_pairs(rows), language=language, word=term(Literal(word)))


def _group(plan: SearchPlan, labels: list[LookupRow]) -> SparqlTerm:
    """``1`` when the label slots hold every word, else ``2``; always ``2`` when the plan reads no label slot."""
    if not labels:
        return SparqlTerm("2")
    every = " && ".join(f"EXISTS {_holds(plan, labels, word)}" for word in plan.search_words)
    return SparqlTerm(f"IF({every}, 1, 2)")


def hits_of(roots: list[URIRef], plan: SearchPlan) -> SearchHits:
    """The page of ``roots``, the query's answer in rank order: ``plan.limit`` of them, and whether one more follows."""
    return SearchHits(
        hit_roots=[str(root) for root in roots[: plan.limit]], has_more=len(roots) > plan.limit
    )


def search_query(registry: URIRef, plan: SearchPlan) -> str:
    """The query for ``plan`` over the tenant's registry graph ``registry``: the roots in rank order, one more than ``plan.limit``.

    ``plan`` has rows to read.

    Raises:
        SparqlError: An IRI of the plan could change the meaning of the text around it.
    """
    rows = plan.rows or []
    labels = [row for row in rows if row.row_kind == LookupKind.LABEL]
    words = join(
        fragment("FILTER EXISTS $holds", holds=_holds(plan, rows, word))
        for word in plan.search_words
    )
    return fill_terms(
        _SEARCH,
        template_terms.registry_terms(registry),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        hidden=term_list(URIRef(graph) for graph in plan.hidden_graphs or []),
        suffix=term(Literal(GRAPH_SUFFIX)),  # a root's own graph decides (#1193)
        types=join(term(URIRef(iri)) for iri in plan.types or []),
        words=words,
        group=_group(plan, labels),
        key=_key(plan),  # type: ignore[arg-type]  # -- reads `plan.rows` only
        order=order_by(("best", False), ("key_absent", False), ("key", False), ("root_key", False)),
        offset=count(plan.offset),
        limit=count(plan.limit + 1),
    )
