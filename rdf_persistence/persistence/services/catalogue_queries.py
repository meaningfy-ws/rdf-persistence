"""The query text of the SPARQL Catalogue (catalogue-port D-1 to D-3, D-10): what ``SparqlCatalogue`` sends.

Each function fills one template for a ``ListPlan`` over the tenant's ``registry`` graph; none
touches a store.
"""

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    fill,
    fill_terms,
    join,
    term,
    term_list,
)
from rdf_persistence.core.domain.sparql_patterns import order_by
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
)
from rdf_persistence.persistence.services.keyset_query import (
    BEFORE,
    KEYED_BY_IRI,
    KEYED_BY_SLOT,
    KEYSET_PAGE,
    keyset_filter,
)
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.persistence.services.listing_query import (
    COUNT,
    MATCHING,
    PAGE_BY_IRI,
    PAGE_BY_SLOT,
    plan_targets,
    plan_terms,
)
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v

# The page of roots with the size of the whole listing: the count is the one row with no root.
_COUNTED_ROOTS = "SELECT ?total ?root ?key WHERE { { %s } UNION { %s } } ORDER BY $order"
# The summary of a page: its roots' types and summary predicates, the size of the whole listing and, past
# a position, the matches up to it (each one row with no root).
# Read by `summary_query`. The page roots' graphs are the aggregate graphs each owns, but the hidden.
_SUMMARY = (
    "SELECT DISTINCT ?total ?before ?root ?key ?root_key ?type ?p ?o WHERE { { %(count)s } %(before)s "
    "UNION { { %(page)s } "
    # The owner first: ?root is bound, and Fuseki reads the patterns as written (D-10).
    "GRAPH $registry { ?graph $p_owned_by ?root ; $p_kind $aggregate } "
    "FILTER (?graph NOT IN ($hidden)) "
    "GRAPH ?graph { { ?root a ?type } UNION { ?root ?p ?o VALUES ?p { $summary } }$stamps } } } ORDER BY $order"
)
# The stamps of the page roots' graphs, about the graph itself; `summary_query` renders them only when asked.
_STAMPS = " UNION { ?graph ?p ?o VALUES ?p { %s } }"
# The keyed roots of a body page, the size of the whole listing and, past a position, the matches up to
# it (each one row with no root). Read by `body_query`; `graphs_query` reads the graphs after it.
_BODY_PAGE = (
    "SELECT DISTINCT ?total ?before ?root ?key ?root_key WHERE { { %(count)s } %(before)s "
    "UNION { %(page)s } } ORDER BY $order"
)
# The next roots after one, by IRI, with no count: one more than a page, to know whether more follow.
_WALK = (
    "SELECT DISTINCT ?root ?graph ?root_key WHERE { "  # nosemgrep: mfy-sparql-built-from-strings -- literal text joined with the constant MATCHING
    + MATCHING
    + " BIND (STR(?root) AS ?root_key) $after } ORDER BY $order LIMIT $limit"  # nosemgrep: mfy-sparql-built-from-strings -- a literal; $after quotes the cursor's root with term(), $order is order_by(), $limit is count()
)
# Every triple of the graphs of the given roots, as the session reads a graph.
_GRAPHS_OF = """
SELECT DISTINCT ?root ?s ?p ?o WHERE {
  VALUES ?root { $roots }
  GRAPH $registry { ?g $p_kind $aggregate ; $p_owned_by ?root }
  GRAPH ?g { ?s ?p ?o }
  FILTER (?g NOT IN ($hidden))
}
"""


def _terms(
    registry: URIRef, plan: ListPlan, limit: int | None = None, offset: int | None = None
) -> dict[str, SparqlTerm]:
    """The listing terms of a SELECT by name: those of the ``CONSTRUCT`` that it does not use are left out.

    ``ListingTerms`` cannot hold a missing term (each is required), so the bundle is the dict that
    ``fill`` takes, as ``fill_terms`` builds it.
    """
    terms = plan_terms(registry, plan, limit=limit, offset=offset)
    return {
        name: value
        for name, value in terms
        if value is not None and name not in ("target", "p_listed_in", "p_total")
    }


def roots_query(registry: URIRef, plan: ListPlan, limit: int, offset: int) -> str:
    """The roots of one page of ``plan``, by IRI or by slot, with no count."""
    page = PAGE_BY_SLOT if plan.sort_by is not None else PAGE_BY_IRI
    return fill(page, **_terms(registry, plan, limit, offset), targets=plan_targets(plan))


def counted_roots_query(registry: URIRef, plan: ListPlan) -> str:
    """The roots of the page of ``plan`` and the size of the whole listing."""
    page = PAGE_BY_SLOT if plan.sort_by is not None else PAGE_BY_IRI
    return fill(
        _COUNTED_ROOTS % (COUNT, page), **_terms(registry, plan), targets=plan_targets(plan)
    )


def walk_query(registry: URIRef, plan: ListPlan, after: KeysetPosition | None) -> str:
    """One more root than a page, by IRI, past ``after``."""
    past = (
        SparqlTerm(f"FILTER (?root_key > {term(Literal(after.after_root))})")
        if after is not None
        else SparqlTerm("")
    )
    terms = _terms(registry, plan, PAGE + 1)
    terms.pop("offset")
    terms["order"] = order_by(("root_key", False))
    return fill(_WALK, **terms, targets=plan_targets(plan), after=past)


def summary_query(registry: URIRef, plan: ListPlan) -> str:
    """The keyset query of a summary page: one root more than ``plan.limit``, past ``plan.after``."""
    stamps = join(term(URIRef(p)) for p in plan.summary_stamps or [])
    return _keyset_query(
        registry,
        _SUMMARY,
        plan,
        summary=join(term(URIRef(p)) for p in plan.summary_predicates or []),
        stamps=SparqlTerm(_STAMPS % stamps if plan.summary_stamps else ""),
    )


def body_query(registry: URIRef, plan: ListPlan) -> str:
    """The keyset query of a body page: one root more than ``plan.limit``, past ``plan.after``."""
    return _keyset_query(registry, _BODY_PAGE, plan)


def _keyset_query(registry: URIRef, template: str, plan: ListPlan, **extra: SparqlTerm) -> str:
    """``template`` filled for a keyset page: one root more than ``plan.limit``, past ``plan.after``.

    ``template`` takes ``%(count)s`` (the count), ``%(before)s`` (the count of the matches before
    the position, empty without one) and ``%(page)s`` (the keyset page); ``extra`` are its own
    terms.
    """
    by_slot, down = plan.sort_by is not None, bool(plan.descending)
    keyed = KEYED_BY_SLOT if by_slot else KEYED_BY_IRI
    past = keyset_filter(plan)
    terms = _terms(registry, plan, plan.limit + 1, offset=0 if past else None)
    terms["order"] = (
        order_by(("key", down), ("root_key", False)) if by_slot else order_by(("root_key", down))
    )
    terms["after"] = SparqlTerm(f"FILTER ({past})" if past else "")
    before = ""
    if past:
        before = BEFORE % {"keyed": keyed}
        terms["before"] = SparqlTerm(f"FILTER (!({past}))")
    return fill(
        template % {"count": COUNT, "before": before, "page": KEYSET_PAGE % {"keyed": keyed}},
        **terms,
        **extra,
        targets=plan_targets(plan),
    )


def graphs_query(registry: URIRef, roots: list[URIRef], plan: ListPlan) -> str:
    """The triples of the aggregate graphs of ``roots``, without the graphs ``plan`` hides."""
    return fill_terms(
        _GRAPHS_OF,
        template_terms.registry_terms(registry),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        roots=join(term(root) for root in roots),
        hidden=term_list(URIRef(graph) for graph in plan.hidden_graphs or []),
    )
