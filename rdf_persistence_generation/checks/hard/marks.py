from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    SlotDefinition,
)
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import (
    RpAnnotation,
)
from rdf_persistence.schema.services.schema_annotations import flag
from rdf_persistence.schema.services.schema_families import family_listable_slots
from rdf_persistence.schema.services.schema_slots import holds_lang_string, holds_text, label_slots
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem

# The keys of a summary the toolkit writes itself (D-7); a slot of any of these names cannot be one.
SUMMARY_KEYS = frozenset({"iri", "type", "rp_path", "id", "label"})


LABEL = "label"  # the key of a summary that holds a label slot's value


def _summary_reason(
    slot: SlotDefinition, listable: dict[str, SlotDefinition], labels: set[str]
) -> str | None:
    """Why ``slot`` cannot be a summary slot of a class whose listing takes ``listable``; None when it can (D-5)."""
    name = underscore(slot.name)
    if name in SUMMARY_KEYS and not (name == LABEL and name in labels):
        return f"{name!r} is a key of a summary: rename the slot"
    if name not in listable:
        return f"{name!r} is not a slot the listing takes (the identifier, an owned part, an internal or a bookkeeping slot)"
    return None


def _lookup_reason(
    view: SchemaView, slot: SlotDefinition, listable: dict[str, SlotDefinition]
) -> str | None:
    """Why ``slot`` cannot be a lookup slot of a class whose listing takes ``listable``; None when it can (D-5)."""
    name = underscore(slot.name)
    if slot.identifier:
        return f"{name!r} is the identifier, which a lookup always matches exactly"
    if name not in listable:
        return f"{name!r} is not a slot the listing takes (an owned part, an internal or a bookkeeping slot)"
    if not (holds_text(view, slot) or holds_lang_string(view, slot)):
        return f"{name!r} is neither text nor a language string"
    return None


def _search_reason(
    view: SchemaView, slot: SlotDefinition, listable: dict[str, SlotDefinition]
) -> str | None:
    """Why ``slot`` cannot be a search slot: the lookup's reasons, the identifier's worded for search (DEC-4)."""
    if slot.identifier:
        return f"{underscore(slot.name)!r} is the identifier, which is never a search slot"
    return _lookup_reason(view, slot, listable)


def mark_problems(view: SchemaView, cls: ClassDefinition) -> Iterator[CheckProblem]:
    """D-5: the slots ``cls`` marks ``rp_summary`` or ``rp_lookup`` are ones a summary or a lookup can carry."""
    listable = family_listable_slots(view, cls)
    labels = {underscore(slot.name) for slot in label_slots(view, cls)}
    for slot in view.class_induced_slots(cls.name):
        for tag, reason in (
            (RpAnnotation.RP_SUMMARY, _summary_reason(slot, listable, labels)),
            (RpAnnotation.RP_LOOKUP, _lookup_reason(view, slot, listable)),
            (RpAnnotation.RP_SEARCH, _search_reason(view, slot, listable)),
        ):
            if flag(slot, tag) and reason:
                yield rule_problem(HardRule.ANNOTATION, cls.name, f"{tag.value}: slot {reason}")
