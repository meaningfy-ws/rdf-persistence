"""The access policy (D-1): the user's decision first, then the ceiling of the agent acting for the user.

``AccessPolicy`` composes one ``AccessRules`` (the role table) with the agent ceilings of the policy
file. The user's step runs first, so a target the user cannot see stays ``NotFound`` whatever the
agent may do; an agent never widens what its user may do.
"""

from collections.abc import Mapping, Sequence

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
    Visibility,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    PolicyDocument,
    RelationCondition,
)
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris


class AccessPolicy:
    """Decides what a caller, and the agent acting for it, may do on the tenant, an aggregate or the application."""

    def __init__(
        self, rules: AccessRules, ceilings: Mapping[str, set[Action]] | None = None
    ) -> None:
        """``ceilings`` maps each agent the policy names to its actions; none means no agent is named."""
        self._rules = rules
        self._ceilings: dict[str, set[Action]] = dict(ceilings or {})

    @classmethod
    def from_document(cls, document: PolicyDocument, iris: Iris = DEFAULT_IRIS) -> "AccessPolicy":
        """The policy of ``document``; ``iris`` says what an aggregate and its graph are (default: the default policy)."""
        return cls(
            AccessRules(document.roles or [], iris),
            {ceiling.agent: set(ceiling.actions) for ceiling in document.agents or []},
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
        """The same agent ceilings over another role table; this object is unchanged."""
        return AccessPolicy(rules, self._ceilings)

    def with_iris(self, iris: Iris) -> "AccessPolicy":
        """The same roles and ceilings under the IRI policy ``iris``; this object is unchanged."""
        return self.with_rules(self._rules.with_iris(iris))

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

    def readable_slots(
        self, caller: VerifiedCaller, access: CallerAccess, cls: ClassDefinition
    ) -> frozenset[str] | None:
        """The slots of ``cls`` the caller may read, or ``None`` for every listable one (D-18).

        The one place every new read takes its slot set from, once per request. Nothing protects a
        property yet, so the answer is always ``None``; ``fine-grained-access`` fills this method
        (RISK-10).
        """
        return None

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
