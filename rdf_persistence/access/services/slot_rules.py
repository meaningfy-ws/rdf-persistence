"""The policy file's slot rules resolved against the served schema (fine-grained-access D-2).

A rule names a class and a slot; it is resolved once, when the kit installs, into entries by the
IRI of the class and of each of its descendants, keyed by the slot's predicate. A rule that cannot
hold is refused there, naming the class and the slot.
"""

from collections.abc import Iterable, Mapping

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.domain.generated.rp_access import SlotRule
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition
from rdf_persistence.schema.services.schema_annotations import json_name


def modifiable_by(rule: SlotRule) -> frozenset[str]:
    """The roles that may modify the slot the rule protects."""
    return frozenset(rule.modifier_roles or [])


def readable_by(rule: SlotRule) -> frozenset[str]:
    """The roles that may read the slot the rule protects: its readers and its modifiers."""
    return frozenset(rule.reader_roles or []) | modifiable_by(rule)


class SlotRules:
    """The protected slots of a schema, by class IRI and predicate IRI."""

    def __init__(
        self,
        entries: Mapping[str, Mapping[str, SlotRule]] | None = None,
        view: SchemaView | None = None,
    ) -> None:
        self._entries: dict[str, dict[str, SlotRule]] = {
            iri: dict(slots) for iri, slots in (entries or {}).items()
        }
        self._view = view

    @classmethod
    def of(cls, rules: Iterable[SlotRule], view: SchemaView) -> "SlotRules":
        """The rules resolved against ``view``.

        Raises:
            InvalidRoleDefinition: A rule names an unknown class, a slot the class does not have, its
                identifier, a slot of a unique key or one with an ``ifabsent`` default; or two rules
                resolve to one predicate of one class with different roles. The message names the
                class and the slot.
        """
        entries: dict[str, dict[str, SlotRule]] = {}
        for rule in rules:
            label = f"{rule.class_name}.{rule.slot_name}"
            if view.get_class(rule.class_name) is None:
                raise InvalidRoleDefinition(f"slot rule {label}: {rule.class_name} is not a class")
            if rule.slot_name not in {s.name for s in view.class_induced_slots(rule.class_name)}:
                raise InvalidRoleDefinition(f"slot rule {label}: not a slot of {rule.class_name}")
            for member in view.class_descendants(rule.class_name):
                slot = view.induced_slot(rule.slot_name, member)
                _refuse_unprotectable(view, member, slot, label)
                predicate = str(view.get_uri(slot, expand=True))
                class_iri = str(view.get_uri(view.get_class(member), expand=True))
                known = entries.setdefault(class_iri, {}).setdefault(predicate, rule)
                same_roles = readable_by(known) == readable_by(rule) and modifiable_by(
                    known
                ) == modifiable_by(rule)
                if not same_roles:
                    raise InvalidRoleDefinition(
                        f"slot rule {label}: another rule gives {member}.{rule.slot_name} other roles"
                    )
        return cls(entries, view)

    @property
    def any(self) -> bool:
        """False when the file names no slot, so every check can return at once."""
        return bool(self._entries)

    def protected(self, class_iri: str) -> Mapping[str, SlotRule]:
        """The protected slots of the class ``class_iri``, by predicate IRI; empty when no rule names it."""
        return self._entries.get(class_iri, {})

    @property
    def class_iris(self) -> frozenset[str]:
        """The IRIs of every class that has a protected slot, each descendant of a rule's class included."""
        return frozenset(self._entries)

    def slot_name(self, class_iri: str, predicate: str) -> str | None:
        """The name the rule gave the protected slot of ``predicate`` in ``class_iri``; none if it is not protected."""
        rule = self._entries.get(class_iri, {}).get(predicate)
        return None if rule is None else rule.slot_name

    def class_iri(self, class_name: str) -> str:
        """The IRI of the class ``class_name`` of the schema these rules were resolved against."""
        view = self._resolved()
        return str(view.get_uri(view.get_class(class_name), expand=True))

    def json_names(self, class_name: str) -> tuple[tuple[str, str], ...]:
        """The ``(predicate IRI, JSON name)`` of every induced slot of the class ``class_name``."""
        view = self._resolved()
        return tuple(
            (str(view.get_uri(slot, expand=True)), json_name(slot))
            for slot in view.class_induced_slots(class_name)
        )

    def _resolved(self) -> SchemaView:
        if self._view is None:
            raise ValueError("these slot rules were not resolved against a schema")
        return self._view


def _refuse_unprotectable(view: SchemaView, member: str, slot: SlotDefinition, label: str) -> None:
    """Raise unless ``slot`` of the class ``member`` may be protected: not its identifier, a key or a defaulted slot."""
    if slot.identifier:
        raise InvalidRoleDefinition(
            f"slot rule {label}: the identifier of {member} cannot be protected"
        )
    in_key = any(
        slot.name in (key.unique_key_slots or [])
        for ancestor in view.class_ancestors(member)
        for key in (view.get_class(ancestor).unique_keys or {}).values()
    )
    if in_key:
        raise InvalidRoleDefinition(
            f"slot rule {label}: a slot of a unique key of {member} cannot be protected"
        )
    if slot.ifabsent:
        raise InvalidRoleDefinition(
            f"slot rule {label}: {member} gives the slot a default (ifabsent), so it cannot be protected"
        )
