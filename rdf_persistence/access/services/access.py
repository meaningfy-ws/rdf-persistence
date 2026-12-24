"""Access control (PD-9, PD-10): role definitions, grant sets, one caller's access, and the check.

The check answers in the order of the design's worked example: a tenant that is not active is 404; a
matching Prohibition is 403; a caller who can see nothing of the tenant or the aggregate is 404; a
tenant role, a direct permission or a global role that permits the action allows it; anything else
is 403.

A Prohibition of ``read`` forbids every action, since each of them implies ``read``; a Prohibition
of any other action forbids that action only.
"""

import copy
from collections.abc import Iterable, Sequence

from icontract import ensure

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    Prohibition,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.access.services.role_permissions import RolePermissions
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound, UnknownRole
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris

# In ``tenant_creator_roles``, the entry that lets any verified caller create a tenant.
CREATOR_ANY = "*"
ACTIONS = tuple(Action)  # the schema's order, which is the order a read lists them in


def _gate(action: Action, is_tenant: bool) -> Action:
    """The action a route needs to do ``action`` to the tenant (``administer`` for delete) or to an aggregate."""
    return Action.ADMINISTER if is_tenant and action == Action.DELETE else action


def _scope_of(access: CallerAccess, target_iri: str) -> set[str]:
    """The targets whose rules apply, for a contract: the tenant, and the aggregate's graph."""
    if target_iri == access.tenant:
        return {access.tenant}
    return {access.tenant, str(graph_iri(target_iri))}


class AccessRules:
    """Decides whether a caller may take an action on the tenant or on one of its aggregates."""

    def __init__(
        self, role_definitions: Iterable[RoleDefinition], iris: Iris = DEFAULT_IRIS
    ) -> None:
        """``iris`` is the IRI policy that says what an aggregate and its graph are (default: the default policy)."""
        self._permissions = RolePermissions(role_definitions, iris)

    def with_iris(self, iris: Iris) -> "AccessRules":
        """The same role permits under the IRI policy ``iris``; this object is unchanged."""
        rebound = copy.copy(self)
        rebound._permissions = self._permissions.with_iris(iris)
        return rebound

    def validate_grants(self, grants: GrantSet, tenant: str) -> None:
        """Check that ``check`` could honour every grant and prohibition of ``grants`` in ``tenant``.

        A target is the tenant IRI or the graph IRI of one of its aggregates; an assignee is an IRI.
        A role grant names a role defined at the target's level (a tenant role on the tenant, an
        aggregate role on an aggregate graph); a role defined only at system level comes from the
        token and cannot be granted. Duplicate keys are refused when the ``GrantSet`` is built.

        Raises:
            InvalidGrant: A target is foreign to the tenant, or an assignee is not an IRI.
            UnknownRole: A grant names a role not defined at its target's level.
        """
        rules: list[Grant | Prohibition] = [*(grants.grants or []), *(grants.prohibitions or [])]
        for rule in rules:
            self._permissions.validate_ends(rule, tenant)
        undefined = self.undefined_roles(grants.grants or [], tenant)
        if undefined:
            level, role = undefined[0]
            raise UnknownRole(f"no {level.value}-level role {role!r} to grant")

    def undefined_roles(self, grants: Iterable[Grant], tenant: str) -> list[tuple[RoleLevel, str]]:
        """The ``(level, role)`` pairs of ``grants`` that no role definition covers, in the grants' order.

        The level of a grant is the tenant's when it targets ``tenant``, else an aggregate's. Each
        pair is listed once, at its first occurrence.
        """
        pairs = ((RolePermissions.level(grant.target, tenant), grant.role) for grant in grants)
        return list(
            dict.fromkeys(
                (level, role)
                for level, role in pairs
                if role is not None and not self._permissions.has(level, role)
            )
        )

    def administered(self, grants: Iterable[Grant], tenant: str) -> bool:
        """True when a grant of ``grants`` gives ``administer`` on ``tenant``, by role or directly."""
        return any(
            grant.target == tenant and Action.ADMINISTER in self._permissions.granted(grant, tenant)
            for grant in grants
        )

    def _no_prohibition_applies(
        self, caller: VerifiedCaller, access: CallerAccess, target_iri: str, action: Action
    ) -> bool:
        """No Prohibition of the caller on the tenant or the target's graph names ``action`` or ``read``."""
        scope = _scope_of(access, target_iri)
        return not any(
            p.assignee == caller.principal
            and p.target in scope
            and p.action in (action, Action.READ)  # every action implies read
            for p in access.prohibitions or []
        )

    def _a_grant_or_role_permits(
        self,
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

    @ensure(_no_prohibition_applies, "INV-2: denial wins", enabled=True)
    @ensure(_a_grant_or_role_permits, "INV-2: what is not permitted is denied", enabled=True)
    def require(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        action: Action,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> None:
        """Raise unless ``caller`` may take ``action`` on ``target_iri``.

        ``target_iri`` is the tenant IRI for a tenant-scope action (listing, creating, administering,
        deleting the tenant), or an aggregate's root IRI (the tenant's access record included).
        ``relations`` names the relations the caller has to the target (``assignee``): the roles that
        require one count then, for an action other than ``read``. A relation role never makes
        anything visible nor implies ``read`` (D-9).

        Raises:
            NotFound: The target is not the tenant or one of its aggregates, the tenant is not
                active, or the caller can see nothing of the tenant or of the aggregate.
            Forbidden: A Prohibition forbids the action, or the caller may see but not take it.
        """
        self._require(caller, access, target_iri, action, relations)

    def _require(  # ``require``'s body, undecorated so mutmut mutates it (DEC-15)
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        action: Action,
        relations: frozenset[RelationCondition],
    ) -> None:
        permissions = self._permissions
        scope = permissions.scope(access.tenant, target_iri)
        if access.state != TenantState.ACTIVE:
            raise NotFound(f"no tenant {access.tenant}")
        if permissions.prohibited(caller, access, scope, action):
            raise Forbidden(f"{action.value} is prohibited")
        permitted = permissions.permitted_actions(caller, access, scope)
        if not permitted:  # a grant that resolves to no action shows nothing
            raise NotFound(f"nothing of {target_iri} is visible to the caller")
        if permissions.allows(permitted, action):
            return
        if (
            action != Action.READ
            and RelationCondition.ASSIGNEE in relations
            and action in permissions.relation_actions(caller, access, scope)
        ):
            return
        raise Forbidden(f"{action.value} is not permitted")

    def _a_global_role_permits_on_application_data(
        self, caller: VerifiedCaller, action: Action
    ) -> bool:
        """A role the caller's token carries, defined at level ``system``, permits ``action``."""
        return self._permissions.allows(self._permissions.system_actions(caller), action)

    def _a_creator_role_is_held(self, caller: VerifiedCaller, creator_roles: Sequence[str]) -> bool:
        """``creator_roles`` lets any caller create, or names one of the caller's global roles."""
        return CREATOR_ANY in creator_roles or any(
            role in creator_roles for role in caller.global_roles or []
        )

    @ensure(
        _a_global_role_permits_on_application_data,
        "INV-2: what is not permitted is denied",
        enabled=True,
    )
    def require_application(self, caller: VerifiedCaller, action: Action) -> None:
        """Raise unless the caller's global roles permit ``action`` on the application's data (PD-9).

        The application is no tenant: it has no access record, so no grant and no prohibition is read.
        What the roles defined at level ``system`` permit is what the caller may do; any permitted
        action implies ``read``.

        Raises:
            Forbidden: The global roles permit no ``action`` here. Never ``NotFound``: that the
                application exists is no secret.
        """
        self._require_application(caller, action)

    def _require_application(self, caller: VerifiedCaller, action: Action) -> None:
        if not RolePermissions.allows(self._permissions.system_actions(caller), action):
            raise Forbidden(f"{action.value} is not permitted on application data")

    @ensure(_a_creator_role_is_held, "INV-2: what is not permitted is denied", enabled=True)
    def require_tenant_creation(self, caller: VerifiedCaller, creator_roles: Sequence[str]) -> None:
        """Raise unless the caller may create a tenant, by its global roles and ``creator_roles`` alone.

        ``*`` in ``creator_roles`` lets any verified caller create; otherwise one of the caller's global
        roles must equal a listed role exactly, with no trimming or case folding. No grant, Prohibition or
        role definition is read: there is no tenant yet.

        Raises:
            Forbidden: ``creator_roles`` is empty, or names none of the caller's global roles.
        """
        self._require_tenant_creation(caller, creator_roles)

    def _require_tenant_creation(
        self, caller: VerifiedCaller, creator_roles: Sequence[str]
    ) -> None:
        if CREATOR_ANY in creator_roles or set(caller.global_roles or []) & set(creator_roles):
            return
        raise Forbidden("creating a tenant is not permitted")

    def may(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        action: Action,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> bool:
        """True when ``require`` would let ``caller`` take ``action`` on ``target_iri``."""
        try:
            self.require(caller, access, target_iri, action, relations=relations)
        except (NotFound, Forbidden):
            return False
        return True

    def roles(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> set[str]:
        """The names of the roles ``caller`` holds on ``target_iri``: its role grants in scope and those of
        its token's roles that the roles file defines at system level (a token role of another name,
        which the identity provider's administrator chose, counts for nothing; PD-30).

        A role that requires a relation counts only when ``relations`` names it (D-9).

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        permissions = self._permissions
        scope = permissions.scope(access.tenant, target_iri)
        granted = {
            g.role
            for g in access.grants or []
            if g.role and g.assignee == caller.principal and g.target in scope
            if permissions.counts(g.role, RolePermissions.level(g.target, access.tenant), relations)
        }
        system = {role for role in caller.global_roles or [] if permissions.has_system_role(role)}
        return granted | system

    def defines(self, role: str) -> bool:
        """True when a role of this name is defined at any level."""
        return self._permissions.defines(role)

    def grantable(self, role: str) -> bool:
        """True when a tenant can grant a role of this name: it is defined at tenant or aggregate level."""
        return self._permissions.grantable(role)

    def roles_at(self, *levels: RoleLevel) -> list[str]:
        """The sorted names of the roles defined at any of ``levels``, each once; system roles only when asked."""
        return self._permissions.roles_at(levels)

    def prohibits(
        self, caller: VerifiedCaller, access: CallerAccess, target_iri: str, action: Action
    ) -> bool:
        """True when a Prohibition forbids ``caller`` ``action`` on ``target_iri`` (a ban of ``read`` forbids all).

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        scope = self._permissions.scope(access.tenant, target_iri)
        return self._permissions.prohibited(caller, access, scope, action)

    def allowed_actions(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> list[Action]:
        """The actions of ``ACTIONS``, in that order, that the routes on ``target_iri`` allow ``caller``.

        ``relations`` is as for ``require``.

        On the tenant, ``delete`` stands for deleting the tenant, which needs ``administer`` (PD-2);
        on an aggregate no route needs ``administer``, so it is not listed (PD-10).
        """
        is_tenant = target_iri == access.tenant
        return [
            action
            for action in ACTIONS
            if self.may(caller, access, target_iri, _gate(action, is_tenant), relations=relations)
            and (is_tenant or action != Action.ADMINISTER)
        ]

    @staticmethod
    def hidden_graphs(caller: VerifiedCaller, access: CallerAccess) -> list[str]:
        """The graphs of the aggregates a Prohibition of ``read`` keeps from the caller, sorted."""
        return RolePermissions.hidden(caller, access)

    @staticmethod
    def prohibited_targets(
        caller: VerifiedCaller, access: CallerAccess, action: Action, *, implied: bool
    ) -> set[str]:
        """The targets of the caller's Prohibitions that forbid ``action``; the one place that rule lives."""
        return RolePermissions.prohibited_targets(caller, access, action, implied=implied)
