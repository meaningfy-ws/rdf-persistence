"""The port that checks a caller's access below every surface, and the catalogue that obeys it (enforcement-in-the-core D-4).

``ScopeGuard`` is what a session's scope asks before it reads or commits an aggregate; the access
theme implements it, the persistence services only call it. The guard makes no store call itself
(RISK-4): it answers from the policy it holds. ``GuardedCatalogue`` leaves the guard's hidden graphs
out of every listing before it is paged. The commit's change (``CommitChange``, ``ChangeKind``) is a
generated model of ``rp_persistence_services``.
"""

from collections.abc import AsyncIterator, Iterable, Sequence
from contextlib import AbstractContextManager
from typing import Protocol

from rdflib import Graph, URIRef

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

    def refuses_predicate(self, class_iris: Iterable[str], predicate: str) -> bool:
        """Whether ``predicate`` is a protected slot the caller may not read in any of ``class_iris``."""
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
        hidden = {*(plan.hidden_graphs or []), *self._guard.hidden()}
        return plan.replaced(hidden_graphs=sorted(hidden) or None)

    async def construct(self, plan: ListPlan) -> Graph:
        return await self._inner.construct(self._hiding(plan))

    async def page(self, plan: ListPlan) -> CataloguePage:
        return await self._inner.page(self._hiding(plan))

    async def lookup(self, plan: LookupPlan) -> list[URIRef]:
        return await self._inner.lookup(self._hiding(plan))

    async def search(self, plan: SearchPlan) -> SearchHits:
        return await self._inner.search(self._hiding(plan))

    async def walk(self, plan: ListPlan) -> AsyncIterator[CataloguePage]:
        async for page in self._inner.walk(self._hiding(plan)):
            yield page
