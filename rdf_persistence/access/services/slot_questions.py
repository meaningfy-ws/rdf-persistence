"""The slot questions ``AccessPolicy`` answers by delegating to its ``SlotPolicy`` (fine-grained-access D-1, D-18).

A part of the policy's face with one reason to change, the slot rules: ``AccessPolicy`` inherits it and
sets ``_slots``; each method here is one line over ``SlotPolicy``.
"""

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import RelationCondition
from rdf_persistence.access.services.slot_policy import SlotPolicy


class SlotQuestions:
    """The questions about slot rules: which slots are protected, and which a caller may read or modify."""

    _slots: SlotPolicy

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
