"""The postconditions of ``AccessRules``'s decisions (INV-2): pure checks, each stating a fact from the inputs.

A parameter named ``self`` is the ``AccessRules`` whose method the condition is on; ``icontract`` passes
every argument by name.
"""

from collections.abc import Sequence
from typing import TYPE_CHECKING

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition
from rdf_persistence.iris.domain.layout import graph_iri

if TYPE_CHECKING:
    from rdf_persistence.access.services.access import AccessRules

# In ``tenant_creator_roles``, the entry that lets any verified caller create a tenant.
CREATOR_ANY = "*"


def _scope_of(access: CallerAccess, target_iri: str) -> set[str]:
    """The targets whose rules apply, for a contract: the tenant, and the aggregate's graph."""
    if target_iri == access.tenant:
        return {access.tenant}
    return {access.tenant, str(graph_iri(target_iri))}


def no_prohibition_applies(
    self: "AccessRules",
    caller: VerifiedCaller,
    access: CallerAccess,
    target_iri: str,
    action: Action,
) -> bool:
    """No Prohibition of the caller on the tenant or the target's graph names ``action`` or ``read``."""
    scope = _scope_of(access, target_iri)
    return not any(
        p.assignee == caller.principal
        and p.target in scope
        and p.action in (action, Action.READ)  # every action implies read
        for p in access.prohibitions or []
    )


def a_grant_or_role_permits(  # noqa: PLR0913 -- icontract passes require's arguments by name
    self: "AccessRules",
    caller: VerifiedCaller,
    access: CallerAccess,
    target_iri: str,
    action: Action,
    relations: frozenset[RelationCondition],
) -> bool:
    """A grant or a global role permits ``action``, or the assignee's relation role does."""
    permissions = self._permissions
    scope = _scope_of(access, target_iri)
    return permissions.allows(permissions.permitted_actions(caller, access, scope), action) or (
        action != Action.READ
        and RelationCondition.ASSIGNEE in relations
        and action in permissions.relation_actions(caller, access, scope)
    )


def a_global_role_permits_on_application_data(
    self: "AccessRules", caller: VerifiedCaller, action: Action
) -> bool:
    """A role the caller's token carries, defined at level ``system``, permits ``action``."""
    return self._permissions.allows(self._permissions.system_actions(caller), action)


def a_creator_role_is_held(
    self: "AccessRules", caller: VerifiedCaller, creator_roles: Sequence[str]
) -> bool:
    """``creator_roles`` lets any caller create, or names one of the caller's global roles."""
    return CREATOR_ANY in creator_roles or any(
        role in creator_roles for role in caller.global_roles or []
    )
