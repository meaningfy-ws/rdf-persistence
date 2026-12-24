"""The attribute a slot becomes: its name, default, range and the marks its annotations set."""

import re
from collections.abc import Callable

from linkml.generators.pydanticgen.build import SlotResult
from linkml.generators.pydanticgen.pydanticgen import make_valid_python_identifier
from linkml.generators.pydanticgen.template import Import, ObjectImport, PydanticAttribute
from linkml_runtime.linkml_model.meta import SlotDefinition, TypeDefinition
from linkml_runtime.utils.formatutils import camelcase, underscore
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_annotations import (
    FIELD_NAME_SLOT,
    TRUE_TEXT,
    annotation_text,
    is_internal,
    is_python_name,
)
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.extensions.pydantic_split.aliases import alias_heads
from rdf_persistence_generation.extensions.pydantic_split.overrides import overrides_incompatibly
from rdf_persistence_generation.generated.rp_generation import GenerationAnnotation
from rdf_persistence_generation.pydantic_members import as_union
from rdf_persistence_generation.schema_reading import is_switched_on

_LIST_DEFAULT = re.compile(
    r"string\((.*)\)"
)  # the ifabsent of a multivalued slot: its names, comma-separated


class InternalAttribute(PydanticAttribute):  # type: ignore[misc, unused-ignore]  # -- LinkML is untyped
    """A pydantic attribute that also knows whether its slot is ``internal`` and whether it is ``incompatible`` (see the template)."""

    internal: bool = False
    incompatible: bool = False
    """The field's type is not a subtype of an ancestor's; the template marks the line."""
    secret: bool = False
    strict: bool = False
    default_factory: str | None = None


def internal_attribute(
    slot: SlotResult,
    sv: SchemaView,
    members: list[str],
    class_name: Callable[[str], str],
) -> InternalAttribute:
    """The slot's attribute: ``members`` are the classes its range is typed as, ``class_name`` gives a class its Python name."""
    fields = {name: getattr(slot.attribute, name) for name in PydanticAttribute.model_fields}
    fields["description"] = slot.source.description  # the raw text, as for classes
    fields["range"] = alias_heads(str(slot.attribute.range))  # #243
    if members:
        fields["range"] = as_union(
            str(fields["range"]),
            class_name(str(slot.source.range)),
            [class_name(name) for name in members],
        )
    if _named_after_slot(slot):
        fields["name"] = make_valid_python_identifier(underscore(slot.source.name))
        fields["alias"] = slot.source.alias or slot.attribute.alias  # stock's, e.g. `class`
    if slot.source.multivalued and slot.source.ifabsent is not None:
        fields["predefined"] = _list_default(slot.source)
    factory = _default_factory(slot.source)
    if factory is not None:
        fields["range"] = factory  # never absent, so never ``Optional``
    internal = is_internal(slot.source)
    secret = annotation_text(slot.source, GenerationAnnotation.SECRET) == TRUE_TEXT
    return InternalAttribute(
        **fields,
        internal=internal,
        incompatible=overrides_incompatibly(slot.source, sv),
        secret=secret,
        strict=annotation_text(slot.source, GenerationAnnotation.STRICT) == TRUE_TEXT,
        default_factory=factory,
    )


def _named_after_slot(slot: SlotResult) -> bool:
    """Whether the field is the slot's own name: the alias is no Python name, or the slot opts in (``field_name: slot``)."""
    opted_in = annotation_text(slot.source, GenerationAnnotation.FIELD_NAME) == FIELD_NAME_SLOT
    return opted_in or not is_python_name(slot.attribute.alias)


def _list_default(slot: SlotDefinition) -> str:
    """The Python list a multivalued slot's ``ifabsent: string(a, b)`` stands for.

    The stock generator writes the one string ``"a, b"`` as the default of a list field, which is no list.
    """
    found = _LIST_DEFAULT.fullmatch(str(slot.ifabsent))
    if found is None:
        raise SchemaGenerationError(
            f"{slot.name} is multivalued: its ifabsent must be string(a, b, ...), got {slot.ifabsent}"
        )
    return repr([name.strip() for name in found.group(1).split(",")])


def _default_factory(slot: SlotDefinition) -> str | None:
    """The class name a ``default_instance`` slot builds its default from; None for any other slot.

    The hard check (``checks/default_instance.py``) has already refused a slot whose range is no class.
    """
    flagged = is_switched_on(slot, GenerationAnnotation.DEFAULT_INSTANCE)
    return camelcase(str(slot.range)) if flagged else None


def python_module(definition: TypeDefinition) -> str | None:
    return annotation_text(definition, GenerationAnnotation.PYTHON_IMPORT)


def python_import(definition: TypeDefinition) -> Import:
    return Import(
        module=str(python_module(definition)), objects=[ObjectImport(name=str(definition.repr))]
    )
