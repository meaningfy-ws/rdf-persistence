"""The kit's sessions for a caller: opened with the caller's guard (enforcement-in-the-core D-6).

``ServiceKit.session`` checks nothing; a caller's session is one of these, so the policy is asked
below every surface. The kit keeps the public names and delegates here.
"""

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import TYPE_CHECKING

from rdflib import Graph

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.session import Session

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class CallerSessions:
    """Builds the guard of a caller and opens the sessions that carry it; reads the kit's policy at each call."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    def guard(self, caller: VerifiedCaller, access: CallerAccess) -> CallerGuard:
        """The guard of ``caller``, holding ``access`` in its tenant, from the kit's policy.

        The guard is built before its session is opened, so it cannot read through that session: its
        reader of a root's assignees (asked only when a relation role is tried, D-9) and its reader of
        a root's stored graph (for the commit check on slots, D-6) each open a short session of the
        toolkit on the tenant for the one read.
        """
        tenancy, tenant = self._kit.tenancy, access.tenant

        def toolkit_session() -> AbstractAsyncContextManager[Session]:
            return tenancy.tenant_session(tenant, tenancy.toolkit)

        async def assignees(root: str) -> frozenset[str]:
            async with toolkit_session() as session:
                return await session.assignees(root)

        async def stored(root: str) -> Graph:
            async with toolkit_session() as session:
                graph, _, _ = await session.stored_graph(root)
                return graph

        return CallerGuard(self._kit.policy, caller, access, assignees=assignees, stored=stored)

    def checked_session(
        self, caller: VerifiedCaller, access: CallerAccess
    ) -> AbstractAsyncContextManager[Session]:
        """A session on the tenant of ``access`` for ``caller``, checked by ``guard(caller, access)``."""
        return self._kit.tenancy.tenant_session(
            access.tenant, Principal(id=caller.principal), guard=self.guard(caller, access)
        )

    @asynccontextmanager
    async def caller_session(
        self, caller: VerifiedCaller, tenant_id: str, action: Action = Action.READ
    ) -> AsyncIterator[Session]:
        """The caller's session on the tenant whose id in a path is ``tenant_id``, once ``action`` is allowed there.

        One query loads the caller's access; the session then checks every read and write.

        Raises:
            NotFound: The tenant is not visible to the caller.
            Forbidden: The caller may see the tenant but not take ``action``.
        """
        access = await self._kit.gate.tenant_access(caller, tenant_id, action)
        async with self.checked_session(caller, access) as session:
            yield session
