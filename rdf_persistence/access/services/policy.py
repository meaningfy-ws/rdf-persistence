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
from rdf_persistence.access.services.slot_rules import SlotRules
from rdf_persistence.core.domain.exceptions import Forbidden, InvalidRoleDefinition, NotFound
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

    @property
    def _slot_rules(self) -> SlotRules:
        """The resolved slot rules; none declared: none protect.

        Raises:
            InvalidRoleDefinition: Slots are declared but ``with_slot_rules(view)`` was never called.
        """
        if self._resolved_slots is not None:
            return self._resolved_slots
        if self._declared_slots:
            raise InvalidRoleDefinition(
                "the policy declares slot rules that are not resolved: call "
                "policy.with_slot_rules(view) with the schema view before the policy guards a read"
            )
        return SlotRules()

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
        """The role table this policy decides with."""
        return self._rules

    def with_rules(self, rules: AccessRules) -> "AccessPolicy":
        """The same agent ceilings and slot rules over another role table; this object is unchanged."""
        return AccessPolicy(
            rules,
            self._ceilings,
            declared_slots=self._declared_slots,
            slot_rules=self._resolved_slots,
        )

    def with_iris(self, iris: Iris) -> "AccessPolicy":
        """The same roles, ceilings and slot rules under the IRI policy ``iris``; this object is unchanged."""
        return self.with_rules(self._rules.with_iris(iris))

    def with_slot_rules(self, view: SchemaView) -> "AccessPolicy":
        """The same policy with its declared slot rules resolved against ``view``; this object is unchanged.

        Raises:
            InvalidRoleDefinition: As ``SlotRules.of``.
        """
        return AccessPolicy(
            self._rules,
            self._ceilings,
            declared_slots=self._declared_slots,
            slot_rules=SlotRules.of(self._declared_slots, view),
        )

    @property
    def has_slot_rules(self) -> bool:
        """False when no slot is protected, so a read can return at once.

        Raises:
            InvalidRoleDefinition: Slots are declared and not resolved (``with_slot_rules``)."""
        return self._slot_rules.any

    def protected_predicates(self, class_iri: str) -> frozenset[str]:
        """Every predicate of ``class_iri``'s protected slots, whoever asks (an application has no roles)."""
        return frozenset(self._slot_rules.protected(class_iri))

    @property
    def classes_with_rules(self) -> frozenset[str]:
        """The IRIs of the classes that have a protected slot, descendants of a rule's class included."""
        return self._slot_rules.class_iris

    def protects(self, predicate: str) -> bool:
        """Whether ``predicate`` is a protected slot in any class, whoever asks."""
        return any(predicate in self.protected_predicates(c) for c in self.classes_with_rules)

    def slot_name(self, class_iri: str, predicate: str) -> str | None:
        """The name of the protected slot ``predicate`` in ``class_iri``, as its rule gave it; none if not protected."""
        return self._slot_rules.slot_name(class_iri, predicate)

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
            if self._ceiling_allows(caller, action)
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
        """The predicates of ``class_iri``'s protected slots the caller may not read.

        The roles counted are those on ``target_iri``, or on the tenant without it (a listing). An
        agent whose ceiling has no action that implies ``read``, or that the policy does not name,
        reads no protected slot. A grant naming an action and no role counts as no role.

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        protected = self._slot_rules.protected(class_iri)
        if not protected:
            return frozenset()
        if not self._ceiling_allows(caller, Action.READ):
            return frozenset(protected)
        held = self.roles(caller, access, target_iri or access.tenant, relations=relations)
        return frozenset(
            predicate for predicate, slot in protected.items() if not held & slot.readable_by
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
        """The predicates of ``class_iri``'s protected slots the caller may not modify.

        As ``hidden_predicates``, with ``modifier_roles`` and an agent ceiling that lacks ``modify``.

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        protected = self._slot_rules.protected(class_iri)
        if not protected:
            return frozenset()
        if not self._ceiling_allows(caller, Action.MODIFY):
            return frozenset(protected)
        held = self.roles(caller, access, target_iri or access.tenant, relations=relations)
        return frozenset(
            predicate for predicate, slot in protected.items() if not held & slot.modifiers
        )

    def readable_slots(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        cls: ClassDefinition,
        *,
        target_iri: str | None = None,
    ) -> frozenset[str] | None:
        """The slots of ``cls`` the caller may read, or ``None`` when no slot is hidden (D-18).

        The one place every new read takes its slot set from, once per request: the JSON names of
        the induced slots of ``cls`` whose predicate is not hidden (``hidden_predicates``).
        """
        if not self._slot_rules.any:
            return None
        hidden = self.hidden_predicates(
            caller, access, self._slot_rules.class_iri(cls.name), target_iri=target_iri
        )
        if not hidden:
            return None
        return frozenset(
            name
            for predicate, name in self._slot_rules.json_names(cls.name)
            if predicate not in hidden
        )

    def within_ceiling(self, caller: VerifiedCaller, action: Action) -> None:
        """Raise unless the agent acting for ``caller``, if any, may take ``action`` (DD-18).

        For a verb that decides with the user's roles and not through ``decide``: a workflow move,
        taking or dropping work. A caller without an agent passes.

        Raises:
            Forbidden: The agent is not named in the policy, or its ceiling lacks ``action``
                (``read`` is allowed by any action of the ceiling).
        """
        if caller.agent is None:
            return
        if caller.agent not in self._ceilings:
            raise Forbidden("the agent may not act for users")
        if not self._ceiling_allows(caller, action):
            raise Forbidden(f"{action.value} is beyond the agent's ceiling")

    def _ceiling_allows(self, caller: VerifiedCaller, action: Action) -> bool:
        """True without an agent; else when the agent is named and its ceiling allows ``action``."""
        if caller.agent is None:
            return True
        ceiling = self._ceilings.get(caller.agent)
        return ceiling is not None and (
            action in ceiling or (action == Action.READ and bool(ceiling))
        )
