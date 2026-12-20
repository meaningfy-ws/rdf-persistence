"""What the role definitions permit, and where a Prohibition bites (PD-9, PD-10, D-9).

``RolePermissions`` holds the two role tables, built from the role definitions, and reads them:
the roles that count for a caller, the actions a grant gives, the targets a Prohibition covers. The
decisions that combine these reads (``require``, ``may``) are ``AccessRules``'.
"""

import copy
from collections.abc import Iterable

from rdflib import URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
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
from rdf_persistence.core.domain.exceptions import InvalidGrant, NotFound, SparqlError
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris

# Every action other than read implies read at the same scope (PD-9).
_IMPLY_READ = frozenset(Action) - {Action.READ}


class RolePermissions:
    """The permits of the role definitions, per level, under one IRI policy."""

    def __init__(self, definitions: Iterable[RoleDefinition], iris: Iris) -> None:
        """``iris`` is the IRI policy that says what an aggregate and its graph are."""
        self._iris = iris
        self._permits: dict[tuple[RoleLevel, str], set[Action]] = {}
        # Roles that hold only for the aggregate's assignees (D-9); never part of a read decision.
        self._relation_permits: dict[tuple[RoleLevel, str], set[Action]] = {}
        for definition in definitions:
            key = (RoleLevel(definition.level), definition.role)
            table = self._relation_permits if definition.relation else self._permits
            table.setdefault(key, set()).update(definition.actions)

    def with_iris(self, iris: Iris) -> "RolePermissions":
        """The same permits under the IRI policy ``iris``; the tables are shared, this object is unchanged."""
        rebound = copy.copy(self)
        rebound._iris = iris
        return rebound

    @staticmethod
    def level(target: str, tenant: str) -> RoleLevel:
        """The level a grant on ``target`` applies at: the tenant's, or one aggregate's."""
        return RoleLevel.TENANT if target == tenant else RoleLevel.AGGREGATE

    def has(self, level: RoleLevel, role: str) -> bool:
        """True when a role of this name is defined at ``level``, as a plain role or one that needs a relation."""
        return (level, role) in self._permits or (level, role) in self._relation_permits

    def has_system_role(self, role: str) -> bool:
        """True when ``role`` is defined at system level as a plain role: a role that needs a relation never is (D-9)."""
        return (RoleLevel.SYSTEM, role) in self._permits

    def defines(self, role: str) -> bool:
        """True when a role of this name is defined at any level."""
        return any(name == role for _, name in (*self._permits, *self._relation_permits))

    def grantable(self, role: str) -> bool:
        """True when a tenant can grant a role of this name: it is defined at tenant or aggregate level."""
        return any(
            name == role and level is not RoleLevel.SYSTEM
            for level, name in (*self._permits, *self._relation_permits)
        )

    def roles_at(self, levels: Iterable[RoleLevel]) -> list[str]:
        """The sorted names of the roles defined at any of ``levels``, plain or needing a relation."""
        wanted = set(levels)
        return sorted(
            {name for level, name in (*self._permits, *self._relation_permits) if level in wanted}
        )

    def validate_ends(self, rule: Grant | Prohibition, tenant: str) -> None:
        """Raise ``InvalidGrant`` unless the target of ``rule`` is of ``tenant`` and its assignee an IRI."""
        own = (
            tenant,
            str(graph_iri(self._iris.access(tenant))),
        )  # the access record's graph is grantable
        if rule.target not in own and not self._iris.is_aggregate_graph(tenant, rule.target):
            raise InvalidGrant(
                f"{rule.target} is neither the tenant, its access record nor an aggregate graph of it"
            )
        try:
            term(URIRef(rule.assignee))
        except SparqlError as error:
            raise InvalidGrant(f"assignee {rule.assignee!r} is not an IRI: {error}") from error

    def scope(self, tenant: str, target_iri: str) -> set[str]:
        """The targets whose rules apply to ``target_iri``: the tenant, and the aggregate's graph."""
        if target_iri == tenant:
            return {tenant}
        if not self._iris.is_aggregate(tenant, target_iri):
            raise NotFound(f"{target_iri} is not in tenant {tenant}")
        return {tenant, str(graph_iri(target_iri))}

    def permitted_actions(
        self, caller: VerifiedCaller, access: CallerAccess, scope: set[str]
    ) -> set[Action]:
        """What the caller's grants in ``scope`` and global roles permit, before any implication."""
        grants = (
            self.granted(g, access.tenant)
            for g in access.grants or []
            if g.assignee == caller.principal and g.target in scope
        )
        return set().union(*grants, self.system_actions(caller))

    def counts(self, role: str, level: RoleLevel, relations: frozenset[RelationCondition]) -> bool:
        """True when ``role`` counts: it requires no relation, or ``relations`` holds the assignee."""
        return (
            RelationCondition.ASSIGNEE in relations or (level, role) not in self._relation_permits
        )

    def relation_actions(
        self, caller: VerifiedCaller, access: CallerAccess, scope: set[str]
    ) -> set[Action]:
        """What the caller's grants of roles that require a relation in ``scope`` permit."""
        return set().union(
            *(
                self._relation_permits.get(
                    (self.level(g.target, access.tenant), g.role or ""), set()
                )
                for g in access.grants or []
                if g.assignee == caller.principal and g.target in scope
            )
        )

    def system_actions(self, caller: VerifiedCaller) -> set[Action]:
        """What the roles defined at level ``system`` that the caller's token carries permit."""
        return set().union(
            *(
                self._permits.get((RoleLevel.SYSTEM, role), set())
                for role in caller.global_roles or []
            )
        )

    @staticmethod
    def allows(permitted: set[Action], action: Action) -> bool:
        """True when ``action`` is permitted, or is ``read`` and another permitted action implies it."""
        return action in permitted or (action == Action.READ and bool(permitted & _IMPLY_READ))

    @staticmethod
    def prohibited(
        caller: VerifiedCaller, access: CallerAccess, scope: set[str], action: Action
    ) -> bool:
        """A Prohibition of ``read`` forbids every action that implies it, as well as ``read``."""
        return bool(
            RolePermissions.prohibited_targets(caller, access, action, implied=True) & scope
        )

    @staticmethod
    def prohibited_targets(
        caller: VerifiedCaller, access: CallerAccess, action: Action, *, implied: bool
    ) -> set[str]:
        """The targets of the caller's Prohibitions that forbid ``action``; the one place that rule lives.

        With ``implied``, a ban of ``read`` forbids every action that implies it, as well as ``read``.
        Without it only a ban of ``action`` itself counts (a listing, and a cascaded delete, DD-31).
        """
        return {
            p.target
            for p in access.prohibitions or []
            if p.assignee == caller.principal
            and (
                p.action == action
                or (implied and p.action == Action.READ and action in _IMPLY_READ)
            )
        }

    @staticmethod
    def hidden(caller: VerifiedCaller, access: CallerAccess) -> list[str]:
        """The graphs of the aggregates a Prohibition of ``read`` keeps from the caller, sorted."""
        return sorted(
            RolePermissions.prohibited_targets(caller, access, Action.READ, implied=False)
        )

    def granted(self, grant: Grant, tenant: str) -> set[Action]:
        """What one grant permits: its action, or its role's actions at the target's level."""
        if grant.action is not None:
            return {grant.action}
        return self._permits.get((self.level(grant.target, tenant), grant.role or ""), set())
