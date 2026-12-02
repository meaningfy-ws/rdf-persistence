"""The SPARQL Catalogue (catalogue-port D-1 to D-3): the port's implementation over any ``Store``.

It lives in services, not in an adapter: it builds the queries (PD-3) and the ``Store`` forwards
them. The body projection is today's listing ``CONSTRUCT`` (``listing_query``) decoded by
``items_of`` and ``total_of``; the ``iri`` and ``graph`` projections and ``walk`` are SELECTs.
"""

from collections.abc import AsyncIterator, Iterable

from rdflib import RDF, Graph, Literal, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    fill,
    join,
    order_by,
    term,
    term_list,
)
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
)
from rdf_persistence.persistence.services.listing import (
    COUNT,
    MATCHING,
    PAGE,
    PAGE_BY_IRI,
    PAGE_BY_SLOT,
    items_of,
    listing_query,
    plan_targets,
    plan_terms,
    total_of,
)
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v

# The page of roots with the size of the whole listing: the count is the one row with no root.
_COUNTED_ROOTS = "SELECT ?total ?root ?key WHERE { { %s } UNION { %s } } ORDER BY $order"
# The summary of a page: its roots' types and summary predicates, and the size of the whole listing (one row, no root).
_SUMMARY = (
    "SELECT DISTINCT ?total ?root ?key ?type ?p ?o WHERE { { %s } UNION { { %s } "
    "GRAPH ?graph { { ?root a ?type } UNION { ?root ?p ?o VALUES ?p { $summary } } } } } ORDER BY $order"
)
# A page by a slot: an IRI or a language string sorts by its text, as SPARQL's `<` is no order on them (D-10).
_SUMMARY_BY_SLOT = (
    "SELECT ?root ?graph "
    '(MIN(IF(isIRI(?value), STR(?value), IF(LANG(?value) != "", STR(?value), ?value))) AS ?key) '
    "WHERE { "
    + MATCHING
    + " OPTIONAL { GRAPH ?graph { ?root $p_sort ?value } } }"
    # With no match the engine still answers one group with no root, which would join every graph.
    + " GROUP BY ?root ?graph HAVING (BOUND(?root)) ORDER BY $order LIMIT $limit OFFSET $offset"
)
# The next roots after one, by IRI, with no count: one more than a page, to know whether more follow.
_WALK = (
    "SELECT DISTINCT ?root ?graph ?root_key WHERE { "
    + MATCHING
    + " BIND (STR(?root) AS ?root_key) $after } ORDER BY $order LIMIT $limit"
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


class SparqlCatalogue:
    """The ``Catalogue`` over a ``Store``, reading the tenant database ``database`` registered in ``registry``."""

    def __init__(self, store: Store, database: str, registry: URIRef) -> None:
        self._store = store
        self._database = database
        self._registry = registry

    async def construct(self, plan: ListPlan) -> Graph:
        """The triples of the aggregates of the page of ``plan``, and the size of the whole listing: the body projection."""
        result = await self._store.query(self._database, listing_query(self._registry, plan))
        return result.graph or Graph()

    async def page(self, plan: ListPlan) -> CataloguePage:
        """As ``Catalogue.page``; a ``summary`` item holds the root's types and the plan's ``summary_predicates``."""
        projection = plan.projection or ListProjection.BODY
        if projection == ListProjection.BODY:
            answer = await self.construct(plan)
            return CataloguePage(items_of(answer, plan), plan.offset, total_of(answer, plan))
        if projection == ListProjection.IRI:
            return await self._counted_roots(plan)
        if projection == ListProjection.GRAPH:
            roots = await self._rows(self._roots_query(plan, plan.limit, plan.offset))
            return CataloguePage(await self._graphs(_unique(roots), plan), plan.offset)
        return await self._summaries(plan)

    async def walk(self, plan: ListPlan) -> AsyncIterator[CataloguePage]:
        """As ``Catalogue.walk``.

        Raises:
            ValueError: ``plan`` orders by a slot or descending, or its projection is not ``iri`` or ``graph``.
        """
        projection = plan.projection or ListProjection.BODY
        if plan.sort_by is not None or plan.descending:
            raise ValueError("a walk pages by IRI; a sorted walk is a later stage")
        if projection not in (ListProjection.IRI, ListProjection.GRAPH):
            raise ValueError("a walk reads the iri or the graph projection")
        after = plan.after
        while True:
            rows = await self._rows(self._walk_query(plan, after))
            roots = _unique(rows)
            more = len(roots) > PAGE
            roots = roots[:PAGE]
            items = (
                await self._graphs(roots, plan)
                if projection == ListProjection.GRAPH
                else [(root, Graph()) for root in roots]
            )
            after = KeysetPosition(after_root=str(roots[-1])) if more else None
            yield CataloguePage(items, 0, next_after=after)
            if after is None:
                return

    def _terms(
        self, plan: ListPlan, limit: int | None = None, offset: int | None = None
    ) -> dict[str, SparqlTerm]:
        """The listing terms of a SELECT by name: those of the ``CONSTRUCT`` that it does not use are left out.

        ``ListingTerms`` cannot hold a missing term (each is required), so the bundle is the dict that
        ``fill`` takes, as ``fill_terms`` builds it.
        """
        terms = plan_terms(self._registry, plan, limit=limit, offset=offset)
        return {
            name: value
            for name, value in terms
            if value is not None and name not in ("target", "p_listed_in", "p_total")
        }

    def _roots_query(self, plan: ListPlan, limit: int, offset: int) -> str:
        page = PAGE_BY_SLOT if plan.sort_by is not None else PAGE_BY_IRI
        return fill(page, **self._terms(plan, limit, offset), targets=plan_targets(plan))

    def _walk_query(self, plan: ListPlan, after: KeysetPosition | None) -> str:
        past = (
            SparqlTerm(f"FILTER (?root_key > {term(Literal(after.after_root))})")
            if after is not None
            else SparqlTerm("")
        )
        terms = self._terms(plan, PAGE + 1)
        terms.pop("offset")
        terms["order"] = order_by(("root_key", False))
        return fill(_WALK, **terms, targets=plan_targets(plan), after=past)

    async def _counted_roots(self, plan: ListPlan) -> CataloguePage:
        page = PAGE_BY_SLOT if plan.sort_by is not None else PAGE_BY_IRI
        text = fill(_COUNTED_ROOTS % (COUNT, page), **self._terms(plan), targets=plan_targets(plan))
        rows = await self._rows(text)
        total = next(int(str(r.total)) for r in rows if r.total is not None)
        roots = _unique(rows)
        return CataloguePage([(root, Graph()) for root in roots], plan.offset, total)

    async def _summaries(self, plan: ListPlan) -> CataloguePage:
        """The page of roots, the whole listing's size, and for each root its types and the plan's summary predicates (D-6).

        The store's order is kept as the roots first appear (D-12); an item's graph holds the
        statements of the summary alone.
        """
        page = _SUMMARY_BY_SLOT if plan.sort_by is not None else PAGE_BY_IRI
        text = fill(
            _SUMMARY % (COUNT, page),
            **self._terms(plan),
            targets=plan_targets(plan),
            summary=join(term(URIRef(p)) for p in plan.summary_predicates or []),
        )
        rows = await self._rows(text)
        total = next(int(str(r.total)) for r in rows if r.total is not None)
        graphs: dict[URIRef, Graph] = {}
        for row in (r for r in rows if r.root is not None):  # the count's row has no root
            root = URIRef(row.root)
            graph = graphs.setdefault(root, Graph())
            graph.add((root, row.p, row.o) if row.p is not None else (root, RDF.type, row.type))
        return CataloguePage(list(graphs.items()), plan.offset, total)

    async def _rows(self, text: str) -> list[ResultRow]:
        result = await self._store.query(self._database, text)
        return [row for row in result if isinstance(row, ResultRow)]

    async def _graphs(self, roots: list[URIRef], plan: ListPlan) -> list[tuple[URIRef, Graph]]:
        """The whole graph of each of ``roots``, in the order of ``roots``, without the graphs ``plan`` hides;
        a root with no graph is left out."""
        if not roots:
            return []
        text = fill(
            _GRAPHS_OF,
            registry=term(self._registry),
            p_kind=term(v.REGISTRY_KIND),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            p_owned_by=term(v.REGISTRY_OWNED_BY),
            roots=join(term(root) for root in roots),
            hidden=term_list(URIRef(graph) for graph in plan.hidden_graphs or []),
        )
        graphs: dict[URIRef, Graph] = {}
        for row in await self._rows(text):
            graphs.setdefault(URIRef(row.root), Graph()).add((row.s, row.p, row.o))
        return [(root, graphs[root]) for root in roots if root in graphs]


def _unique(rows: Iterable[ResultRow]) -> list[URIRef]:
    """The roots of ``rows`` in the order they first appear; a row with no root (the count's) is skipped."""
    return list(dict.fromkeys(URIRef(row.root) for row in rows if row.root is not None))
