"""The port that checks a caller's access below every surface, and the catalogue that obeys it (enforcement-in-the-core D-4).

``ScopeGuard`` is what a session's scope asks before it reads or commits an aggregate; the access
theme implements it, the persistence services only call it. The guard makes no store call itself
(RISK-4): it answers from the policy it holds. ``GuardedCatalogue`` leaves the guard's hidden graphs
out of every listing before it is paged. The commit's change (``CommitChange``, ``ChangeKind``) is a
generated model of ``rp_persistence_services``.
"""

from collections.abc import AsyncIterator, Iterable, Iterator, Sequence
from contextlib import AbstractContextManager
from dataclasses import replace
from typing import Protocol

from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.catalogue import Catalogue, CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    CommitChange,
    ListPlan,
    LookupPlan,
    SearchHits,
    SearchPlan,
)


class ScopeGuard(Protocol):
    """The caller's check of one session: reads, the graphs hidden from it, and commits."""

    def require_read(self, iri: str) -> None:
        """Return if the caller may read the aggregate ``iri``.

        Raises:
            NotFound: The aggregate is outside the caller's grants.
            Forbidden: A prohibition of ``read`` hides it.
        """
        ...

    def may_read(self, iri: str) -> bool:
        """Whether the caller may read the aggregate ``iri``."""
        ...

    def hidden(self) -> frozenset[str]:
        """The graphs of the aggregates a listing leaves out, before it is paged."""
        ...

    def visible(self, root: str, graph: Graph) -> Graph:
        """``graph``, the stored triples of the aggregate ``root``, without what the caller may not read.

        Protected slots the caller holds no role for are dropped, and the parts only they reached;
        the tracking statements stay. ``graph`` itself comes back when nothing is hidden or the task
        is trusted.
        """
        ...

    @property
    def has_slot_rules(self) -> bool:
        """Whether the policy protects any slot, for every caller."""
        ...

    def completed(self, root: str, body: Graph, stored: Graph | None) -> Graph:
        """``body``, a replace of the aggregate ``root``, with the stored statements the caller may not read kept.

        ``stored`` is the aggregate as stored, none when nothing is.

        Raises:
            InvalidBody: The body names a part stored but outside the caller's view.
            Forbidden: The body drops or re-mints a part holding a hidden statement, or states one.
        """
        ...

    def visible_in_listing(self, roots: Iterable[str], graph: Graph) -> Graph:
        """As ``visible`` for ``graph`` holding the aggregates ``roots`` of a listing, with the tenant's roles."""
        ...

    def refuses_predicate(self, class_iris: Iterable[str], predicate: str) -> bool:
        """Whether ``predicate`` is a protected slot the caller may not read in any of ``class_iris``."""
        ...

    def refused_slot(self, predicate: str, class_iris: Iterable[str] | None = None) -> str | None:
        """The name of the protected slot ``predicate`` the caller may not read in any of ``class_iris``
        (every class with a protected slot when none are given), or none."""
        ...

    def protects(self, predicate: str) -> bool:
        """Whether ``predicate`` is protected in any class, for every caller, inside a trusted block or not."""
        ...

    def require_listing(self) -> None:
        """Return if the caller may list the aggregates of the tenant.

        Raises:
            Forbidden: The caller may not read the tenant, so a listing is no business of theirs; it
                names nothing.
        """
        ...

    async def require_commit(self, changes: Sequence[CommitChange]) -> None:
        """Return if the caller may make every one of ``changes``.

        Raises:
            Forbidden: The caller may not make one of them; the first refusal, naming nothing hidden.
        """
        ...

    def trusted(self, verb: str) -> AbstractContextManager[None]:
        """A block in which the toolkit acts for itself, named ``verb``: no check is made inside it."""
        ...

    @property
    def is_trusted(self) -> bool:
        """Whether the current task is inside a ``trusted`` block."""
        ...

    @property
    def agent(self) -> str | None:
        """The service agent acting for the session's principal, or none."""
        ...


def _asked_predicates(plan: ListPlan) -> Iterator[tuple[str, list[str] | None]]:
    """Each predicate ``plan`` filters or sorts by, with the classes to judge it in (none: every class with a rule)."""
    family = plan.targets or [plan.target]
    for condition in [*(plan.conditions or []), *(plan.any_of or []), *(plan.match_any or [])]:
        yield condition.predicate, None if condition.via else family
        for hop in condition.via or []:
            yield hop, None
    if plan.sort_by is not None:
        yield plan.sort_by, family


class GuardedCatalogue:
    """A ``Catalogue`` that adds the guard's hidden graphs to the plan of every read it forwards.

    Outside a trusted block an enumeration is refused when the caller may not list the tenant
    (``require_listing``), and a plan that names its IRIs keeps those the caller may read; inside
    one nothing is added or checked. It makes no call of its own to the
    store.
    """

    def __init__(self, inner: Catalogue, guard: ScopeGuard) -> None:
        self._inner = inner
        self._guard = guard

    def _hiding[P: (ListPlan, LookupPlan, SearchPlan)](self, plan: P) -> P:
        if self._guard.is_trusted:
            return plan
        if isinstance(plan, ListPlan) and plan.iris is not None:
            # a plan that names its IRIs is no enumeration: it keeps the ones the caller may read
            plan = plan.replaced(iris=[i for i in plan.iris if self._guard.may_read(i)])
        else:  # a lookup or a search by text, or a listing, enumerates the tenant
            self._guard.require_listing()
        if isinstance(plan, ListPlan):
            self._refuse_protected(plan)
        hidden = {*(plan.hidden_graphs or []), *self._guard.hidden()}
        return plan.replaced(hidden_graphs=sorted(hidden) or None)

    def _refuse_protected(self, plan: ListPlan) -> None:
        """Raise unless every predicate ``plan`` filters or sorts by may be read by the caller (D-4).

        A direct condition is judged in the plan's family, the class and every descendant: a rule on
        one descendant refuses it, which is conservative. A predicate reached through references, or
        a ``via`` hop, is judged in every class with a rule.

        Raises:
            BadQuery: Naming the slot of the rule.
        """
        for predicate, classes in _asked_predicates(plan):
            if (slot := self._guard.refused_slot(predicate, classes)) is not None:
                raise BadQuery(f"the slot {slot} cannot be used to filter or sort this listing")

    def _shown(self, roots: Iterable[str], graph: Graph) -> Graph:
        return self._guard.visible_in_listing(roots, graph)

    def _shown_page(self, page: CataloguePage) -> CataloguePage:
        items = [(root, self._shown([str(root)], graph)) for root, graph in page.items]
        return replace(page, items=items)

    async def construct(self, plan: ListPlan) -> Graph:
        graph = await self._inner.construct(self._hiding(plan))
        if self._guard.is_trusted:
            return graph
        listed = {URIRef(iri) for iri in plan.targets or [plan.target]}
        roots = [str(s) for s, t in graph.subject_objects(RDF.type) if t in listed]
        return self._shown(roots, graph)

    async def page(self, plan: ListPlan) -> CataloguePage:
        page = await self._inner.page(self._hiding(plan))
        return page if self._guard.is_trusted else self._shown_page(page)

    async def lookup(self, plan: LookupPlan) -> list[URIRef]:
        return await self._inner.lookup(self._hiding(plan))

    async def search(self, plan: SearchPlan) -> SearchHits:
        return await self._inner.search(self._hiding(plan))

    async def walk(self, plan: ListPlan) -> AsyncIterator[CataloguePage]:
        async for page in self._inner.walk(self._hiding(plan)):
            yield page if self._guard.is_trusted else self._shown_page(page)
