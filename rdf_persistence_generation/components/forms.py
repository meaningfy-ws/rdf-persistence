import copy
from pathlib import Path
from typing import Any

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.services.artifacts import COMPONENT_REFERENCES, DEFINITIONS, REF
from rdf_persistence.schema.services.schema_annotations import is_client_written, json_name
from rdf_persistence.schema.services.schema_families import (
    ANY_CLASS_URI,
    derived_slots,
    write_form,
    write_set,
)
from rdf_persistence_generation.components.properties import (
    KEPT_ON_REWRITE,
    PROPERTIES_KEY,
    TYPE_PROPERTY,
    TYPE_SCHEMA,
    JsonSchema,
    hidden_properties,
    identifier_properties,
    shown_properties,
)

REQUIRED_KEY = "required"
ONE_OF_KEY = "oneOf"  # an exactly_one_of rule: one branch per alternative
ALL_OF_KEY = "allOf"
CLOSED_KEYS = frozenset({"additionalProperties"})  # what closes a definition to other properties


def _open_when_abstract(view: SchemaView, name: str, definition: JsonSchema) -> JsonSchema:
    """An abstract class's definition without ``additionalProperties: false``.

    A subclass adds slots, so ``allOf: [Base]`` must not refuse them (typed-ts-client G-1).
    """
    if not view.get_class(name).abstract:
        return definition
    return {key: value for key, value in definition.items() if key not in CLOSED_KEYS}


def trimmed(view: SchemaView, name: str, definition: JsonSchema) -> JsonSchema:
    """The definition without the slots the API does not show, its identifier read-only.

    ``linkml:Any`` is any JSON value, so its component is unconstrained (the stock schema lists
    five JSON kinds and ``additionalProperties``), which openapi-typescript renders ``unknown``.
    """
    if _is_any(view, name):
        return {key: definition[key] for key in KEPT_ON_REWRITE if key in definition}
    if name not in view.all_classes() or PROPERTIES_KEY not in definition:
        return definition
    hidden = hidden_properties(view, name)
    kept = shown_properties(view, name, definition, hidden)
    kept.setdefault(TYPE_PROPERTY, TYPE_SCHEMA)
    required = [prop for prop in definition.get("required", []) if prop not in hidden]
    result = _with_required({**definition, "properties": kept}, required)
    return _open_when_abstract(view, name, result)


def _is_any(view: SchemaView, name: str) -> bool:
    return name in view.all_classes() and view.get_class(name).class_uri == ANY_CLASS_URI


def _with_required(definition: JsonSchema, required: list[str]) -> JsonSchema:
    """``definition`` with its ``required`` list, or without the key when the list is empty."""
    rest = {key: value for key, value in definition.items() if key != REQUIRED_KEY}
    return {**rest, REQUIRED_KEY: required} if required else rest


def with_typed_branches(
    view: SchemaView, name: str, component: JsonSchema, generated: dict[str, JsonSchema]
) -> JsonSchema:
    """``component`` with the ``exactly_one_of`` rules of the class and its ancestors, as its TypeScript type states them (#1261).

    The stock schema (``generated``) leaves the slots of a ``oneOf`` branch untyped, so a client reads
    a required slot as possibly undefined, and it writes a rule on the class that declares it only.
    """
    slots = component.get(PROPERTIES_KEY, {})
    rules = [
        {ONE_OF_KEY: _typed_branches(branches, slots)}
        for branches in _one_of_rules(view, name, generated)
    ]
    if len(rules) > 1:
        rest = {key: value for key, value in component.items() if key != ONE_OF_KEY}
        return {**rest, ALL_OF_KEY: [*rest.get(ALL_OF_KEY, []), *rules]}
    return {**component, **rules[0]} if rules else component


def _one_of_rules(
    view: SchemaView, name: str, generated: dict[str, JsonSchema]
) -> list[list[JsonSchema]]:
    """The ``oneOf`` branches of the class and of each ancestor that declares a rule; none for an enum."""
    ancestors = view.class_ancestors(name) if name in view.all_classes() else []
    found = [generated.get(ancestor, {}).get(ONE_OF_KEY) for ancestor in ancestors]
    return [branches for branches in found if branches]


def _typed_branches(branches: list[JsonSchema], slots: dict[str, JsonSchema]) -> list[JsonSchema]:
    """Each branch with its slots typed as in ``slots``, and barred (``false``) the slots only another branch names."""
    barred = {prop: False for branch in branches for prop in branch.get(PROPERTIES_KEY, {})}
    return [
        {**branch, PROPERTIES_KEY: {**barred, **_held_slots(branch, slots)}} for branch in branches
    ]


def _held_slots(branch: JsonSchema, slots: dict[str, JsonSchema]) -> dict[str, JsonSchema]:
    """The slots a branch names, typed as in ``slots``, less those it says are absent."""
    absent = branch.get("not", {}).get(REQUIRED_KEY, [])
    return {
        prop: {**body, **slots.get(prop, {})}
        for prop, body in branch.get(PROPERTIES_KEY, {}).items()
        if prop not in absent
    }


def retargeted(node: Any) -> Any:
    """``node`` with its references pointing into the OpenAPI document's components."""
    if isinstance(node, dict):
        return {
            key: value.replace(DEFINITIONS, COMPONENT_REFERENCES)
            if key == REF and isinstance(value, str)
            else retargeted(value)
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [retargeted(value) for value in node]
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


def _drop_properties(form: JsonSchema, names: set[str]) -> None:
    for prop in names:
        form.get(PROPERTIES_KEY, {}).pop(prop, None)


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
        | identifier_properties(view, name)
        | {json_name(slot) for slot in slots if slot.name in derived}
    )
    form: JsonSchema = _pointed_at_write_forms(copy.deepcopy(component), written)
    form["title"] = f"{component.get('title', name)} (write)"
    _drop_properties(form, refused)
    required = [prop for prop in component.get("required", []) if prop not in left_out]
    return _with_required(form, required)


def with_write_forms(
    view: SchemaView, folder: Path, schemas: dict[str, JsonSchema]
) -> dict[str, JsonSchema]:
    """``schemas`` and the write form of each class of the write set (``write_set``) this file publishes."""
    written = {name for name in write_set(view, folder) if name in schemas}
    forms = {write_form(name): _write_form(view, name, schemas[name], written) for name in written}
    return dict(sorted({**schemas, **forms}.items()))
