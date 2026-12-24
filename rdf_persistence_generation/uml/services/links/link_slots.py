"""Slots of associations and dependencies, and what the composition tree owns (R-6, R-8, R-11, R-12; PD-3, PD-8, PD-9, PD-13, PD-15).

An association gives a slot at each end that has a role; a dependency gives one, on its source, ranged
by the enumeration it points at. A slot is owned only when the composition tree names its end
(``UmlAggregates.owned_ends``); the end of an «own graph» composition ranges over ``uri`` and carries
``rp_loaded_graph`` (``loaded_graph_ends``). A composite association is refused (PD-3). An «own graph»
composition to a generated part makes the part a dependent root: the role on the whole's end is its
pointer (required for ``1``, optional for ``0..1``, single, over the whole; its name goes to ``LinkSlots.pointers``), the role on the
part's end is left out with a report line (PD-13).
"""

from linkml_runtime.linkml_model import SlotDefinition

from rdf_persistence_generation.generated.rp_generation import (
    LeftOutReason,
    ReportKind,
    UmlAggregates,
    UmlElement,
    UmlLink,
    UmlLinkEnd,
    UmlLinkKind,
    UmlModel,
    UmlName,
    UmlRule,
)
from rdf_persistence_generation.uml.models.definitions import description_of
from rdf_persistence_generation.uml.models.naming import local_of, resolve_name
from rdf_persistence_generation.uml.services.context import PREFIXES_FILE, Context, literals_of
from rdf_persistence_generation.uml.services.links.dependent_parts import (
    dependent_parts,
    is_part_end,
    is_whole_end,
    name_of,
    note_part_end,
    pointer_bounds,
    record_pointer,
    refuse_toolkit_pointer,
)
from rdf_persistence_generation.uml.services.links.refusals import dependency_target_ok, refused
from rdf_persistence_generation.uml.services.multiplicity import UNSPECIFIED, check_bounds
from rdf_persistence_generation.uml.services.shapes import (
    FROM_LINK,
    LOADED_GRAPH,
    OWNED,
    URI,
    Usage,
    shape_of,
    slot_identity,
)

Marks = dict[
    tuple[int, int], tuple[str, ...]
]  # (connector, holder) -> the annotations its slot carries


def _marks(aggregates: UmlAggregates) -> Marks:
    """The ends the tree owns and those of an «own graph» composition, each with its annotation (PD-9)."""
    marks: Marks = {(end.link_id, end.holder_id): (OWNED,) for end in aggregates.owned_ends or []}
    for end in aggregates.loaded_graph_ends or []:
        marks[(end.link_id, end.holder_id)] = (LOADED_GRAPH,)
    return marks


def _range_of(ctx: Context, end: UmlLinkEnd, holder: UmlElement, slot: str) -> str | None:
    """The range a slot has; None when the target is in an excluded package and the slot is not made."""
    target = ctx.classified.elements.get(end.other_id)
    if target is not None:
        return URI if target.is_enum and not literals_of(target) else target.label
    why = ctx.classified.left_out.get(end.other_id)
    if why == LeftOutReason.NOT_GENERATED:
        return URI
    if why == LeftOutReason.EXCLUDED:
        element = f"{holder.label}.{slot} -> {name_of(ctx, end.other_id)}"
        ctx.findings.note(
            ReportKind.EXCLUDED_LINK, element, "the target is in an excluded package, so no slot"
        )
        return None
    if why == LeftOutReason.OUTSIDE:
        ctx.findings.note(
            ReportKind.OUTSIDE_LINK,
            f"{holder.label}.{slot}",
            "the target is outside the converted subtree, a URI",
        )
        return URI
    name_of(ctx, end.other_id)  # a class the model lists but refused has its own problem
    return None


def _enum_holder(ctx: Context, holder: UmlElement, element: str) -> bool:
    """Whether an enumeration holds the slot, which no rule maps: a problem naming the slot."""
    if holder.is_enum:
        ctx.findings.no_rule(element, "a slot held by an enumeration")
    return bool(holder.is_enum)


def _end_name(ctx: Context, end: UmlLinkEnd, holder: UmlElement | None) -> UmlName | None:
    """The resolved role of an end whose holder is generated; None for an end with no role.

    A holder that is not generated may be a drawn toolkit class: its role is reported (D-10).
    """
    if holder is None:
        _report_toolkit_link(ctx, end)
        return None
    if not end.end_role:
        return None
    return ctx.resolve(end.end_role, name_of(ctx, end.holder_id))


def _report_toolkit_link(ctx: Context, end: UmlLinkEnd) -> None:
    """A role drawn on a toolkit class is not generated: one report line, no problem (D-10)."""
    toolkit_class = ctx.classified.drawn_toolkit.get(end.holder_id)
    if toolkit_class is None or not end.end_role:
        return
    resolved = resolve_name(
        end.end_role,
        name_of(ctx, end.holder_id),
        ctx.prefixes,
        ctx.metamodel_prefixes,
        PREFIXES_FILE,
    )
    if isinstance(resolved, UmlName):
        role = resolved.name
        found = ctx.toolkit.slot_by_uri(resolved.iri) if resolved.iri else None
    else:  # an unknown prefix: the problem is dropped, the role is the text after it
        role, found = local_of(end.end_role), None
    ctx.findings.note(
        ReportKind.TOOLKIT_LINK_NOT_GENERATED,
        f"{toolkit_class}.{role}",
        f"matches {found.name if found is not None else 'none'}",
    )


def _end_bounds(
    ctx: Context, element: str, end: UmlLinkEnd, pointer: bool
) -> SlotDefinition | None:
    """The bounds of an end's slot; a dependent part's pointer must also be ``1`` or ``0..1`` (PD-13)."""
    text = _card_text(ctx, element, end.end_card)
    bounds = check_bounds(ctx, element, text)
    return pointer_bounds(ctx, element, bounds, text) if pointer else bounds


def _end_usage(  # noqa: PLR0913 -- PD-7's explicit data flow: the pairs read and the pointers written
    ctx: Context,
    link: UmlLink,
    end: UmlLinkEnd,
    marks: Marks,
    pairs: dict[int, int],
    pointers: dict[int, str],
) -> Usage | None:
    holder = ctx.classified.elements.get(end.holder_id)
    name = _end_name(ctx, end, holder)
    if holder is None or name is None:
        return None
    element = f"{holder.label}.{name.name}"
    identities = slot_identity(ctx, name, element)
    if identities is None:
        return None
    slot = str(identities[0].name)
    element = f"{holder.label}.{slot}"
    if _enum_holder(ctx, holder, element):
        return None
    if is_part_end(end, pairs):
        note_part_end(ctx, holder, slot)
        return None
    pointer = is_whole_end(end, pairs)
    if pointer:
        refuse_toolkit_pointer(ctx, element, str(identities[1].iri))
        record_pointer(ctx, pointers, end, holder, slot)
    bounds = _end_bounds(ctx, element, end, pointer)
    marked = marks.get((link.connector_id, end.holder_id), ())
    target_range = URI if LOADED_GRAPH in marked else _range_of(ctx, end, holder, slot)
    if bounds is None or target_range is None:
        return None
    shape = shape_of(slot, (target_range, description_of(link.note)), bounds, marked=marked)
    return Usage(holder, identities, (FROM_LINK, 0, slot), shape)


def _card_text(ctx: Context, element: str, card: str | None) -> str:
    if card is None or not card.strip():
        ctx.findings.note(ReportKind.UNSPECIFIED_MULTIPLICITY, element, f"read as {UNSPECIFIED}")
        return UNSPECIFIED
    return card


def _ends(link: UmlLink) -> list[UmlLinkEnd]:
    forward = UmlLinkEnd(
        holder_id=link.source_id,
        other_id=link.target_id,
        end_role=link.target_role,
        end_card=link.target_card,
    )
    if link.link_kind == UmlLinkKind.DEPENDENCY:
        return [forward]
    backward = UmlLinkEnd(
        holder_id=link.target_id,
        other_id=link.source_id,
        end_role=link.source_role,
        end_card=link.source_card,
    )
    return [forward, backward]


class LinkSlots:
    """What the links make: the slots, and the pointer slot of each dependent part (PD-7, D-15)."""

    __slots__ = ("pointers", "usages")

    def __init__(self, usages: list[Usage], pointers: dict[int, str]) -> None:
        self.usages: list[Usage] = usages
        self.pointers: dict[int, str] = (
            pointers  # a dependent root's id -> its pointer slot (PD-13)
        )


def link_usages(ctx: Context, model: UmlModel, aggregates: UmlAggregates) -> LinkSlots:
    """The slots of every association and dependency, in connector order; the tree says which are owned."""
    marks = _marks(aggregates)
    pairs = dependent_parts(ctx, aggregates)
    pointers: dict[int, str] = {}
    usages: list[Usage] = []
    for link in sorted(model.uml_links or [], key=lambda each: each.connector_id):
        if link.link_kind == UmlLinkKind.GENERALISATION or refused(ctx, link):
            continue
        if link.link_kind == UmlLinkKind.DEPENDENCY and not dependency_target_ok(ctx, link):
            continue
        made = (_end_usage(ctx, link, end, marks, pairs, pointers) for end in _ends(link))
        usages.extend(usage for usage in made if usage is not None)
    _check_pointers_found(ctx, pairs, pointers)
    return LinkSlots(usages, pointers)


def _check_pointers_found(ctx: Context, pairs: dict[int, int], pointers: dict[int, str]) -> None:
    """A dependent part with no role on the whole's end is a problem naming the pair (PD-13)."""
    for part, whole in sorted(pairs.items()):
        if part not in pointers:
            ctx.findings.problem(
                UmlRule.BOUNDARY_OWNED,
                f"{name_of(ctx, whole)} -> {name_of(ctx, part)}",
                f"an «own graph» part needs a role on the whole's end, "
                f"a pointer to {name_of(ctx, whole)}",
            )
