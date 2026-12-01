"""Toolkit slots (R-15, PD-18, PD-21, PD-26): the usages that stand for a slot the toolkit already defines."""

from collections.abc import Mapping
from typing import Final

from linkml_runtime.linkml_model import ClassDefinition, SlotDefinition

from rdf_persistence_generation.generated.rp_generation import ReportKind, UmlRule
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.multiplicity import MANY
from rdf_persistence_generation.uml.services.shapes import Usage
from rdf_persistence_generation.uml.services.shared_slots import SharedSlots

HAS_PART: Final = "has_part"  # the toolkit slot of a collection's members (dcterms:hasPart)
MEMBER_CLASS: Final = "member_class"  # the toolkit slot a reference collection's member role fixes


def split_toolkit(ctx: Context, usages: list[Usage]) -> tuple[list[Usage], list[Usage]]:
    """The usages whose IRI is a toolkit slot's ``slot_uri`` (R-15), and the others (PD-18).

    ``id`` is not found by IRI (it is the identifier), so ``dct:identifier`` stays a new slot (R-22).
    """
    known = [each for each in usages if ctx.toolkit.slot_by_uri(each.iri) is not None]
    return known, [each for each in usages if each not in known]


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


def _toolkit_names(ctx: Context, definition: ClassDefinition) -> list[str]:
    """The toolkit classes a class is built on: its ``is_a`` and mixins that the toolkit defines."""
    named = [definition.is_a, *definition.mixins]
    return [name for name in named if name and ctx.toolkit.class_by_name(name)]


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
    sources = _toolkit_names(ctx, definition)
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
    ``member_class`` (``_member_roles``).
    """
    members = _member_roles(ctx, usages, classes)
    for usage in sorted(usages, key=lambda each: (each.holder.label, each.order)):
        definition = classes[usage.holder.uml_class.object_id]
        if _use_toolkit_slot(ctx, usage, definition, shared, slot_names):
            slot = ctx.toolkit.toolkit_slot(usage.iri)
            _kept(ctx, f"{usage.holder.label}.{slot.name}", slot, usage.shape, id(usage) in members)
    _fix_member_classes(ctx, [each for each in usages if id(each) in members], shared)


def _is_collection(
    ctx: Context, definition: ClassDefinition, by_name: Mapping[str, ClassDefinition]
) -> bool:
    """Whether a toolkit class the class is built on, itself or through a domain ``is_a``, has ``member_class``.

    The toolkit's metamodel says which classes are reference collections, never a name here.
    """
    seen: set[str] = set()
    current: ClassDefinition | None = definition
    while current is not None and current.name not in seen:
        if ctx.toolkit.inherits(_toolkit_names(ctx, current), MEMBER_CLASS):
            return True
        seen.add(str(current.name))
        current = by_name.get(current.is_a) if current.is_a else None
    return False


def _is_member_candidate(
    ctx: Context,
    usage: Usage,
    classes: Mapping[int, ClassDefinition],
    by_name: Mapping[str, ClassDefinition],
) -> bool:
    slot = ctx.toolkit.slot_by_uri(usage.iri)
    target = usage.shape.range
    return (
        slot is not None
        and slot.name == HAS_PART
        and target in by_name
        and _is_collection(ctx, classes[usage.holder.uml_class.object_id], by_name)
    )


def _member_roles(
    ctx: Context, usages: list[Usage], classes: Mapping[int, ClassDefinition]
) -> set[int]:
    """The ids of the ``dct:hasPart`` usages that name a collection's member class (#241, #260).

    The holder is a reference collection and the range a converted class. The roles to a class other
    than the holder are the member candidates. A lone role to the holder's own class is the member
    role too (DEC-2), unless another collection in the holder's ``is_a`` lineage has a member role
    (OPEN-6): then it is nesting and stays the toolkit's ``has_part``. A self-role beside a role to
    another class is nesting.
    """
    by_name = {str(each.name): each for each in classes.values()}
    members: list[Usage] = []
    selves: list[Usage] = []
    for usage in usages:
        target = usage.shape.range
        if _is_member_candidate(ctx, usage, classes, by_name):
            (selves if target == usage.holder.label else members).append(usage)
    members += _lone_self_roles(selves, {each.holder.label for each in members}, by_name)
    return {id(each) for each in _without_narrowed_parents(ctx, members, by_name)}


def _lone_self_roles(
    selves: list[Usage], holders: set[str], by_name: Mapping[str, ClassDefinition]
) -> list[Usage]:
    """The self-roles whose holder shares no ``is_a`` lineage with a holder of a member role (OPEN-6)."""
    return [
        usage
        for usage in selves
        if not any(
            other in _lineage(usage.holder.label, by_name)
            or usage.holder.label in _lineage(other, by_name)
            for other in holders
        )
    ]


def _lineage(name: str, by_name: Mapping[str, ClassDefinition]) -> list[str]:
    """The class and its domain ``is_a`` ancestors, nearest first."""
    found: list[str] = []
    current: str | None = name
    while current is not None and current in by_name and current not in found:
        found.append(current)
        current = by_name[current].is_a
    return found


def _without_narrowed_parents(
    ctx: Context, members: list[Usage], by_name: Mapping[str, ClassDefinition]
) -> list[Usage]:
    """Drop the member role of an abstract collection whose subclass draws its own (#274).

    Both fixing ``member_class`` contradict each other, so the parent's role stays the toolkit's
    ``has_part`` and each subclass fixes its own. A subclass's member class that does not descend
    from its parent's is a problem naming both.
    """
    targets = {each.holder.label: str(each.shape.range) for each in members}
    narrowed: set[str] = set()
    for label in sorted(targets):
        parent = next((each for each in _lineage(label, by_name)[1:] if each in targets), None)
        if parent is None:
            continue
        if targets[parent] not in _lineage(targets[label], by_name):
            ctx.findings.problem(
                UmlRule.TOOLKIT_SLOT,
                label,
                f"dct:hasPart role to {targets[label]} does not narrow {parent}'s member class "
                f"{targets[parent]}: a subclass's member class descends from its parent's",
            )
        if by_name[parent].abstract:
            narrowed.add(parent)
    return [each for each in members if each.holder.label not in narrowed]


def _fix_member_classes(ctx: Context, members: list[Usage], shared: SharedSlots) -> None:
    """Fix each collection's ``member_class`` to its member role's class; two classes are a problem."""
    by_holder: dict[str, set[str]] = {}
    for usage in members:
        by_holder.setdefault(usage.holder.label, set()).add(str(usage.shape.range))
    for label, targets in sorted(by_holder.items()):
        if len(targets) > 1:
            ctx.findings.problem(
                UmlRule.TOOLKIT_SLOT,
                label,
                f"dct:hasPart roles to {' and '.join(sorted(targets))}: "
                "a reference collection has one member class",
            )
            continue
        shared.class_usage.setdefault(label, {})[MEMBER_CLASS] = SlotDefinition(
            name=MEMBER_CLASS, equals_string=targets.pop()
        )
