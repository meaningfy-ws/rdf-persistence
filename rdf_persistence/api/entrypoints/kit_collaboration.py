"""The kit's collaboration and the release of assignees (split-the-api-kit D-2, DD-9).

``ServiceKit`` keeps each public name as a delegate. The part reads the kit's public attributes at each call
and calls the kit's own public methods (``guard``, ``release_assignees``) through the kit, so a test that
patches them on an instance is heard.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from typing import TYPE_CHECKING

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.access.services.caller_access import load_caller_access
from rdf_persistence.access.services.identity import named_principals
from rdf_persistence.api.entrypoints.assignee_release import (
    release_after_grants,
    release_everywhere,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    AssignablePrincipal,
    Authorised,
)
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.workflow.services.assignments import Assignments, assignable_principals

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class KitCollaboration:
    """The collaboration a route opens and the release of assignees after a grant change; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    @asynccontextmanager
    async def collaboration(self, authorised: Authorised) -> AsyncIterator[Collaboration]:
        """A collaboration on the tenant of ``authorised``, acting as its principal with its global roles.

        ``authorised`` must be the answer of ``require``, ``require_aggregate``, ``require_principal``
        or ``authorise``, never one built by hand: the collaboration trusts its principal and global roles, and checks access itself on
        every call.
        """
        kit = self._kit
        caller = kit.caller_of(authorised)
        access = authorised.caller_access
        async with self._collaboration(caller, access, kit.guard(caller, access)) as opened:
            yield opened

    async def release_assignees(self, tenant: str, caller: VerifiedCaller) -> None:
        """Release, on every aggregate under a workflow, the assignees who may no longer read it.

        Call it after the grants of ``tenant`` changed (the grants route does): it reads the tenant's
        access record and stores each aggregate without the assignees that record no longer lets
        read it, with an ``Assignment`` naming ``caller`` as its agent and the principals released.
        It checks no right of ``caller``: it is a system act after the grant change, which the
        caller's right to administer already allowed. An aggregate it cannot store is logged and
        left; running it again changes nothing once it is done.

        It returns at once when the schema does not import the module rp_workflow, or the tenant
        is not active (a tenant being deleted lets no one read: the release would strip every
        assignee).

        Raises:
            NotFound: The tenant has no access record.
            DatabaseGone: The tenant database does not exist.
        """
        kit = self._kit
        if kit.view.get_class("Assignment") is None:
            return
        record, _ = await kit.tenancy.records.get(tenant)
        if record.state != TenantState.ACTIVE:
            return
        access = kit.tenancy.records.caller_access(record)
        async with kit.tenancy.tenant_session(
            access.tenant, Principal(id=caller.principal), may_read=lambda _iri: True
        ) as session:
            assignments = Assignments(
                session,
                view=kit.view,
                policy=kit.policy,
                mapper=kit.mapper,
                caller=caller,
                access=access,
                workflows=kit.workflows,
            )
            await assignments.release_unreadable()

    async def assignable(self, access: CallerAccess, limit: int, offset: int) -> AssignablePage:
        """One page of the principals of the tenant of ``access`` who may be assigned, sorted by principal.

        The tenant's record is read once, and ``assignable_principals`` decides who is listed by the
        whole record (not the caller's slice); ``total`` counts them all. Only the page's principals
        are named, in one call of the identity port; a port that is not wired, is down or does not
        know a principal leaves the name out (``named_principals``), and ``names_read`` tells the last
        case from the others. The caller's right to read the tenant is the route's to check, and the
        page's ``caller`` is set by ``surface_around.assignable_in``: ``access`` does not hold the
        principal.

        Raises:
            NotFound: The tenant has no access record.
        """
        kit = self._kit
        record, _ = await kit.tenancy.records.get(access.tenant)
        listed = assignable_principals(
            kit.tenancy.records.caller_access(record), kit.policy, access.tenant
        )
        page = listed[offset : offset + limit]
        names, names_read = await named_principals(
            kit.identity, kit.iris, [item.assignable_principal for item in page]
        )
        return AssignablePage(
            principals=[
                AssignablePrincipal(
                    principal=item.assignable_principal,
                    tenant_roles=item.assignable_roles,
                    display_name=names.get(item.assignable_principal),
                )
                for item in page
            ],
            total=len(listed),
            limit=limit,
            offset=offset,
            names_read=names_read,
        )

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: Principal
    ) -> str:
        """Replace the grants of ``tenant`` and release the assignees who may no longer read it; answers the new version.

        Use it where ``Tenancy.set_grants`` would do: the grants route calls it. The release
        names ``principal`` as the agent of each ``Assignment``. A release that fails is logged
        at ERROR and does not undo the grants: the next change of grants finishes it.

        Raises:
            NotFound: The tenant has no access record.
            UnknownRole: A grant names a role not defined at its target's level; nothing changed.
            InvalidGrant: A target is foreign to the tenant or an assignee is not an IRI; nothing changed.
            Conflict: The record is no longer at ``if_version``; nothing changed.
            InvalidBody: A grant validator refuses ``grants``; nothing changed.
        """
        kit = self._kit
        version = await kit.tenancy.records.set_grants(tenant, grants, if_version, principal)
        caller = VerifiedCaller(principal=principal.id, global_roles=[])
        await release_after_grants(tenant, caller, kit.release_assignees)
        return version

    async def release_assignees_everywhere(self) -> None:
        """Release the unreadable assignees of every active tenant that is not set aside, in IRI order.

        The start-up calls it after a migration dropped a role. The toolkit's principal is the agent
        of each ``Assignment``. A tenant whose release fails is logged at ERROR and the next one
        goes on; a listing of the tenants that fails is logged at ERROR too; it never raises.
        """
        kit = self._kit
        caller = VerifiedCaller(principal=kit.tenancy.toolkit.id, global_roles=[])
        await release_everywhere(kit.tenancy, caller, kit.release_assignees)

    @asynccontextmanager
    async def _collaboration(
        self, caller: VerifiedCaller, access: CallerAccess, guard: ScopeGuard
    ) -> AsyncIterator[Collaboration]:
        kit = self._kit
        async with kit.tenancy.tenant_session(
            access.tenant, Principal(id=caller.principal), guard=guard
        ) as session:
            yield Collaboration(
                session,
                view=kit.view,
                policy=kit.policy,
                iris=kit.iris,
                mapper=kit.mapper,
                models=kit.models,
                listings=kit.listings,
                caller=caller,
                access=access,
                workflows=kit.workflows,
                access_of=partial(
                    load_caller_access,
                    kit.store,
                    kit.system_database,
                    access.tenant,
                    iris=kit.iris,
                ),
            )
