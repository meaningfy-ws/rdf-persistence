"""The SPARQL Catalogue (catalogue-port D-1 to D-3): the port's implementation over any ``Store``.

It lives in services, not in an adapter: it builds the queries (PD-3) and the ``Store`` forwards
them. ``construct`` is the listing ``CONSTRUCT`` (``listing_query``); ``page``, in every projection, and
``walk`` read by SELECT, the body and summary pages being keyset pages (D-10).
"""

from collections.abc import AsyncIterator, Iterable
from typing import cast

from rdflib import RDF, Graph, Literal, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import SparqlTerm, fill, join, order_by, term, term_list
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.cursor import key_of, literal_text
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
    LookupPlan,
    SearchHits,
    SearchPlan,
)
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.persistence.services.listing_query import (
    COUNT,
    MATCHING,
    PAGE_BY_IRI,
    PAGE_BY_SLOT,
    listing_query,
    plan_targets,
    plan_terms,
)
from rdf_persistence.persistence.services.lookup_query import is_empty, lookup_query
from rdf_persistence.persistence.services.search_query import hits_of, search_query
from rdf_persistence.persistence.services.store import Store, result_rows
from rdf_persistence.schema.services import vocabulary as v

# The page of roots with the size of the whole listing: the count is the one row with no root.
_COUNTED_ROOTS = "SELECT ?total ?root ?key WHERE { { %s } UNION { %s } } ORDER BY $order"
# The summary of a page: its roots' types and summary predicates, the size of the whole listing and, past
# a position, the matches up to it (each one row with no root).
# The page roots' graphs are those `_GRAPHS_OF` reads: the aggregate graphs each owns, but the hidden.
_SUMMARY = (
    "SELECT DISTINCT ?total ?before ?root ?key ?root_key ?type ?p ?o WHERE { { %(count)s } %(before)s "
    "UNION { { %(page)s } "
    "GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root } "
    "FILTER (?graph NOT IN ($hidden)) "
    "GRAPH ?graph { { ?root a ?type } UNION { ?root ?p ?o VALUES ?p { $summary } } } } } ORDER BY $order"
)
# The keyed roots of a body page, the size of the whole listing and, past a position, the matches up to
# it (each one row with no root); the graphs are read after it (`_GRAPHS_OF`).
_BODY_PAGE = (
    "SELECT DISTINCT ?total ?before ?root ?key ?root_key WHERE { { %(count)s } %(before)s "
    "UNION { %(page)s } } ORDER BY $order"
)
# The matches up to a position: those the keyset filter leaves out.
_BEFORE = " UNION { SELECT (COUNT(DISTINCT ?root) AS ?before) WHERE { %(keyed)s $before } }"
# Each root with the text it is ordered by, the root's own text last (D-10, D-12).
_KEYED_BY_IRI = MATCHING + " BIND (STR(?root) AS ?root_key)"
# By a slot: an IRI or a language string sorts by its text, as SPARQL's `<` is no order on them (D-10).
# One key per root, the smallest over all its matching graphs, so a page limits roots, not graphs.
_KEYED_BY_SLOT = (
    "{ SELECT ?root "
    "(MIN(?text) AS ?key) "
    "WHERE { "
    + MATCHING
    + " OPTIONAL { GRAPH ?graph { ?root $p_sort ?value } }"
    # A BIND over no value leaves ?text unbound on every store; inside the aggregate the same
    # error would be a bound error-text literal in rdflib (D-43).
    + ' BIND (IF(isIRI(?value), STR(?value), IF(LANG(?value) != "", STR(?value), ?value)) AS ?text) }'
    # With no match the engine still answers one group with no root, which would join every graph.
    + " GROUP BY ?root HAVING (BOUND(?root)) } BIND (STR(?root) AS ?root_key)"
)
# A keyset page: the roots past the position, in order, one more than a page to know whether more follow.
# One row per root, without its graphs: a root in two matching graphs fills one place of the page.
_KEYSET_PAGE = (
    "SELECT DISTINCT ?root ?key ?root_key WHERE { %(keyed)s $after } "
    "ORDER BY $order LIMIT $limit OFFSET $offset"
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
            return await self._bodies(plan)
        if projection == ListProjection.IRI:
            return await self._counted_roots(plan)
        if projection == ListProjection.GRAPH:
            roots = await self._rows(self._roots_query(plan, plan.limit, plan.offset))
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
        statements of the summary alone. The page is a keyset page, as ``_keyset_split`` says.
        """
        rows = await self._rows(self._summary_query(plan))
        graphs: dict[URIRef, Graph] = {}
        for row in (r for r in rows if r.root is not None):  # the count's rows have no root
            root = URIRef(row.root)
            graph = graphs.setdefault(root, Graph())
            graph.add((root, row.p, row.o) if row.p is not None else (root, RDF.type, row.type))
        roots, offset, total, after = _keyset_split(rows, _keys_of(rows), plan)
        return CataloguePage([(root, graphs[root]) for root in roots], offset, total, after)

    async def _bodies(self, plan: ListPlan) -> CataloguePage:
        """The page of roots, the whole listing's size, and each root's whole graph: the body projection.

        One SELECT reads the keyed roots of the page and the counts (``_BODY_PAGE``), a second the
        graphs (``_graphs``, without the hidden ones). The page is a keyset page, as
        ``_keyset_split`` says.

        A root removed between the two reads is left out of the page, which is then short but still
        carries ``next_after`` when more followed: the walk resumes after it, skipping nothing and
        repeating nothing (RISK-12). So a short page does not end a walk; only a page without
        ``next_after`` does.
        """
        rows = await self._rows(self._keyset_query(_BODY_PAGE, plan))
        roots, offset, total, after = _keyset_split(rows, _keys_of(rows), plan)
        return CataloguePage(await self._graphs(roots, plan), offset, total, after)

    def _summary_query(self, plan: ListPlan) -> str:
        """The keyset query of a summary page: one root more than ``plan.limit``, past ``plan.after``."""
        return self._keyset_query(
            _SUMMARY, plan, summary=join(term(URIRef(p)) for p in plan.summary_predicates or [])
        )

    def _keyset_query(self, template: str, plan: ListPlan, **extra: SparqlTerm) -> str:
        """``template`` filled for a keyset page: one root more than ``plan.limit``, past ``plan.after``.

        ``template`` takes ``%(count)s`` (the count), ``%(before)s`` (the count of the matches before
        the position, empty without one) and ``%(page)s`` (the keyset page); ``extra`` are its own
        terms.
        """
        by_slot, down = plan.sort_by is not None, bool(plan.descending)
        keyed = _KEYED_BY_SLOT if by_slot else _KEYED_BY_IRI
        past = _keyset_filter(plan)
        terms = self._terms(plan, plan.limit + 1, offset=0 if past else None)
        terms["order"] = (
            order_by(("key", down), ("root_key", False))
            if by_slot
            else order_by(("root_key", down))
        )
        terms["after"] = SparqlTerm(f"FILTER ({past})" if past else "")
        before = ""
        if past:
            before = _BEFORE % {"keyed": keyed}
            terms["before"] = SparqlTerm(f"FILTER (!({past}))")
        return fill(
            template % {"count": COUNT, "before": before, "page": _KEYSET_PAGE % {"keyed": keyed}},
            **terms,
            **extra,
            targets=plan_targets(plan),
        )

    async def _rows(self, text: str) -> list[ResultRow]:
        return result_rows(await self._store.query(self._database, text))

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


def _keyset_split(
    rows: list[ResultRow], keys: dict[URIRef, Literal | None], plan: ListPlan
) -> tuple[list[URIRef], int, int, KeysetPosition | None]:
    """The roots of a keyset page (D-10), its ``offset``, the listing's ``total`` and the position after it.

    ``keys`` holds the page's roots in the store's order, each with its sort key, one more than
    ``plan.limit`` when more follow; then the position is the one after the page's last root, and
    none otherwise. Past ``plan.after`` the ``offset`` is the number of matches up to the position
    (``plan.offset`` is then not read); without one it is ``plan.offset``.

    Raises:
        StoreUnavailable: The store answered without the count row.
    """
    total = next((int(str(r.total)) for r in rows if r.total is not None), None)
    if total is None:
        raise StoreUnavailable("the store answered a listing page without its count")
    offset = next((int(str(r.before)) for r in rows if r.before is not None), plan.offset)
    roots = list(keys)
    if len(roots) <= plan.limit:
        return roots, offset, total, None
    last = roots[plan.limit - 1]
    return (
        roots[: plan.limit],
        offset,
        total,
        _position(last, keys[last], by_slot=plan.sort_by is not None),
    )


def _keys_of(rows: list[ResultRow]) -> dict[URIRef, Literal | None]:
    """The roots of a keyset page's ``rows`` in the store's order, each with its sort key."""
    return {
        URIRef(r.root): cast(Literal | None, r.key)  # a key is a text or a native literal
        for r in rows
        if r.root is not None  # the count's rows have no root
    }


def _position(root: URIRef, key: Literal | None, *, by_slot: bool) -> KeysetPosition:
    """The position after ``root``, whose sort key is ``key`` (none: it holds no value of the sort slot)."""
    if key is None:
        return KeysetPosition(after_key_absent=by_slot, after_root=str(root))
    return KeysetPosition(after_key=literal_text(key), after_root=str(root))


def _keyset_filter(plan: ListPlan) -> str | None:
    """The condition, on ``?key`` and ``?root_key``, that holds for the matches after ``plan.after``; none without a position.

    The total order is the sort key, then the root's text ascending (D-10): no key comes first
    ascending and last descending, as SPARQL orders an unbound variable. Every comparison of the key
    is guarded by ``BOUND``, so the condition never errors and ``!(...)`` counts the matches up to
    the position.
    """
    after = plan.after
    if after is None:
        return None
    later = f"?root_key > {term(Literal(after.after_root))}"
    down = bool(plan.descending)
    if plan.sort_by is None:
        return f"?root_key {'<' if down else '>'} {term(Literal(after.after_root))}"
    key = key_of(after)
    if key is None:
        return f"!BOUND(?key) && {later}" if down else f"(!BOUND(?key) && {later}) || BOUND(?key)"
    if down:
        return f"!BOUND(?key) || ?key < {term(key)} || (?key = {term(key)} && {later})"
    return f"BOUND(?key) && (?key > {term(key)} || (?key = {term(key)} && {later}))"


def _unique(rows: Iterable[ResultRow]) -> list[URIRef]:
    """The roots of ``rows`` in the order they first appear; a row with no root (the count's) is skipped."""
    return list(dict.fromkeys(URIRef(row.root) for row in rows if row.root is not None))
