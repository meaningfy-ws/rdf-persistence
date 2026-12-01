"""Toolkit slots (R-15, PD-18, PD-21, PD-26): the usages that stand for a slot the toolkit already defines."""

from linkml_runtime.linkml_model import ClassDefinition, SlotDefinition

from rdf_persistence_generation.generated.rp_generation import ReportKind
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.member_roles import (
    fix_member_classes,
    member_roles,
    toolkit_names,
)
from rdf_persistence_generation.uml.services.multiplicity import MANY
from rdf_persistence_generation.uml.services.shapes import Usage
from rdf_persistence_generation.uml.services.shared_slots import SharedSlots


def split_toolkit(ctx: Context, usages: list[Usage]) -> tuple[list[Usage], list[Usage]]:
    """The usages whose IRI is a toolkit slot's ``slot_uri`` (R-15), and the others (PD-18).

    ``id`` is not found by IRI (it is the identifier), so ``dct:identifier`` stays a new slot (R-22).
    """
    known: list[Usage] = []
    others: list[Usage] = []
    for each in usages:
        (known if ctx.toolkit.slot_by_uri(each.iri) is not None else others).append(each)
    return known, others


def name_slots(
    ctx: Context, generated: list[Usage], toolkit: list[Usage]
) -> dict[int, dict[str, str]]:
    """The slot each name a modeller wrote stands for, for each class by id (PD-21); ``convert`` stores it.

    A slot is known by its slot name and by its UML name; a usage that reuses a toolkit slot stands for
    the toolkit's slot.
    """
    aliases: dict[int, dict[str, str]] = {}
    for usage in generated:
        _alias(aliases, usage, usage.name)
    for usage in toolkit:
        found = ctx.toolkit.slot_by_uri(usage.iri)
        if found is not None:
            _alias(aliases, usage, str(found.name))
    return aliases


def _alias(aliases: dict[int, dict[str, str]], usage: Usage, slot: str) -> None:
    held = aliases.setdefault(usage.holder.uml_class.object_id, {})
    held[slot] = held[usage.name] = slot
    if usage.written.name:
        held[usage.written.name] = slot


def _cardinality_text(shape: SlotDefinition) -> str:
    lower = shape.minimum_cardinality or int(bool(shape.required))
    upper = shape.maximum_cardinality or (MANY if shape.multivalued else 1)
    return f"{lower}..{upper}"


def _kept(
    ctx: Context, element: str, slot: SlotDefinition, shape: SlotDefinition, member: bool
) -> None:
    """Report each way the UML shape differs from the toolkit slot, which is kept (PD-18).

    A ``member`` role's range is carried, as the member class, so it is not reported (#241).
    """
    name = str(slot.name)
    differences = {"multivalued": (bool(shape.multivalued), bool(slot.multivalued))}
    if not member:
        differences["range"] = (shape.range, slot.range)
    for what, (uml, toolkit) in differences.items():
        if toolkit is not None and uml != toolkit:
            ctx.findings.note(
                ReportKind.TOOLKIT_SLOT_KEPT,
                element,
                f"the toolkit's {name} is kept; {what} {str(uml).lower()} is not carried",
            )


def _use_toolkit_slot(
    ctx: Context,
    usage: Usage,
    definition: ClassDefinition,
    shared: SharedSlots,
    slot_names: dict[int, list[str]],
) -> bool:
    """Use the toolkit slot for the usage; False when the toolkit fills it, so nothing is carried."""
    slot = ctx.toolkit.toolkit_slot(usage.iri)
    name, label, shape = str(slot.name), usage.holder.label, usage.shape
    if ctx.toolkit.is_filled(name):
        text = f"the toolkit fills {name}; [{_cardinality_text(shape)}] is not carried"
        ctx.findings.note(ReportKind.TOOLKIT_FILLED, f"{label}.{name}", text)
        return False
    sources = toolkit_names(ctx, definition)
    held = slot_names.setdefault(usage.holder.uml_class.object_id, [])
    if not ctx.toolkit.inherits(sources, name) and name not in held:
        held.append(name)
        shared.toolkit_imports.setdefault(label, set()).add(ctx.toolkit.module_of_slot(name))
    if shape.required and not ctx.toolkit.required_on(sources, name):
        shared.class_usage.setdefault(label, {})[name] = SlotDefinition(name=name, required=True)
    return True


def use_toolkit_slots(
    ctx: Context,
    usages: list[Usage],
    classes: dict[int, ClassDefinition],
    shared: SharedSlots,
    slot_names: dict[int, list[str]],
) -> None:
    """Give each class the toolkit slots its usages stand for (R-15, PD-18, PD-26).

    The toolkit slot is not defined again: the class lists it unless a toolkit class it is built on brings it,
    its module is imported, and a ``slot_usage`` states ``required`` only where the toolkit's is not. A
    toolkit-filled slot is dropped and reported. A reference collection's member role fixes its
    ``member_class`` (``member_roles``).
    """
    members = member_roles(ctx, usages, classes)
    for usage in sorted(usages, key=lambda each: (each.holder.label, each.order)):
        definition = classes[usage.holder.uml_class.object_id]
        if _use_toolkit_slot(ctx, usage, definition, shared, slot_names):
            slot = ctx.toolkit.toolkit_slot(usage.iri)
            _kept(ctx, f"{usage.holder.label}.{slot.name}", slot, usage.shape, id(usage) in members)
    fix_member_classes(ctx, [each for each in usages if id(each) in members], shared)
