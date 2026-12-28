"""The input types of a document, and the plain JSON body one says (graphql-read-write D-10).

A field's ``out_name`` is the slot's JSON name, so a coerced input is already keyed as REST's body;
only a ``@oneOf`` remains to be written out, by ``body_of``. Imports ``graphql``, so it is imported
only when GraphQL is on.
"""

from collections.abc import Iterator, Mapping
from typing import Any

from graphql import (
    GraphQLID,
    GraphQLInputField,
    GraphQLInputObjectType,
    GraphQLInputType,
    GraphQLList,
    GraphQLNonNull,
    GraphQLNullableInputType,
    GraphQLScalarType,
)
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.graphql_names import (
    TYPE_KEY,
    Names,
    owner_of,
    slot_fields,
    type_name,
)
from rdf_persistence.api.entrypoints.graphql_types import scalar
from rdf_persistence.schema.services.schema_annotations import (
    is_bookkeeping,
    is_client_written,
    is_unlabelled,
    json_name,
)
from rdf_persistence.schema.services.schema_families import derived_slots, held_members, is_held
from rdf_persistence.schema.services.schema_structure import LABEL

_INPUT = "Input"


class _Chosen(dict[str, Any]):
    """A coerced ``@oneOf``: one entry, the member's ``type`` and its part."""


def body_of(coerced: Mapping[str, Any]) -> dict[str, Any]:
    """The body REST takes for a coerced input: a ``null`` stays, a key not sent is absent."""
    return {key: _plain(value) for key, value in coerced.items()}


def _plain(value: Any) -> Any:
    if isinstance(value, _Chosen):
        ((kind, part),) = value.items()
        return {**body_of(part), TYPE_KEY: kind}
    if isinstance(value, dict):
        return body_of(value)
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


class Inputs:
    """The input types of one schema, each made once; ``names`` is the schema's own table."""

    def __init__(self, view: SchemaView, names: Names) -> None:
        self._view, self._names = view, names
        # By name and owner: a type found by its name alone may be another class's.
        self._made: dict[tuple[str, str], GraphQLInputObjectType] = {}

    def input_of(self, cls: ClassDefinition) -> GraphQLInputObjectType:
        """``<K>Input``: the slots a client writes on a create, the required ones non-null."""
        return self._object(cls, _INPUT, part=False)

    def patch_of(self, cls: ClassDefinition) -> GraphQLInputObjectType:
        """``<K>Patch``: the same slots, every one nullable."""
        return self._object(cls, "Patch", part=False)

    def has_fields(self, cls: ClassDefinition) -> bool:
        """Whether a client has a slot of ``cls`` to send: GraphQL takes no empty input type."""
        return any(self._client_slots(cls, part=False))

    def _client_slots(
        self, cls: ClassDefinition, *, part: bool, above: frozenset[str] = frozenset()
    ) -> Iterator[tuple[str, SlotDefinition]]:
        """The field and slot of each value a client writes on ``cls``, a part of those ``above``."""
        for field, slot in slot_fields(self._view, cls, aggregate=not part).items():
            written = is_client_written(slot) and not is_bookkeeping(slot)
            if written and (part or not slot.identifier) and self._has_value(slot, above):
                yield field, slot

    def _has_value(self, slot: SlotDefinition, above: frozenset[str]) -> bool:
        """Whether a client has a value for ``slot``: not when every part it may hold is empty."""
        view = self._view
        if slot.range not in view.all_classes() or not is_held(view, slot):
            return True
        kinds = held_members(view, slot) or [str(slot.range)]
        return any(self._part_has_fields(kind, above) for kind in kinds)

    def _part_has_fields(self, name: str, above: frozenset[str] = frozenset()) -> bool:
        """``has_fields`` for a part; one that holds its own class has that to send."""
        if name in above:
            return True
        cls = self._view.get_class(name)
        return any(self._client_slots(cls, part=True, above=above | {name}))

    def _object(self, cls: ClassDefinition, suffix: str, *, part: bool) -> GraphQLInputObjectType:
        name = f"{type_name(cls)}{suffix}"
        owner = f"the {'part ' if part else ''}{suffix.lower()} of {owner_of(cls)}"
        if (name, owner) in self._made:
            return self._made[name, owner]  # its fields may still be being added
        fields: dict[str, GraphQLInputField] = {}
        made = GraphQLInputObjectType(self._names.claim(name, owner), lambda: fields)
        self._made[name, owner] = made
        required = self._required(cls) if suffix == _INPUT else set()
        for field, slot in self._client_slots(cls, part=part):
            value = self._value(slot)
            of: GraphQLInputType = GraphQLNonNull(value) if slot.name in required else value
            fields[field] = GraphQLInputField(of, out_name=json_name(slot))
        return made

    def _required(self, cls: ClassDefinition) -> set[str]:
        """The slots the write form of ``cls`` requires."""
        view = self._view
        # A transformer may fill a derived slot, and an unlabelled class needs no label.
        optional = set(derived_slots(view, cls.name))
        if any(is_unlabelled(view.get_class(a)) for a in view.class_ancestors(cls.name)):
            optional.add(LABEL)
        # a part's ``id`` names a stored part, so a new one has none
        return {
            str(slot.name)
            for slot in view.class_induced_slots(cls.name)
            if slot.required and not slot.identifier and slot.name not in optional
        }

    def _value(self, slot: SlotDefinition) -> GraphQLNullableInputType:
        view = self._view
        of: GraphQLScalarType | GraphQLInputObjectType
        if slot.range not in view.all_classes():
            of = scalar(view, slot.range)
        elif not is_held(view, slot):
            of = GraphQLID
        elif members := held_members(view, slot):
            of = self._one_of(view.get_class(slot.range), members)
        else:
            of = self._object(view.get_class(slot.range), _INPUT, part=True)
        return GraphQLList(GraphQLNonNull(of)) if slot.multivalued else of

    def _one_of(self, cls: ClassDefinition, members: list[str]) -> GraphQLInputObjectType:
        """``<Range>OneOf``: one field per member with a slot to send, whose ``out_name`` is the member's ``type``."""
        name, owner = f"{type_name(cls)}OneOf", f"the choice of {owner_of(cls)}"
        if (name, owner) in self._made:
            return self._made[name, owner]
        fields: dict[str, GraphQLInputField] = {}
        made = GraphQLInputObjectType(
            self._names.claim(name, owner), lambda: fields, is_one_of=True, out_type=_Chosen
        )
        self._made[name, owner] = made
        names = Names()
        for member in filter(self._part_has_fields, members):
            kind = self._view.get_class(member)
            shown = type_name(kind)
            field = names.claim(shown[:1].lower() + shown[1:], owner_of(kind))
            fields[field] = GraphQLInputField(
                self._object(kind, _INPUT, part=True), out_name=member
            )
        return made
