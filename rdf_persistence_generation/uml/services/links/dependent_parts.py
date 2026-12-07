"""The dependent parts of «own graph» compositions and the ends that point at them (PD-13, PD-7)."""

from linkml_runtime.linkml_model import SlotDefinition

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    UmlAggregates,
    UmlElement,
    UmlLinkEnd,
    UmlRule,
)
from rdf_persistence_generation.uml.services.context import Context


def name_of(ctx: Context, element_id: int) -> str:
    """The local name of a link's end; an end the model lists nowhere is an internal error (D-17).

    Raises:
        LookupError: The end is in neither ``uml_classes`` nor ``uml_outside_classes``.
    """
    element = ctx.classified.elements.get(element_id)
    if element is not None:
        return element.label
    if element_id not in ctx.classified.class_names:
        raise LookupError(
            f"link end {element_id} is in neither uml_classes nor uml_outside_classes"
        )
    return ctx.classified.class_names[element_id]


def dependent_parts(ctx: Context, aggregates: UmlAggregates) -> dict[int, int]:
    """The generated classes in an «own graph» composition, each with the class that is its whole (PD-13).

    A part has exactly one pointer (DEC-1): a part under two wholes is a problem naming it and both.
    """
    wholes: dict[int, int] = {}
    for row in aggregates.part_of or []:
        if not (row.own_graph and row.part_id in ctx.classified.elements):
            continue
        first = wholes.setdefault(row.part_id, row.whole_id)
        if first != row.whole_id:
            ctx.findings.problem(
                UmlRule.BOUNDARY_OWNED,
                name_of(ctx, row.part_id),
                f"an «own graph» part of two wholes ({name_of(ctx, first)}, "
                f"{name_of(ctx, row.whole_id)}); it has one whole and one pointer",
            )
    return wholes


def tree_parts(ctx: Context, aggregates: UmlAggregates) -> set[int]:
    """The classes that are a part of a whole's tree; a dependent root is a root of its own (PD-13)."""
    dependent = dependent_parts(ctx, aggregates)
    return {row.part_id for row in aggregates.part_of or [] if row.part_id not in dependent}


def pointer_bounds(
    ctx: Context, element: str, bounds: SlotDefinition | None, text: str
) -> SlotDefinition | None:
    """The bounds of a dependent part's pointer: ``1`` only, else a problem naming the slot (PD-13)."""
    if bounds is not None and bounds.required and not bounds.multivalued:
        return bounds
    if bounds is not None:
        ctx.findings.problem(
            UmlRule.BOUNDARY_OWNED,
            element,
            f"the pointer to the whole of an «own graph» part has multiplicity 1, not {text}",
        )
    return None


def is_whole_end(end: UmlLinkEnd, pairs: dict[int, int]) -> bool:
    """Whether the end is a dependent part's pointer: the part holds it, over its whole (PD-13)."""
    return pairs.get(end.holder_id) == end.other_id


def is_part_end(end: UmlLinkEnd, pairs: dict[int, int]) -> bool:
    """Whether the end is the role a dependent part's whole would hold, left out (PD-13)."""
    return pairs.get(end.other_id) == end.holder_id


def record_pointer(
    ctx: Context, pointers: dict[int, str], end: UmlLinkEnd, holder: UmlElement, slot: str
) -> None:
    """Record the pointer slot of a dependent part; a second one is a problem and the last wins."""
    if end.holder_id in pointers:
        ctx.findings.problem(
            UmlRule.BOUNDARY_OWNED,
            f"{holder.label} -> {name_of(ctx, end.other_id)}",
            f"two roles on the whole's end ({pointers[end.holder_id]}, {slot}); "
            "an «own graph» part has one pointer to its whole",
        )
    pointers[end.holder_id] = slot


def refuse_toolkit_pointer(ctx: Context, element: str, iri: str) -> None:
    """A problem when the pointer's IRI is a toolkit slot's: that slot is kept, so the part has no pointer (PD-13)."""
    found = ctx.toolkit.slot_by_uri(iri)
    if found is not None:
        ctx.findings.problem(
            UmlRule.BOUNDARY_OWNED,
            element,
            f"the pointer to the whole of an «own graph» part has the IRI of the toolkit's "
            f"{found.name}, which is kept and not a slot of the part; give the pointer its own IRI",
        )


def note_part_end(ctx: Context, holder: UmlElement, slot: str) -> None:
    """The role on the part's end, a slot of the whole, is not converted: the whole lists no parts (PD-13)."""
    ctx.findings.note(
        ReportKind.COMPOSITION_NAMED,
        f"{holder.label}.{slot}",
        "a role on the part's end is not converted: the whole lists no parts of its own graph",
    )
