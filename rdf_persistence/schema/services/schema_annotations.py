"""What the toolkit's annotations say about an element: their text, flags and the names they give (PD-22).

The reads every other ``schema_*`` module builds on: an annotation's value as written, the flags
(owned, internal, bookkeeping, unlabelled), the workflow and deletion rules of a class, and the one
naming rule of a slot's field. Needs only ``linkml-runtime``.
"""

import keyword
from enum import Enum

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import (
    GraphKind,
    OnReferencedDelete,
    RpAnnotation,
)

ACTIVITY = "Activity"  # the class of the things that happened (rp_provenance)
FIELD_NAME_SLOT = "slot"  # the one value of the ``field_name`` annotation
# The generator's ``GenerationAnnotation.FIELD_NAME``, which the library cannot import; a test pins it.
FIELD_NAME = "field_name"
TRUE_TEXT = "true"  # an annotation switched on, as written


def annotation_text(element: object, tag: Enum | str) -> str | None:
    """The value of the element's annotation ``tag`` (a member of a generated annotation enum, or its text) as written; None when it has none."""
    annotations = getattr(element, "annotations", None) or {}
    name = tag.value if isinstance(tag, Enum) else tag
    # a class read from the schema holds a dict, an induced slot a JsonObj
    found = (
        annotations.get(name) if isinstance(annotations, dict) else getattr(annotations, name, None)
    )
    return None if found is None else str(found.value)


def annotation(element: object, tag: RpAnnotation) -> str | None:
    """The lower-cased value of the element's annotation ``tag``; None when it has none."""
    text = annotation_text(element, tag)
    return None if text is None else text.lower()


def workflow_name_of(view: SchemaView, class_name: str) -> str | None:
    """The workflow the class follows: the first non-empty ``workflow`` annotation up its ``is_a`` chain, as written."""
    return next(
        (
            text
            for ancestor in view.class_ancestors(class_name, mixins=False)
            if (text := annotation_text(view.get_class(ancestor), RpAnnotation.WORKFLOW))
        ),
        None,
    )


def refuses_deletion(view: SchemaView, class_name: str) -> bool:
    """True when the class or an ``is_a`` ancestor says ``rp_on_referenced_delete: refuse``; mixins do not count (PD-2)."""
    return any(
        annotation(view.get_class(ancestor), RpAnnotation.RP_ON_REFERENCED_DELETE)
        == OnReferencedDelete.REFUSE.value
        for ancestor in view.class_ancestors(class_name, mixins=False)
    )


def flag(element: object, tag: RpAnnotation) -> bool:
    """True when the element's annotation ``tag`` is ``true``."""
    return annotation(element, tag) == TRUE_TEXT


def is_owned(slot: object) -> bool:
    return flag(slot, RpAnnotation.OWNED)


def json_name(slot: SlotDefinition) -> str:
    """The key of the slot in a JSON body: its alias, else its name, in snake case. The context uses it too."""
    return str(underscore(slot.alias or slot.name))


def graphql_name(element: ClassDefinition | SlotDefinition) -> str | None:
    """The name the model states for the class or slot in GraphQL, as written; None when it states none."""
    return annotation_text(element, RpAnnotation.RP_GRAPHQL_NAME)


def field_name(name: str) -> str:
    """The generated field of the slot ``name``: snake case, with ``_`` after a Python keyword (D-1)."""
    text = str(underscore(name))
    return f"{text}_" if keyword.iskeyword(text) else text


def is_python_name(alias: str | None) -> bool:
    """Whether the stock field name, which is the slot's alias when it has one, can stand as it is.

    The stock generator names a field after the alias and sets ``alias=`` only when the two differ;
    a dotted alias (``rp.step``) would become ``rp_step``. Such a slot is named after itself instead.
    """
    return alias is None or (alias.isidentifier() and not keyword.iskeyword(alias))


def slot_field(slot: SlotDefinition) -> str:
    """The field the generated model has for ``slot``: the one naming rule, which the generator follows (#713).

    The slot's alias when that is a Python name and the slot does not opt in with
    ``field_name: slot`` (D-52); else the slot's own name, by ``field_name``.
    """
    opted_in = annotation_text(slot, FIELD_NAME) == FIELD_NAME_SLOT
    if slot.alias and is_python_name(slot.alias) and not opted_in:
        return str(slot.alias)
    return field_name(slot.name)


def is_internal(slot: object) -> bool:
    return flag(slot, RpAnnotation.INTERNAL)


def is_client_written(slot: object) -> bool:
    """True for a slot a client may give a value: neither ``internal`` nor ``toolkit_filled`` (#933)."""
    return not (is_internal(slot) or flag(slot, RpAnnotation.TOOLKIT_FILLED))


def is_bookkeeping(slot: object) -> bool:
    """True for a slot the session writes about a graph, which closed shapes ignore."""
    return flag(slot, RpAnnotation.BOOKKEEPING)


def is_unlabelled(cls: object) -> bool:
    return flag(cls, RpAnnotation.RP_UNLABELLED)


def is_tenant_root(cls: ClassDefinition) -> bool:
    """The tenant's root object lives in the meta graph and needs no path (PD-8)."""
    return annotation(cls, RpAnnotation.GRAPH) == GraphKind.META.value
