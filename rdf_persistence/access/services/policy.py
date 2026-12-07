"""The access policy (D-1): the user's decision first, then the ceiling of the agent acting for the user.

``AccessPolicy`` composes one ``AccessRules`` (the role table) with the agent ceilings of the policy
file. The user's step runs first, so a target the user cannot see stays ``NotFound`` whatever the
agent may do; an agent never widens what its user may do.
"""

from collections.abc import Mapping, Sequence

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
    Visibility,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    PolicyDocument,
    RelationCondition,
    SlotRule,
)
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.agent_ceilings import AgentCeilings
from rdf_persistence.access.services.slot_policy import SlotPolicy
from rdf_persistence.access.services.slot_rules import SlotRules
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris


class AccessPolicy:
    """Decides what a caller, and the agent acting for it, may do on the tenant, an aggregate or the application."""

    def __init__(
        self,
        rules: AccessRules,
        ceilings: Mapping[str, set[Action]] | None = None,
        *,
        declared_slots: Sequence[SlotRule] = (),
        slot_rules: SlotRules | None = None,
    ) -> None:
        """``ceilings`` maps each agent the policy names to its actions; none means no agent is named.

        ``declared_slots`` are the policy file's slot rules, not yet resolved; ``slot_rules`` are the
        resolved ones (``with_slot_rules``). A policy that declares slots and is not given resolved ones
        refuses its first slot question (fail closed), rather than hiding nothing.
        """
        self._rules = rules
        self._ceilings: dict[str, set[Action]] = dict(ceilings or {})
        self._declared_slots = tuple(declared_slots)
        self._resolved_slots = slot_rules
        self._agents = AgentCeilings(self._ceilings)
        self._slots = SlotPolicy(self._declared_slots, slot_rules, self.roles, self._agents.allows)

    @classmethod
    def from_document(cls, document: PolicyDocument, iris: Iris = DEFAULT_IRIS) -> "AccessPolicy":
        """The policy of ``document``; ``iris`` says what an aggregate and its graph are (default: the default policy).

        Its slot rules are kept as declared; ``with_slot_rules`` resolves them against the schema.
        """
        return cls(
            AccessRules(document.roles or [], iris),
            {ceiling.agent: set(ceiling.actions) for ceiling in document.agents or []},
            declared_slots=document.slots or [],
        )

    @classmethod
    def from_rules(cls, rules: AccessRules) -> "AccessPolicy":
        """A policy over ``rules`` and no agent: any token that names an agent is refused."""
        return cls(rules)

    @property
    def rules(self) -> AccessRules:
        """The role table, for wiring (the tenancy's grant checks, workflow loading).

        It decides without the agent's ceiling, so a decision goes through the policy:
        ``decide``, ``may``, ``allowed_actions`` or ``decide_verb``.
        """
        return self._rules

    def defines(self, role: str) -> bool:
        """True when the role table defines a role of this name, at any level."""
        return self._rules.defines(role)

    def with_rules(self, rules: AccessRules) -> "AccessPolicy":
        """The same agent ceilings and slot rules over another role table; this object is unchanged."""
        return self._with(rules, self._resolved_slots)

    def _with(self, rules: AccessRules, slot_rules: SlotRules | None) -> "AccessPolicy":
        return AccessPolicy(
            rules, self._ceilings, declared_slots=self._declared_slots, slot_rules=slot_rules
        )

    def with_iris(self, iris: Iris) -> "AccessPolicy":
        """The same roles, ceilings and slot rules under the IRI policy ``iris``; this object is unchanged."""
        return self.with_rules(self._rules.with_iris(iris))

    def with_slot_rules(self, view: SchemaView) -> "AccessPolicy":
        """The same policy with its declared slot rules resolved against ``view``; this object is unchanged.

        Raises:
            InvalidRoleDefinition: As ``SlotRules.of``.
        """
        return self._with(self._rules, SlotRules.of(self._declared_slots, view))

    @property
    def has_slot_rules(self) -> bool:
        """False when no slot is protected, so a read can return at once; declared and unresolved raises ``InvalidRoleDefinition``."""
        return self._slots.rules.any

    def protected_predicates(self, class_iri: str) -> frozenset[str]:
        """Every predicate of ``class_iri``'s protected slots, whoever asks (an application has no roles)."""
        return frozenset(self._slots.rules.protected(class_iri))

    @property
    def classes_with_rules(self) -> frozenset[str]:
        """The IRIs of the classes that have a protected slot, descendants of a rule's class included."""
        return self._slots.rules.class_iris

    def protects(self, predicate: str) -> bool:
        """Whether ``predicate`` is a protected slot in any class, whoever asks."""
        return any(predicate in self.protected_predicates(c) for c in self.classes_with_rules)

    def slot_name(self, class_iri: str, predicate: str) -> str | None:
        """The name of the protected slot ``predicate`` in ``class_iri``, as its rule gave it; none if not protected."""
        return self._slots.rules.slot_name(class_iri, predicate)

    def decide(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        action: Action,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> None:
        """Raise unless ``caller`` may take ``action`` on ``target_iri``, and so may its agent, if any.

        Step one is ``AccessRules.require`` (with ``relations``); step two applies only when
        ``caller.agent`` is set.

        Raises:
            NotFound: As ``AccessRules.require``: the user can see nothing of the target.
            Forbidden: As ``AccessRules.require``; or the agent is not named in the policy, or its
                ceiling lacks ``action`` (``read`` is allowed by any action of the ceiling).
        """
        self._rules.require(caller, access, target_iri, action, relations=relations)
        self.within_ceiling(caller, action)

    def decide_verb(
        self, caller: VerifiedCaller, access: CallerAccess, iri: str, action: Action
    ) -> None:
        """Raise unless ``caller`` may do a verb of ``action`` on ``iri``, whose right is its own role table's.

        For a verb whose right comes from its own roles (a workflow move, taking or dropping
        work), not from a grant of ``action``. The user's step and the ceiling run together:
        the caller may read ``iri``, the agent's ceiling allows ``action`` and no Prohibition
        forbids ``action`` on ``iri``.

        Raises:
            NotFound: The caller can see nothing of ``iri``.
            Forbidden: The caller may see ``iri`` but not read it; the agent is not named in the
                policy or its ceiling lacks ``action``; or a Prohibition forbids ``action``.
        """
        self.decide(caller, access, iri, Action.READ)
        self.within_ceiling(caller, action)
        if self.prohibits(caller, access, iri, action):
            raise Forbidden(f"{action.value} is prohibited")

    def decide_application(self, caller: VerifiedCaller, action: Action) -> None:
        """Raise unless ``caller`` may take ``action`` on the application's data, and so may its agent.

        Raises:
            Forbidden: As ``AccessRules.require_application``, or the agent's ceiling forbids it.
        """
        self._rules.require_application(caller, action)
        self.within_ceiling(caller, action)

    def decide_tenant_creation(self, caller: VerifiedCaller, creator_roles: Sequence[str]) -> None:
        """Raise unless ``caller`` may create a tenant, and so may its agent: ``modify`` in its ceiling.

        Raises:
            Forbidden: As ``AccessRules.require_tenant_creation``, or the agent's ceiling forbids it.
        """
        self._rules.require_tenant_creation(caller, creator_roles)
        self.within_ceiling(caller, Action.MODIFY)

    def may(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        action: Action,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> bool:
        """True when ``decide`` would let ``caller`` take ``action`` on ``target_iri``."""
        try:
            self.decide(caller, access, target_iri, action, relations=relations)
        except (NotFound, Forbidden):
            return False
        return True

    def allowed_actions(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> list[Action]:
        """``AccessRules.allowed_actions`` less the actions the agent's ceiling forbids.

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        return [
            action
            for action in self._rules.allowed_actions(
                caller, access, target_iri, relations=relations
            )
            if self._agents.allows(caller, action)
        ]

    def roles(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> set[str]:
        """The roles ``caller`` holds on ``target_iri`` (``AccessRules.roles``); an agent's ceiling removes none.

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        return self._rules.roles(caller, access, target_iri, relations=relations)

    def prohibits(
        self, caller: VerifiedCaller, access: CallerAccess, target_iri: str, action: Action
    ) -> bool:
        """``AccessRules.prohibits``: a Prohibition is the user's, so an agent's ceiling changes nothing.

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        return self._rules.prohibits(caller, access, target_iri, action)

    def visible_graphs(self, caller: VerifiedCaller, access: CallerAccess) -> Visibility:
        """Whether the tenant is readable by ``caller`` and which aggregate graphs a Prohibition hides.

        ``hidden`` is sorted. A relation role takes no part: only plain grants decide a read (DD-6).
        """
        return Visibility(
            tenant_readable=self.may(caller, access, access.tenant, Action.READ),
            hidden=AccessRules.hidden_graphs(caller, access),
        )

    def holds_relation_role(
        self, caller: VerifiedCaller, access: CallerAccess, target_iri: str
    ) -> bool:
        """True when a grant of ``caller`` in scope of ``target_iri`` names a role that requires a relation.

        The guard reads the root's assignees only then (D-9).

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        with_relation = self._rules.roles(
            caller, access, target_iri, relations=frozenset({RelationCondition.ASSIGNEE})
        )
        return bool(with_relation - self._rules.roles(caller, access, target_iri))

    def hidden_predicates(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        class_iri: str,
        *,
        target_iri: str | None = None,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> frozenset[str]:
        """The predicates of ``class_iri``'s protected slots the caller may not read (``SlotPolicy``; ``NotFound`` as ``roles``)."""
        return self._slots.hidden_predicates(
            caller, access, class_iri, target_iri=target_iri, relations=relations
        )

    def frozen_predicates(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        class_iri: str,
        *,
        target_iri: str | None = None,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> frozenset[str]:
        """The predicates of ``class_iri``'s protected slots the caller may not modify (``SlotPolicy``; ``NotFound`` as ``roles``)."""
        return self._slots.frozen_predicates(
            caller, access, class_iri, target_iri=target_iri, relations=relations
        )

    def readable_slots(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        cls: ClassDefinition,
        *,
        target_iri: str | None = None,
    ) -> frozenset[str] | None:
        """The slots of ``cls`` the caller may read, or ``None`` when no slot is hidden (``SlotPolicy``, D-18)."""
        return self._slots.readable_slots(caller, access, cls, target_iri=target_iri)

    def within_ceiling(self, caller: VerifiedCaller, action: Action) -> None:
        """Raise unless the agent acting for ``caller``, if any, may take ``action`` (DD-18).

        For a verb that decides with the user's roles and not through ``decide``: a workflow move,
        taking or dropping work. A caller without an agent passes.

        Raises:
            Forbidden: The agent is not named in the policy, or its ceiling lacks ``action``
                (``read`` is allowed by any action of the ceiling).
        """
        self._agents.require(caller, action)
