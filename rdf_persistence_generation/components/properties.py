from typing import Any

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import XSD, URIRef

from rdf_persistence.core.services.artifacts import DEFINITIONS, REF
from rdf_persistence.schema.services.schema_annotations import (
    is_bookkeeping,
    is_internal,
    json_name,
)
from rdf_persistence.schema.services.schema_families import held_members
from rdf_persistence.schema.services.schema_roots import is_toolkit_written
from rdf_persistence.schema.services.schema_slots import is_lang_range

# One JSON Schema definition: JSON data of a library, not a model of ours.
JsonSchema = dict[str, Any]


def hidden_properties(view: SchemaView, class_name: str) -> set[str]:
    """The JSON names of the slots of a class that the API never shows.

    A bookkeeping slot stays shown when the class's model requires it (``PrefixEntry.version``,
    which the service answers with), or when the toolkit writes the class (``rp_writes: toolkit``):
    it answers such a root as the model, tracking included (react-layer DD-13; see
    ``_shown_tracking``). An ``internal`` slot is never shown.
    """
    shown_tracking = _shown_tracking(view, class_name)
    return {
        json_name(slot)
        for slot in view.class_induced_slots(class_name)
        if (is_bookkeeping(slot) and not slot.required and json_name(slot) not in shown_tracking)
        or is_internal(slot)
    }


def _shown_tracking(view: SchemaView, class_name: str) -> set[str]:
    """The JSON names of the optional bookkeeping slots a class's answer carries: those of a toolkit-written root.

    A document's answer is framed from the stored triples, which leave the tracking out; a root the
    toolkit writes is answered as its model, with the tracking it was read with. They are read-only
    and never required.
    """
    if not is_toolkit_written(view.get_class(class_name)):
        return set()
    return {
        json_name(slot)
        for slot in view.class_induced_slots(class_name)
        if is_bookkeeping(slot) and not slot.required and not is_internal(slot)
    }


def identifier_properties(view: SchemaView, class_name: str) -> set[str]:
    """The JSON names of the identifier slots of a class."""
    return {json_name(slot) for slot in view.class_induced_slots(class_name) if slot.identifier}


PROPERTIES_KEY = "properties"  # the key of a JSON Schema definition that holds its slots
ONE_OF_KEY = "oneOf"  # what linkml writes for an exactly_one_of class: one branch per alternative
TYPE_PROPERTY = (
    "type"  # a plain JSON read carries it, and a write may name it (services.documents.TYPE_KEYS)
)
TYPE_SCHEMA: JsonSchema = {
    "type": "string",
    "description": "The class of the node: its name or IRI. Set by the service on a read; "
    "a write may name the class or one of its subclasses.",
}


STRING_SCHEMA: JsonSchema = {"type": "string"}
# The ranges a read gives as a JSON string holding the lexical form (DEC-8, PD-8); the stock generator says number.
STRING_RANGES = frozenset({XSD.decimal, XSD.float})
ITEMS_KEY = "items"
ARRAY_TYPE = "array"
KEPT_ON_REWRITE = ("title", "description")  # a bound such as ``minimum`` means nothing on a string


# A language string is a JSON value object, ``{"@value": ..., "@language": ...}`` (PD-13).
LANG_STRING_SCHEMA: JsonSchema = {
    "type": "object",
    "required": ["@value", "@language"],
    "additionalProperties": False,
    "properties": {"@value": STRING_SCHEMA, "@language": STRING_SCHEMA},
}


def _derives_from(view: SchemaView, slot: SlotDefinition, iris: frozenset[URIRef]) -> bool:
    """Whether the slot's range is, or derives from, a type whose expanded IRI is in ``iris``."""
    if slot.range not in view.all_types():
        return False
    return any(
        URIRef(view.expand_curie(view.get_type(ancestor).uri)) in iris
        for ancestor in view.type_ancestors(slot.range)
        if view.get_type(ancestor).uri
    )


def _is_string_range(view: SchemaView, slot: SlotDefinition) -> bool:
    """Whether the slot's range is, or derives from, ``xsd:decimal`` or ``xsd:float``."""
    return _derives_from(view, slot, STRING_RANGES)


def _rewritten(body: JsonSchema, schema: JsonSchema) -> JsonSchema:
    """``body`` as ``schema``: its item schema when it is a list, keeping its title and description."""
    if body.get("type") == ARRAY_TYPE:
        return {**body, ITEMS_KEY: schema}
    return {**{key: body[key] for key in KEPT_ON_REWRITE if key in body}, **schema}


def _rewrites(view: SchemaView, class_name: str) -> dict[str, JsonSchema]:
    """The schema a read gives, by JSON name, for the slots of a class the stock schema gets wrong.

    Decimal and float are strings though the stock schema says number; a language string is a value
    object though it says string; a part over a class family is any of its members (the stock schema
    names the range only).
    """
    found: dict[str, JsonSchema] = {}
    for slot in view.class_induced_slots(class_name):
        if _is_string_range(view, slot):
            found[json_name(slot)] = STRING_SCHEMA
        elif is_lang_range(view, slot.range):
            found[json_name(slot)] = LANG_STRING_SCHEMA
        elif members := held_members(view, slot):  # D-3: a part is any of the concrete family
            found[json_name(slot)] = {"anyOf": [{REF: f"{DEFINITIONS}{name}"} for name in members]}
    return found


def typed_branches(definition: JsonSchema) -> JsonSchema:
    """``definition`` with each ``oneOf`` branch (an ``exactly_one_of`` alternative) typed by the class's own slots (#1261).

    linkml writes the slots of a branch empty (``{"role": {}}``), so a client types the required slot
    ``string | undefined``. Each branch gives its slots the schema the class gives them, and bars
    (``false``) the slots only the other branches name, as the TypeScript presence type does (``never``).
    """
    branches = definition.get(ONE_OF_KEY)
    if not branches:
        return definition
    slots = definition.get(PROPERTIES_KEY, {})
    every = {name for branch in branches for name in branch.get(PROPERTIES_KEY, {})}
    typed = []
    for branch in branches:
        held = branch.get(PROPERTIES_KEY, {})
        properties = {name: slots.get(name, {}) if name in held else False for name in every}
        typed.append({**branch, PROPERTIES_KEY: properties})
    return {**definition, ONE_OF_KEY: typed}


def shown_properties(
    view: SchemaView, name: str, definition: JsonSchema, hidden: set[str]
) -> dict[str, JsonSchema]:
    """The properties the API shows, but the ``hidden`` ones: strings where a read gives text, the identifier read-only."""
    read_only = identifier_properties(view, name) | _shown_tracking(view, name)
    rewrites = _rewrites(view, name)
    shown = {}
    for prop, body in definition["properties"].items():
        if prop in hidden:
            continue
        body = _rewritten(body, rewrites[prop]) if prop in rewrites else body
        shown[prop] = {**body, "readOnly": True} if prop in read_only else body
    return shown
