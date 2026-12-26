"""The two dependencies every route has: the verified caller, and the access check (PD-9).

The token is verified first, then the caller's grants in the tenant are loaded in one query and the
route's action is checked on its target. A refusal is raised before the route's own code runs.
"""

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Annotated, Any, Final

from fastapi import Depends, Header, Request

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.caller_access import load_caller_access
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised
from rdf_persistence.api.entrypoints.need import Need, Scope
from rdf_persistence.core.domain.exceptions import BadQuery, InvalidToken, NotFound
from rdf_persistence.iris.domain.layout import root_of_graph

if TYPE_CHECKING:  # the kit builds its gate, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit

BEARER_SCHEME: Final = "bearer"
TARGET: Final = "target"  # the query key of a route that names its aggregate by IRI


class Gate:
    """Builds the dependencies of the routes of one service."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    async def caller(self, authorization: Annotated[str | None, Header()] = None) -> VerifiedCaller:
        """The caller the request's bearer token identifies.

        Raises:
            InvalidToken: No bearer token, or one the verifier refuses.
        """
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != BEARER_SCHEME or not token.strip():
            raise InvalidToken("a bearer token is required")
        return await self._kit.verifier.verify(token.strip())

    async def check(
        self, caller: VerifiedCaller, tenant: str, target: str, action: Action
    ) -> CallerAccess:
        """The caller's access to ``tenant``, after checking that it may take ``action`` on ``target``.

        Raises:
            NotFound: The tenant or the target is not visible to the caller.
            Forbidden: The caller may see it but not take ``action``.
        """
        system = self._kit.system_database
        access = await load_caller_access(
            self._kit.store, system, tenant, caller.principal, iris=self._kit.iris
        )
        if target == tenant:  # the tenant has no assignees: no relation can hold there
            self._kit.policy.decide(caller, access, target, action)
        else:
            await self._kit.guard(caller, access).decide(action, target)
        return access

    async def tenant_access(self, caller: VerifiedCaller, t: str, action: Action) -> CallerAccess:
        """The caller's access to the tenant whose id in the path is ``t``, if it may take ``action`` there."""
        tenant = self._kit.tenant_iri(t)
        return await self.check(caller, tenant, tenant, action)

    async def entry(self, caller: VerifiedCaller, t: str) -> CallerAccess:
        """The caller's access to the tenant whose id in the path is ``t``, if it may read anything there.

        It gives no right to data: each act is still checked on its own target.

        Raises:
            NotFound: The tenant is not visible to the caller.
            Forbidden: The caller may see the tenant, but read neither it nor an aggregate it has a grant on.
        """
        kit, tenant = self._kit, self._kit.tenant_iri(t)
        access = await load_caller_access(
            kit.store, kit.system_database, tenant, caller.principal, iris=kit.iris
        )
        granted = (str(root_of_graph(g.target)) for g in access.grants or [] if g.target != tenant)
        if not any(kit.policy.may(caller, access, iri, Action.READ) for iri in (tenant, *granted)):
            kit.policy.decide(caller, access, tenant, Action.READ)
        return access

    async def aggregate_access(
        self, caller: VerifiedCaller, t: str, rp_path: str, aggregate_id: str, action: Action
    ) -> Authorised:
        """The access, and the aggregate IRI it was checked on, which the route then uses as it is."""
        tenant = self._kit.tenant_iri(t)
        target = self._kit.aggregates.iri_of(tenant, rp_path, aggregate_id)
        access = await self.check(caller, tenant, target, action)
        return self.authorised(caller, access, target)

    @staticmethod
    def authorised(caller: VerifiedCaller, access: CallerAccess, target: str) -> Authorised:
        """The one place an ``Authorised`` is built, so the caller's global roles are never left out."""
        return Authorised(
            principal=caller.principal,
            agent=caller.agent,
            caller_access=access,
            checked_target=target,
            global_roles=caller.global_roles,
        )

    def need(self, need: Need, rp_path: str | None = None) -> Any:
        """The dependency that checks ``need``, marked with it; ``None`` when nothing is needed.

        The route's documentation is built from the same ``need``, so the two cannot disagree.
        ``rp_path`` is the class's path, for a need on the aggregate.
        """
        action = need.action  # set with the tenant and aggregate scopes, by ``Need``
        dependency: Any
        match need.scope:
            case Scope.NOTHING:
                return None
            case Scope.TOKEN:
                dependency = self.token()
            case Scope.TENANT_CREATION:
                dependency = self.tenant_creation()
            case Scope.TENANT_RESTORE:
                dependency = self.tenant_restore()
            case Scope.TENANT if action:
                dependency = self.tenant(action)
            case Scope.AGGREGATE if action and rp_path is not None:
                dependency = self.aggregate(rp_path, action)
            case _:
                raise ValueError("a need on the aggregate names the class's rp_path")
        dependency.need = need
        return dependency

    def token(self) -> Callable[..., Awaitable[VerifiedCaller]]:
        """A dependency: the verified caller, and nothing more."""

        as_caller = Depends(self.caller)

        async def permitted(caller: VerifiedCaller = as_caller) -> VerifiedCaller:
            return caller

        return permitted

    def tenant_creation(self) -> Callable[..., Awaitable[VerifiedCaller]]:
        """A dependency: the verified caller, once the tenant-creation rule allows it (no tenant is read)."""

        as_caller = Depends(self.caller)

        async def permitted(caller: VerifiedCaller = as_caller) -> VerifiedCaller:
            self._kit.require_tenant_creator(caller)
            return caller

        return permitted

    def tenant_restore(self) -> Callable[..., Awaitable[VerifiedCaller]]:
        """A dependency: the verified caller, once the tenant-restore rule allows it (no tenant is read)."""

        as_caller = Depends(self.caller)

        async def permitted(caller: VerifiedCaller = as_caller) -> VerifiedCaller:
            self._kit.require_tenant_restorer(caller)
            return caller

        return permitted

    def tenant(self, action: Action) -> Callable[..., Awaitable[CallerAccess]]:
        """A dependency: ``action`` on the tenant of the path."""

        as_caller = Depends(self.caller)

        async def permitted(t: str, caller: VerifiedCaller = as_caller) -> CallerAccess:
            return await self.tenant_access(caller, t, action)

        return permitted

    def target(self, need: Need) -> Any:
        """A dependency: ``need`` on the aggregate the query's one ``target`` names, in the tenant of the path.

        ``need`` is a need on the aggregate. A ``target`` that is missing or repeated is a
        ``BadQuery``; one that is no aggregate IRI of the tenant is ``NotFound``, as is one the
        caller can see nothing of: one answer for both.
        """
        action = need.action
        if need.scope is not Scope.AGGREGATE or action is None:
            raise ValueError("a target is checked for a need on the aggregate")
        as_caller = Depends(self.caller)

        async def permitted(
            t: str, request: Request, caller: VerifiedCaller = as_caller
        ) -> Authorised:
            iris = self._kit.iris
            tenant = self._kit.tenant_iri(t)
            targets = request.query_params.getlist(TARGET)
            if len(targets) != 1:
                raise BadQuery(f"exactly one {TARGET} is taken")
            target = targets[0]
            if not iris.is_aggregate(tenant, target) or iris.aggregate_id_of(target) is None:
                raise NotFound(f"no aggregate {target} in tenant {tenant}")
            access = await self.check(caller, tenant, target, action)
            return self.authorised(caller, access, target)

        marked: Any = permitted  # marked with its need, as ``Gate.need`` marks its dependencies
        marked.need = need
        return marked

    def aggregate(self, rp_path: str, action: Action) -> Callable[..., Awaitable[Authorised]]:
        """A dependency: ``action`` on the aggregate of the path, below ``rp_path``."""

        as_caller = Depends(self.caller)

        async def permitted(
            t: str, aggregate_id: str, caller: VerifiedCaller = as_caller
        ) -> Authorised:
            return await self.aggregate_access(caller, t, rp_path, aggregate_id, action)

        return permitted
