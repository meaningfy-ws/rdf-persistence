"""The model-shape test (PD-27 item 5): generated pydantic fields against the schema's induced slots."""

import types
import typing
from collections.abc import Iterable, Mapping

from linkml_runtime.utils.formatutils import underscore
from pydantic import BaseModel
from pydantic.fields import FieldInfo

from rdf_persistence.schema.services.schema_annotations import field_name
from rdf_persistence.testkit.generated.rp_testkit import ClassShape, FieldFlags, SlotShape


def model_shape_diff(shapes: list[ClassShape], models: Iterable[type[BaseModel]]) -> list[str]:
    """Where the pydantic fields of the generated classes differ from the shapes (name, required,
    multivalued); empty when they agree. Catches stale or hand-edited generated code."""
    by_name = {m.__name__: m for m in models}
    lines: list[str] = []
    for shape in shapes:
        model = by_name.get(shape.class_name)
        if model is None:
            lines.append(f"class without a generated model: {shape.class_name}")
        else:
            lines += _field_lines(shape, model)
    return lines


def model_schema_diff(
    components: Mapping[str, Mapping[str, typing.Any]], models: Iterable[type[BaseModel]]
) -> list[str]:
    """Where a generated model requires a property the JSON Schema leaves optional, or the reverse.

    ``components`` is the ``schemas`` object of a generated ``openapi-components.json``. Models
    without a component, and properties absent from one, are skipped. Empty when they agree.
    """
    lines: list[str] = []
    for model in models:
        component = components.get(model.__name__)
        if component is not None:
            lines += _required_lines(model, component)
    return lines


def _required_lines(model: type[BaseModel], component: Mapping[str, typing.Any]) -> list[str]:
    properties, required = component.get("properties", {}), set(component.get("required", []))
    in_code = {(f.alias or n): _is_required(f) for n, f in model.model_fields.items()}
    return [
        f"required differs: {model.__name__}.{key}: "
        f"required {in_code[key]} in code, {key in required} in schema"
        for key in in_code
        if key in properties and in_code[key] != (key in required)
    ]


def _field_lines(shape: ClassShape, model: type[BaseModel]) -> list[str]:
    fields = model.model_fields
    slots = {_field_key(s, fields): s for s in shape.slots or []}
    lines = [f"field without a slot: {shape.class_name}.{n}" for n in fields if n not in slots]
    for key, slot in slots.items():
        if key in fields:
            lines += _flag_lines(shape.class_name, slot, fields[key])
        else:
            lines.append(f"slot without a field: {shape.class_name}.{slot.name}")
    return lines


def _field_key(slot: SlotShape, fields: Mapping[str, FieldInfo]) -> str:
    """The field of a slot: named after the alias (the stock rule), or after the slot when the slot
    opted in with ``field_name: slot`` (D-52); the alias-form name when neither is a field."""
    by_alias, by_name = str(underscore(slot.alias or slot.name)), field_name(slot.name)
    return by_name if by_alias not in fields and by_name in fields else by_alias


def _flag_lines(class_name: str, slot: SlotShape, field: FieldInfo) -> list[str]:
    in_code = FieldFlags(required=_is_required(field), multivalued=_is_list(field))
    in_schema = FieldFlags(required=slot.required, multivalued=slot.multivalued)
    return [
        f"field differs: {class_name}.{slot.name}: {flag} {getattr(in_code, flag)} in code, "
        f"{getattr(in_schema, flag)} in schema"
        for flag in FieldFlags.model_fields
        if getattr(in_code, flag) != getattr(in_schema, flag)
    ]


def _is_required(field: FieldInfo) -> bool:
    """A required slot with an ``ifabsent`` default is still required: the annotation, not the
    default, decides (D-5); a default factory, which the generator writes for a ``default_instance``
    slot, makes the field not required (D-11)."""
    if field.default_factory is not None:
        return False
    return field.is_required() or type(None) not in _members(field)


def _members(field: FieldInfo) -> tuple[typing.Any, ...]:
    annotation = field.annotation
    origin = typing.get_origin(annotation)
    if origin is typing.Union or origin is types.UnionType:
        return typing.get_args(annotation)
    return (annotation,)


def _is_list(field: FieldInfo) -> bool:
    annotation = field.annotation
    members = (
        typing.get_args(annotation)
        if typing.get_origin(annotation) is typing.Union
        else (annotation,)
    )
    return any(typing.get_origin(m) is list for m in members)
