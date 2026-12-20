"""Step 5b (PD-24): the OpenAPI component schemas, from ``gen-json-schema`` and trimmed to what the API shows.

Nothing is written by hand: LinkML's JSON Schema generator describes every class of the schema. This
module trims its output: it drops the slots the API never shows (the bookkeeping the session writes,
the ``internal`` slots), marks the identifier read-only since the service assigns it, and points the
references into an OpenAPI document's ``components/schemas``. The result is one file next to the
context; the service reads it when it builds its OpenAPI document, so a running service needs no
generator. A standalone JSON Schema file is not a v1 artefact: this one is a fragment of the OpenAPI
document.
"""

import copy
import json
from pathlib import Path
from typing import Any

from linkml.generators.jsonschemagen import JsonSchemaGenerator
from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import XSD, URIRef

from rdf_persistence.core.services.artifacts import (
    COMPONENT_REFERENCES,
    COMPONENTS_FILE,
    DEFINITIONS,
    REF,
    SCHEMAS,
)
from rdf_persistence.schema.services.schema import SERVED_SCHEMAS, load_schema, metamodel_importmap
from rdf_persistence.schema.services.schema_annotations import (
    is_bookkeeping,
    is_client_written,
    is_internal,
    json_name,
)
from rdf_persistence.schema.services.schema_families import (
    ANY_CLASS_URI,
    derived_slots,
    held_members,
    write_form,
    write_set,
)
from rdf_persistence.schema.services.schema_roots import is_toolkit_written
from rdf_persistence.schema.services.schema_slots import is_lang_range
from rdf_persistence.schema.services.schema_structure import apply_defaults
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.generated.rp_generation import GeneratedFile

# One JSON Schema definition: JSON data of a library, not a model of ours.
JsonSchema = dict[str, Any]


def _generated(schema_path: Path) -> dict[str, JsonSchema]:
    generator = JsonSchemaGenerator(
        str(schema_path), importmap=metamodel_importmap(), include_null=False
    )
    apply_defaults(
        generator.schemaview, schema_path.parent, roots=toolkit_roots()
    )  # PD-8: the same view as the Python
    definitions: dict[str, JsonSchema] = json.loads(generator.serialize())["$defs"]
    return definitions


def _hidden_properties(view: SchemaView, class_name: str) -> set[str]:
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


def _identifier_properties(view: SchemaView, class_name: str) -> set[str]:
    """The JSON names of the identifier slots of a class."""
    return {json_name(slot) for slot in view.class_induced_slots(class_name) if slot.identifier}


PROPERTIES_KEY = "properties"  # the key of a JSON Schema definition that holds its slots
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


def _shown_properties(
    view: SchemaView, name: str, definition: JsonSchema, hidden: set[str]
) -> dict[str, JsonSchema]:
    """The properties the API shows, but the ``hidden`` ones: strings where a read gives text, the identifier read-only."""
    read_only = _identifier_properties(view, name) | _shown_tracking(view, name)
    rewrites = _rewrites(view, name)
    shown = {}
    for prop, body in definition["properties"].items():
        if prop in hidden:
            continue
        body = _rewritten(body, rewrites[prop]) if prop in rewrites else body
        shown[prop] = {**body, "readOnly": True} if prop in read_only else body
    return shown


CLOSED_KEYS = frozenset({"additionalProperties"})  # what closes a definition to other properties


def _open_when_abstract(view: SchemaView, name: str, definition: JsonSchema) -> JsonSchema:
    """An abstract class's definition without ``additionalProperties: false``.

    A subclass adds slots, so ``allOf: [Base]`` must not refuse them (typed-ts-client G-1).
    """
    if not view.get_class(name).abstract:
        return definition
    return {key: value for key, value in definition.items() if key not in CLOSED_KEYS}


def _trimmed(view: SchemaView, name: str, definition: JsonSchema) -> JsonSchema:
    """The definition without the slots the API does not show, its identifier read-only.

    ``linkml:Any`` is any JSON value, so its component is unconstrained (the stock schema lists
    five JSON kinds and ``additionalProperties``), which openapi-typescript renders ``unknown``.
    """
    if name in view.all_classes() and view.get_class(name).class_uri == ANY_CLASS_URI:
        return {key: definition[key] for key in KEPT_ON_REWRITE if key in definition}
    if name not in view.all_classes() or PROPERTIES_KEY not in definition:
        return definition
    hidden = _hidden_properties(view, name)
    kept = _shown_properties(view, name, definition, hidden)
    required = [prop for prop in definition.get("required", []) if prop not in hidden]
    kept.setdefault(TYPE_PROPERTY, TYPE_SCHEMA)
    trimmed = {**definition, "properties": kept}
    if required:
        trimmed["required"] = required
    else:
        trimmed.pop("required", None)
    return _open_when_abstract(view, name, trimmed)


def _retargeted(node: Any) -> Any:
    """``node`` with its references pointing into the OpenAPI document's components."""
    if isinstance(node, dict):
        return {
            key: value.replace(DEFINITIONS, COMPONENT_REFERENCES)
            if key == REF and isinstance(value, str)
            else _retargeted(value)
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_retargeted(value) for value in node]
    return node


def _pointed_at_write_forms(node: Any, written: set[str]) -> Any:
    """``node`` with each reference to a class of ``written`` (directly or under ``items``) pointing at its write form."""
    if isinstance(node, dict):
        return {
            key: _write_form_reference(value, written)
            if key == REF and isinstance(value, str)
            else _pointed_at_write_forms(value, written)
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_pointed_at_write_forms(value, written) for value in node]
    return node


def _write_form_reference(reference: str, written: set[str]) -> str:
    """``reference`` to a component, as to its write form when the class is in ``written``."""
    prefix, _, name = reference.rpartition("/")
    return f"{prefix}/{write_form(name)}" if name in written else reference


def _write_form(
    view: SchemaView, name: str, component: JsonSchema, written: set[str]
) -> JsonSchema:
    """The component of the class's write form (D-6): what a client sends on a create or replace.

    A copy of the class's component less the ``toolkit_filled`` slots (#933), its ``required`` less
    the identifier and the slots a write transformer derives, and its references to a class that has
    a write form pointing at that form.
    """
    slots, derived = view.class_induced_slots(name), derived_slots(view, name)
    refused = {json_name(slot) for slot in slots if not is_client_written(slot)}
    left_out = (
        refused
        | _identifier_properties(view, name)
        | {json_name(slot) for slot in slots if slot.name in derived}
    )
    form: JsonSchema = _pointed_at_write_forms(copy.deepcopy(component), written)
    form["title"] = f"{component.get('title', name)} (write)"
    for prop in refused:
        form.get(PROPERTIES_KEY, {}).pop(prop, None)
    required = [prop for prop in component.get("required", []) if prop not in left_out]
    if required:
        form["required"] = required
    else:
        form.pop("required", None)
    return form


def _with_write_forms(
    view: SchemaView, folder: Path, schemas: dict[str, JsonSchema]
) -> dict[str, JsonSchema]:
    """``schemas`` and the write form of each class of the write set (``write_set``) this file publishes."""
    written = {name for name in write_set(view, folder) if name in schemas}
    forms = {write_form(name): _write_form(view, name, schemas[name], written) for name in written}
    return dict(sorted({**schemas, **forms}.items()))


def _declared(schema_path: Path) -> set[str]:
    """The classes and enums the file at ``schema_path`` declares, not those it imports."""
    declared = load_schema(schema_path).schema
    return {*declared.classes, *declared.enums}


def _refuse_import_of_a_later_schema(schema_path: Path, later: list[Path]) -> None:
    """Refuse a served schema that imports one listed after it in ``SERVED_SCHEMAS``.

    Raises:
        SchemaGenerationError: ``schema_path`` imports a served schema in ``later``; it names both.
    """
    view = load_schema(schema_path)
    imported = {*view.all_classes(), *view.all_enums()} - _declared(schema_path)
    for served in later:
        if imported & _declared(served):
            raise SchemaGenerationError(
                f"{schema_path.name} imports {served.name}, which SERVED_SCHEMAS lists after it: "
                "list a schema before the ones that import it"
            )


def _left_out(schema_path: Path) -> set[str]:
    """The classes and enums that another served schema than ``schema_path`` publishes.

    The service merges the files of the served schemas and refuses a name in two of them (PD-10).
    A served schema leaves out what a served schema listed before it generates (its imports of
    another served schema, and of a metamodel module both import), except a class it declares
    itself: a class two served schemas declare stays in both files, so the merge refuses it. A
    schema that is not served leaves out everything the served schemas declare.

    Raises:
        SchemaGenerationError: The schema imports a served schema listed after it.
    """
    resolved = [served.resolve() for served in SERVED_SCHEMAS]
    if schema_path.resolve() not in resolved:
        return {name for served in SERVED_SCHEMAS for name in _declared(served)}
    position = resolved.index(schema_path.resolve())
    _refuse_import_of_a_later_schema(schema_path, list(SERVED_SCHEMAS[position + 1 :]))
    earlier = {name for served in SERVED_SCHEMAS[:position] for name in _generated(served)}
    return earlier - _declared(schema_path)


def render(schema_path: Path) -> list[GeneratedFile]:
    """``openapi-components.json``: the component schema of every class of the schema, by name.

    A class that another served schema publishes is left out (see ``_left_out``).
    """
    view = load_schema(schema_path)
    left_out = _left_out(schema_path)
    schemas = {
        name: _retargeted(_trimmed(view, name, definition))
        for name, definition in sorted(_generated(schema_path).items())
        if name not in left_out
    }
    schemas = _with_write_forms(view, schema_path.parent, schemas)
    text = json.dumps({SCHEMAS: schemas}, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return [GeneratedFile(name=COMPONENTS_FILE, text=text)]
