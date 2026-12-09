"""The SPARQL Catalogue (catalogue-port D-1 to D-3): the port's implementation over any ``Store``.

It lives in services, not in an adapter: it builds the queries (PD-3, in ``catalogue_queries``) and
the ``Store`` forwards them. ``construct`` is the listing ``CONSTRUCT`` (``listing_query``); ``page``,
in every projection, and ``walk`` read by SELECT, the body and summary pages being keyset pages (D-10).
"""

from collections.abc import AsyncIterator, Iterable

from rdflib import RDF, Graph, URIRef
from rdflib.query import ResultRow

from rdf_persistence.persistence.services import catalogue_queries as q
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
    LookupPlan,
    SearchHits,
    SearchPlan,
)
from rdf_persistence.persistence.services.keyset_query import keys_of, keyset_split
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.persistence.services.listing_query import listing_query
from rdf_persistence.persistence.services.lookup_query import is_empty, lookup_query
from rdf_persistence.persistence.services.search_query import hits_of, search_query
from rdf_persistence.persistence.services.store import Store, result_rows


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
            return await self._bodies(plan)
        if projection == ListProjection.IRI:
            return await self._counted_roots(plan)
        if projection == ListProjection.GRAPH:
            roots = await self._rows(q.roots_query(self._registry, plan, plan.limit, plan.offset))
            return CataloguePage(await self._graphs(_unique(roots), plan), plan.offset)
        return await self._summaries(plan)

    async def lookup(self, plan: LookupPlan) -> list[URIRef]:
        """As ``Catalogue.lookup``: one SELECT (``lookup_query``), the roots in its order."""
        if is_empty(plan):
            return []
        return _unique(await self._rows(lookup_query(self._registry, plan)))

    async def search(self, plan: SearchPlan) -> SearchHits:
        """As ``Catalogue.search``: one SELECT (``search_query``) for one more root than the page holds, which says whether more follow."""
        rows = await self._rows(search_query(self._registry, plan)) if plan.rows else []
        return hits_of(_unique(rows), plan)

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
            rows = await self._rows(q.walk_query(self._registry, plan, after))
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

    async def _counted_roots(self, plan: ListPlan) -> CataloguePage:
        rows = await self._rows(q.counted_roots_query(self._registry, plan))
        total = next(int(str(r.total)) for r in rows if r.total is not None)
        roots = _unique(rows)
        return CataloguePage([(root, Graph()) for root in roots], plan.offset, total)

    async def _summaries(self, plan: ListPlan) -> CataloguePage:
        """The page of roots, the whole listing's size, and for each root its types and the plan's summary predicates (D-6).

        The store's order is kept as the roots first appear (D-12); an item's graph holds the
        statements of the summary alone. The page is a keyset page, as ``keyset_split`` says.
        """
        rows = await self._rows(q.summary_query(self._registry, plan))
        graphs: dict[URIRef, Graph] = {}
        for row in (r for r in rows if r.root is not None):  # the count's rows have no root
            root = URIRef(row.root)
            graph = graphs.setdefault(root, Graph())
            graph.add((root, row.p, row.o) if row.p is not None else (root, RDF.type, row.type))
        roots, offset, total, after = keyset_split(rows, keys_of(rows), plan)
        return CataloguePage([(root, graphs[root]) for root in roots], offset, total, after)

    async def _bodies(self, plan: ListPlan) -> CataloguePage:
        """The page of roots, the whole listing's size, and each root's whole graph: the body projection.

        One SELECT reads the keyed roots of the page and the counts (``BODY_PAGE``), a second the
        graphs (``_graphs``, without the hidden ones). The page is a keyset page, as
        ``keyset_split`` says.

        A root removed between the two reads is left out of the page, which is then short but still
        carries ``next_after`` when more followed: the walk resumes after it, skipping nothing and
        repeating nothing (RISK-12). So a short page does not end a walk; only a page without
        ``next_after`` does.
        """
        rows = await self._rows(q.keyset_query(self._registry, q.BODY_PAGE, plan))
        roots, offset, total, after = keyset_split(rows, keys_of(rows), plan)
        return CataloguePage(await self._graphs(roots, plan), offset, total, after)

    async def _rows(self, text: str) -> list[ResultRow]:
        return result_rows(await self._store.query(self._database, text))

    async def _graphs(self, roots: list[URIRef], plan: ListPlan) -> list[tuple[URIRef, Graph]]:
        """The whole graph of each of ``roots``, in the order of ``roots``, without the graphs ``plan`` hides;
        a root with no graph is left out."""
        if not roots:
            return []
        graphs: dict[URIRef, Graph] = {}
        for row in await self._rows(q.graphs_query(self._registry, roots, plan)):
            graphs.setdefault(URIRef(row.root), Graph()).add((row.s, row.p, row.o))
        return [(root, graphs[root]) for root in roots if root in graphs]


def _unique(rows: Iterable[ResultRow]) -> list[URIRef]:
    """The roots of ``rows`` in the order they first appear; a row with no root (the count's) is skipped."""
    return list(dict.fromkeys(URIRef(row.root) for row in rows if row.root is not None))
