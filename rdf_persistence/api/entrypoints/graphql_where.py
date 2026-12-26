"""The input types of a page's conditions and order, from the slots a listing takes (graphql-read-write D-4).

The types only name what REST's query string can ask; every limit and refusal stays REST's. A field's
``out_name`` and an order's value are the listing's own name of the slot. Imports ``graphql``, so it is
imported only when GraphQL is on.
"""

from graphql import (
    GraphQLBoolean,
    GraphQLEnumType,
    GraphQLEnumValue,
    GraphQLID,
    GraphQLInputField,
    GraphQLInputObjectType,
    GraphQLInputType,
    GraphQLList,
    GraphQLNamedType,
    GraphQLNonNull,
    GraphQLScalarType,
    GraphQLString,
)
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.graphql_names import (
    Names,
    field_name,
    owner_of,
    slot_owner,
    type_name,
)
from rdf_persistence.api.entrypoints.graphql_types import scalar
from rdf_persistence.persistence.services.list_parameters import PARAMETERS
from rdf_persistence.persistence.services.list_request import DESCENDING, sort_keys
from rdf_persistence.schema.services.schema import AGGREGATE_ROOT
from rdf_persistence.schema.services.schema_annotations import is_tenant_root
from rdf_persistence.schema.services.schema_families import (
    family_listable_slots,
    listable_slots,
)
from rdf_persistence.schema.services.schema_roots import database_of
from rdf_persistence.schema.services.schema_slots import holds_lang_string, holds_text


def _any_of(of: GraphQLScalarType) -> GraphQLInputField:
    return GraphQLInputField(GraphQLList(GraphQLNonNull(of)))


class Conditions:
    """The condition and order types of one schema, each made once; ``names`` is the schema's own table."""

    def __init__(self, view: SchemaView, names: Names) -> None:
        self._view, self._names = view, names
        # By name and owner: a type found by its name alone may be another class's.
        self._made: dict[tuple[str, str], GraphQLNamedType] = {}

    @property
    def types(self) -> list[GraphQLNamedType]:
        return list(self._made.values())

    def where_of(self, cls: ClassDefinition) -> GraphQLInputObjectType | None:
        """The ``where`` of a page of ``cls``: one field per slot a listing of its family filters on; None without one."""
        slots = family_listable_slots(self._view, cls)
        reached = {key: slot for key, slot in slots.items() if key not in PARAMETERS}
        return self._where(cls, reached, path=False)

    def order_of(self, cls: ClassDefinition) -> GraphQLEnumType:
        """The orders of a page of ``cls``: two per name ``sort_keys`` gives, each with REST's ``sort`` as its value."""
        slots = family_listable_slots(self._view, cls)
        names, values = Names(), {}
        for key in sort_keys(self._view, cls):
            name = key.removeprefix(DESCENDING)
            slot = slots.get(name)
            shown = field_name(slot) if slot else name
            direction = "desc" if key.startswith(DESCENDING) else "asc"
            owner = slot_owner(cls, slot) if slot else f"the order of {owner_of(cls)} by {name}"
            values[names.claim(f"{shown}_{direction}", owner)] = GraphQLEnumValue(key)
        owner = f"the order of {owner_of(cls)}"
        name = self._names.claim(f"{type_name(cls)}Order", owner)
        self._made[name, owner] = made = GraphQLEnumType(name, values)
        return made

    def _where(
        self, cls: ClassDefinition, slots: dict[str, SlotDefinition], *, path: bool
    ) -> GraphQLInputObjectType | None:
        if path:  # past a reference REST takes no ``absent``, all a language string has
            slots = {k: s for k, s in slots.items() if not holds_lang_string(self._view, s)}
        name = f"{type_name(cls)}{'PathWhere' if path else 'Where'}"
        if not slots:
            return None  # GraphQL has no empty input type
        owner = f"the {'path ' if path else ''}conditions of {owner_of(cls)}"
        known = self._made.get((name, owner))
        if isinstance(known, GraphQLInputObjectType):
            return known  # its fields may still be being added: a path may lead back to its class
        fields: dict[str, GraphQLInputField] = {}
        made = self._input(name, owner, fields)
        names = Names()
        for key, slot in slots.items():
            field = names.claim(field_name(slot), slot_owner(cls, slot))
            fields[field] = GraphQLInputField(self._condition(cls, slot, path=path), out_name=key)
        return made

    def _condition(
        self, cls: ClassDefinition, slot: SlotDefinition, *, path: bool
    ) -> GraphQLInputType:
        """What may be asked of ``slot``: the type shared by the slots that take the same operators."""
        view = self._view
        fields: dict[str, GraphQLInputField] = {}
        where = None
        prefix, owner = "Rp", "a type of the toolkit"
        if holds_lang_string(view, slot):
            kind = "LangString"
        elif slot.range in view.all_classes():
            kind = GraphQLID.name
            fields["in"] = _any_of(GraphQLID)
            target = self._target(cls, slot)
            where = target and self._where(target, listable_slots(view, target), path=True)
            if target and where:
                prefix, kind = type_name(target), ""
                owner = f"the conditions on a reference to {owner_of(target)}"
                fields["where"] = GraphQLInputField(where)
        else:
            of = scalar(view, slot.range)
            kind = of.name
            fields["in"] = _any_of(of)
            if holds_text(view, slot):
                kind = "Text"
                fields["contains"] = _any_of(GraphQLString)
        if not path:
            fields["absent"] = GraphQLInputField(GraphQLBoolean)
        name = f"{prefix}{kind}{'Path' if path else ''}Condition"
        made = self._made.get((name, owner))
        return (
            made if isinstance(made, GraphQLInputObjectType) else self._input(name, owner, fields)
        )

    def _target(self, cls: ClassDefinition, slot: SlotDefinition) -> ClassDefinition | None:
        """The aggregate a condition may reach through ``slot``: the rule of ``Listings._hop``."""
        view = self._view
        target = view.get_class(slot.range)
        if AGGREGATE_ROOT not in view.class_ancestors(target.name) or is_tenant_root(target):
            return None
        return target if database_of(view, target) == database_of(view, cls) else None

    def _input(
        self, name: str, owner: str, fields: dict[str, GraphQLInputField]
    ) -> GraphQLInputObjectType:
        made = GraphQLInputObjectType(self._names.claim(name, owner), lambda: fields)
        self._made[name, owner] = made
        return made
