"""The query of a listing (PD-15): one ``CONSTRUCT`` of the page's triples and the total, and its answer."""

from collections import defaultdict
from typing import Any

from rdflib import Graph, Literal, URIRef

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
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX, graph_iri, root_of_graph
from rdf_persistence.persistence.services.any_of_patterns import any_of_patterns
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.listing import condition_patterns
from rdf_persistence.persistence.services.text_match import match_patterns
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.generated.templates.rp_schema_templates import ListingTerms

# The aggregates of the class whose graphs are registered, that hold every filter's statement and are
# not hidden from the caller. Used by the count and by the page, which differ in what they select.
# Graph pattern before registry: Fuseki joins as written; registry first scans all aggregates (D-10).
MATCHING = """
  GRAPH ?graph { ?root a ?type . VALUES ?type { $targets } $patterns }
  GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
  FILTER (?graph NOT IN ($hidden))
"""
# nosemgrep: mfy-sparql-built-from-strings -- joins literals with the constant MATCHING; no value enters here
COUNT = "SELECT (COUNT(DISTINCT ?root) AS ?total) WHERE { " + MATCHING + " }"
PAGE_BY_IRI = (
    "SELECT DISTINCT ?root ?graph WHERE { "  # nosemgrep: mfy-sparql-built-from-strings -- literal text joined with the constant MATCHING
    + MATCHING
    + " } ORDER BY $order LIMIT $limit OFFSET $offset"  # nosemgrep: mfy-sparql-built-from-strings -- a literal; fill() takes $order from order_by() and $limit, $offset from count()
)
# A slot may hold several values: an aggregate sorts by the smallest of them.
PAGE_BY_SLOT = (
    "SELECT ?root ?graph (MIN(?value) AS ?key) WHERE { "  # nosemgrep: mfy-sparql-built-from-strings -- literal text joined with the constant MATCHING
    + MATCHING
    + " $sort_value }"  # nosemgrep: mfy-sparql-built-from-strings -- a literal; $sort_value is a fragment() whose predicate goes through term()
    # With no match the engine still answers one group with no root, which would join every graph.
    + " GROUP BY ?root ?graph HAVING (BOUND(?root)) ORDER BY $order LIMIT $limit OFFSET $offset"  # nosemgrep: mfy-sparql-built-from-strings -- a literal; fill() takes $order from order_by() and $limit, $offset from count()
)
_LISTING = """
CONSTRUCT { ?s ?p ?o . ?s $p_listed_in ?graph . $target $p_total ?total } WHERE {
  { %s }
  UNION
  { { %s } GRAPH ?graph { ?s ?p ?o } }
}
"""
# The members of the collections a join names (D-1), as a one-row-per-collection table (D-2).
_NAMED = (
    "VALUES (?%(side)s_source ?%(side)s_source_graph) { $rows } "
    "GRAPH ?%(side)s_source_graph { ?%(side)s_source $p_has_part ?root }"
)
# A source's rule (D-2). Graph before registry: else Fuseki takes over 45 s at 10,000 aggregates.
_RULE = (
    "{ GRAPH ?%(side)s_rule_graph_%(n)d { ?root a ?%(side)s_rule_type_%(n)d . "
    "VALUES ?%(side)s_rule_type_%(n)d { $types } $conditions } "
    "GRAPH $registry { ?%(side)s_rule_graph_%(n)d $p_kind $aggregate ; $p_owned_by ?root } "
    "FILTER (?%(side)s_rule_graph_%(n)d NOT IN ($hidden)) }"
)
# A member counts only when its own graph is not hidden, however it is a member.
_OWN_GRAPH = "$branches FILTER (IRI(CONCAT(STR(?root), $suffix)) NOT IN ($hidden))"
_HELD = "held"  # the side that keeps its members; the other is "excluded"


def plan_targets(plan: ListPlan) -> SparqlTerm:
    """The types ``plan`` lists by, as the list of ``MATCHING``'s ``$targets``."""
    return join(term(URIRef(iri)) for iri in plan.targets or [plan.target])


def _asked_roots(iris: list[str]) -> SparqlTerm:
    """The pattern that keeps the roots in ``iris``; none asked keeps none (some engines refuse an empty ``VALUES``)."""
    if not iris:
        return SparqlTerm("FILTER (?root != ?root)")
    return fragment("VALUES ?root { $roots }", roots=join(term(URIRef(iri)) for iri in iris))


def _rule_branch(
    side: str, n: int, registry: URIRef, source: MemberSource, hidden: list[str]
) -> SparqlTerm:
    """D-2: the roots ``find`` holds by the rule of ``source`` under the guard; variables end ``_<n>``."""
    return fragment(
        _RULE % {"side": side, "n": n},
        registry=term(registry),
        p_kind=term(v.REGISTRY_KIND),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        p_owned_by=term(v.REGISTRY_OWNED_BY),
        types=join(term(URIRef(iri)) for iri in source.rule_targets or []),
        conditions=condition_patterns("root", source.rule_conditions or [], hidden),
        hidden=term_list(map(URIRef, hidden)),
    )


def _named_branch(side: str, sources: list[MemberSource]) -> SparqlTerm | None:
    """D-2: the one ``has_part`` table of the sources the caller sees the names of; none with none."""
    rows = [
        fragment(
            "($collection $graph)",
            collection=term(URIRef(source.source_collection)),
            graph=term(URIRef(source.source_graph)),
        )
        for source in sources
        if source.source_names is not False
    ]
    if not rows:
        return None
    return fragment(_NAMED % {"side": side}, rows=join(rows), p_has_part=term(v.HAS_PART))


def _joined_members(
    side: str, registry: URIRef, sources: MemberJoin, hidden: list[str]
) -> SparqlTerm | None:
    """D-1, D-2: the roots the sources' ``has_part`` or rules hold, but the structure and hidden ones.

    None when no source gives a branch. Every variable starts ``?<side>_``.
    """
    named = _named_branch(side, sources.join_sources)
    branches = [
        _rule_branch(side, n, registry, source, hidden)
        for n, source in enumerate(sources.join_sources)
        if source.rule_targets
    ]
    if named:
        branches.insert(0, fragment("{ $named }", named=named) if branches else named)
    if not branches:
        return None
    found = fragment(
        _OWN_GRAPH,
        branches=union(branches),
        suffix=term(Literal(GRAPH_SUFFIX)),
        hidden=term_list(map(URIRef, hidden)),
    )
    if not sources.join_structure:
        return found
    roots = join(term(URIRef(iri)) for iri in sources.join_structure)
    # Fuseki answers this MINUS at once, a NOT IN of 1,000 IRIs never
    return fragment("{ $found MINUS { VALUES ?root { $roots } } }", found=found, roots=roots)


def _membership_parts(registry: URIRef, plan: ListPlan) -> list[SparqlTerm]:
    """The patterns of the membership: the roots held (none held keeps none), then the roots left out, then the joins."""
    held = [] if plan.held_iris is None else [_asked_roots(plan.held_iris)]
    excluded = (
        [fragment("FILTER (?root NOT IN ($left))", left=term_list(map(URIRef, plan.excluded_iris)))]
        if plan.excluded_iris
        else []
    )
    hidden = plan.hidden_graphs or []
    joined = []
    if plan.held_join is not None:
        found = _joined_members(_HELD, registry, plan.held_join, hidden)
        joined.append(found or _asked_roots([]))
    if plan.excluded_join and (
        left := _joined_members("excluded", registry, plan.excluded_join, hidden)
    ):
        # Fuseki runs NOT EXISTS per aggregate: 1,000 sub-shelves never end; MINUS is slower when plain
        negated = "MINUS" if plan.excluded_join.join_structure else "FILTER NOT EXISTS"
        joined.append(fragment(negated + " { $left }", left=left))
    return [*held, *excluded, *joined]


def _slot_sort_value(predicate: str) -> SparqlTerm:
    """The pattern that binds ``?value`` to the values of the slot ``predicate`` in the aggregate's graph."""
    return fragment(
        "OPTIONAL { GRAPH ?graph { ?root $p_sort ?value } }", p_sort=term(URIRef(predicate))
    )


def _stamp_sort_value(predicate: str) -> SparqlTerm:
    """The pattern that binds ``?value`` to a stamp of the aggregate's graph: ``modified``, else ``created`` (D-4)."""
    if URIRef(predicate) != v.MODIFIED:
        return fragment(
            "OPTIONAL { GRAPH ?graph { ?graph $p_sort ?value } }", p_sort=term(URIRef(predicate))
        )
    return fragment(
        "OPTIONAL { GRAPH ?graph { ?graph $p_modified ?m } } "
        "OPTIONAL { GRAPH ?graph { ?graph $p_created ?c } } BIND (COALESCE(?m, ?c) AS ?value)",
        p_modified=term(v.MODIFIED),
        p_created=term(v.CREATED),
    )


def _sort_value(plan: ListPlan) -> SparqlTerm | None:
    """The pattern that binds ``?value``, the key the plan sorts by; none for the IRI."""
    if plan.sort_by is None:
        return None
    return (_stamp_sort_value if plan.sort_on_graph else _slot_sort_value)(plan.sort_by)


def _condition_parts(plan: ListPlan) -> list[SparqlTerm]:
    """The patterns of the plan's conditions, then of its any-of conditions when it has any (D-7).

    With hidden graphs, also the filter on the root's own graph: ``MATCHING`` tests only the graph
    a root was found in, which a second typed graph passes.
    """
    hidden = plan.hidden_graphs or []
    parts = [condition_patterns("root", plan.conditions or [], hidden)]
    if hidden:
        parts.append(
            fragment(
                "FILTER (IRI(CONCAT(STR(?root), $suffix)) NOT IN ($hidden))",
                suffix=term(Literal(GRAPH_SUFFIX)),
                hidden=term_list(map(URIRef, hidden)),
            )
        )
    if plan.any_of:
        parts.append(any_of_patterns("root", plan.any_of, hidden))
    if plan.match_any:  # an HTTP text match (search-in-list-screens D-2)
        parts.append(match_patterns("root", plan.match_any))
    return parts


def plan_terms(
    registry: URIRef, plan: ListPlan, *, limit: int | None = None, offset: int | None = None
) -> ListingTerms:
    """The terms of the listing templates for ``plan``: its conditions and ``iris`` as patterns, its order and its page.

    ``limit`` and ``offset`` replace the plan's page.
    """
    by_slot = plan.sort_by is not None
    keys = (
        (("key", bool(plan.descending)), ("root", False))
        if by_slot
        else (("root", bool(plan.descending)),)
    )
    asked = [] if plan.iris is None else [_asked_roots(plan.iris)]
    return template_terms.listing_terms(
        registry,
        target=URIRef(plan.target),
        patterns=join([*_condition_parts(plan), *asked, *_membership_parts(registry, plan)]),
        hidden=term_list(URIRef(graph) for graph in plan.hidden_graphs or []),
        order=order_by(*keys),
        limit=count(plan.limit if limit is None else limit),
        offset=count(plan.offset if offset is None else offset),
        sort_value=_sort_value(plan),
    )


def listing_query(registry: URIRef, plan: ListPlan) -> str:
    """The query for ``plan`` over the tenant's registry graph ``registry``."""
    page = PAGE_BY_SLOT if plan.sort_by is not None else PAGE_BY_IRI
    return fill_terms(
        _LISTING % (COUNT, page), plan_terms(registry, plan), targets=plan_targets(plan)
    )


def total_of(answer: Graph, plan: ListPlan) -> int:
    """The size of the whole listing, which the query states about the listed class."""
    total = answer.value(URIRef(plan.target), v.TOTAL)
    assert total is not None, "the listing query always answers the total"
    assert isinstance(total, Literal), "the total is a literal"
    return int(total.toPython())


def _order_key(graph: Graph, root: URIRef, sort: URIRef) -> tuple[Any, ...]:
    """The key an aggregate sorts by: its smallest value of the sort slot; none sorts first."""
    values = [o.toPython() if isinstance(o, Literal) else str(o) for o in graph.objects(root, sort)]
    return (1, min(values)) if values else (0,)


def _stamp_order_key(graph: Graph, root: URIRef, sort: URIRef) -> tuple[Any, ...]:
    """The key a stamp sort uses: the stamp ``sort`` of the aggregate's graph, else its ``created``; none sorts first."""
    for stamp in dict.fromkeys([sort, v.CREATED]):
        key = _order_key(graph, graph_iri(root), stamp)
        if len(key) > 1:
            return key
    return (0,)


def _by_listed_graph(answer: Graph) -> defaultdict[str, Graph]:
    """The answer's triples by the root of the graph their subject was listed in, without ``listedIn``."""
    parts: defaultdict[str, Graph] = defaultdict(Graph)
    listed_in = {s: g for s, _, g in answer.triples((None, v.LISTED_IN, None))}
    for s, p, o in answer:
        if p != v.LISTED_IN and s in listed_in:
            parts[str(root_of_graph(str(listed_in[s])))].add((s, p, o))
    return parts


def items_of(answer: Graph, plan: ListPlan) -> list[tuple[URIRef, Graph]]:
    """The aggregates of the page with their triples, in the order of the listing.

    Triples carry no order, so it is rebuilt: by IRI, then by the sort slot's smallest value with
    the IRI breaking ties. An item is a root and its triples, the statements about its graph
    included. A triple belongs to the aggregate whose graph the query found its subject in
    (``listedIn``, PD-7), whatever the subject's IRI looks like.
    """
    roots = {
        str(root_of_graph(s)) for s, p, _ in answer if p == v.VERSION and isinstance(s, URIRef)
    }
    parts = _by_listed_graph(answer)
    sort = URIRef(plan.sort_by) if plan.sort_by else None
    descending = bool(plan.descending)
    ordered = sorted(roots, reverse=descending and sort is None)
    if sort is not None:
        key = _stamp_order_key if plan.sort_on_graph else _order_key
        ordered.sort(key=lambda root: key(answer, URIRef(root), sort), reverse=descending)
    return [(URIRef(root), parts[root]) for root in ordered]
