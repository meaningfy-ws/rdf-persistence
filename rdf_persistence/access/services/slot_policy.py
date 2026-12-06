"""What the policy file's slot rules say about one caller (fine-grained-access D-1, D-18).

``AccessPolicy`` owns one ``SlotPolicy`` and hands it the two things it cannot answer alone: the roles a
caller holds on a target, and whether an agent's ceiling allows an action.
"""

from collections.abc import Callable, Sequence

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition, SlotRule
from rdf_persistence.access.services.slot_rules import (
    SlotRules,
    modifiable_by,
    readable_by,
)
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition

type RolesOf = Callable[..., set[str]]  # ``AccessPolicy.roles``
type CeilingAllows = Callable[[VerifiedCaller, Action], bool]  # ``AccessPolicy``'s agent ceiling


class SlotPolicy:
    """The declared and resolved slot rules of a policy, and the questions about them."""

    def __init__(
        self,
        declared: Sequence[SlotRule],
        resolved: SlotRules | None,
        roles: RolesOf,
        ceiling_allows: CeilingAllows,
    ) -> None:
        self._declared = tuple(declared)
        self._resolved = resolved
        self._roles = roles
        self._ceiling_allows = ceiling_allows

    @property
    def rules(self) -> SlotRules:
        """The resolved slot rules; none declared: none protect.

        Raises:
            InvalidRoleDefinition: Slots are declared but ``with_slot_rules(view)`` was never called.
        """
        if self._resolved is not None:
            return self._resolved
        if self._declared:
            raise InvalidRoleDefinition(
                "the policy declares slot rules that are not resolved: call "
                "policy.with_slot_rules(view) with the schema view before the policy guards a read"
            )
        return SlotRules()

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
        return self._refused(
            caller, access, class_iri, (target_iri, relations), (Action.READ, readable_by)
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
        return self._refused(
            caller, access, class_iri, (target_iri, relations), (Action.MODIFY, modifiable_by)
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
        rules = self.rules
        if not rules.any:
            return None
        hidden = self.hidden_predicates(
            caller, access, rules.class_iri(cls.name), target_iri=target_iri
        )
        if not hidden:
            return None
        return frozenset(
            name for predicate, name in rules.json_names(cls.name) if predicate not in hidden
        )

    def _refused(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        class_iri: str,
        where: tuple[str | None, frozenset[RelationCondition]],
        need: tuple[Action, Callable[[SlotRule], frozenset[str]]],
    ) -> frozenset[str]:
        """The protected predicates of ``class_iri`` the caller holds no role for, roles counted ``where``
        (target and relations), for the ``need`` (the action and the roles of a rule that allow it)."""
        (target_iri, relations), (action, allowed_to) = where, need
        protected = self.rules.protected(class_iri)
        if not protected:
            return frozenset()
        if not self._ceiling_allows(caller, action):
            return frozenset(protected)
        held = self._roles(caller, access, target_iri or access.tenant, relations=relations)
        return frozenset(
            predicate for predicate, slot in protected.items() if not held & allowed_to(slot)
        )
