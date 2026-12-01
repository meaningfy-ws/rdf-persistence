"""Member roles (#241, #260, #274): the ``dct:hasPart`` usages that name a reference collection's member class."""

from collections.abc import Mapping
from typing import Final

from linkml_runtime.linkml_model import ClassDefinition, SlotDefinition

from rdf_persistence_generation.generated.rp_generation import UmlRule
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.shapes import Usage
from rdf_persistence_generation.uml.services.shared_slots import SharedSlots

HAS_PART: Final = "has_part"  # the toolkit slot of a collection's members (dcterms:hasPart)
MEMBER_CLASS: Final = "member_class"  # the toolkit slot a reference collection's member role fixes


def toolkit_names(ctx: Context, definition: ClassDefinition) -> list[str]:
    """The toolkit classes a class is built on: its ``is_a`` and mixins that the toolkit defines."""
    named = [definition.is_a, *definition.mixins]
    return [name for name in named if name and ctx.toolkit.class_by_name(name)]


def _is_collection(
    ctx: Context, definition: ClassDefinition, by_name: Mapping[str, ClassDefinition]
) -> bool:
    """Whether a toolkit class the class is built on, itself or through a domain ``is_a``, has ``member_class``.

    The toolkit's metamodel says which classes are reference collections, never a name here.
    """
    seen: set[str] = set()
    current: ClassDefinition | None = definition
    while current is not None and current.name not in seen:
        if ctx.toolkit.inherits(toolkit_names(ctx, current), MEMBER_CLASS):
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


def member_roles(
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
        _check_narrows(ctx, label, parent, targets, by_name)
        if by_name[parent].abstract:
            narrowed.add(parent)
    return [each for each in members if each.holder.label not in narrowed]


def _check_narrows(
    ctx: Context,
    label: str,
    parent: str,
    targets: Mapping[str, str],
    by_name: Mapping[str, ClassDefinition],
) -> None:
    """Report a subclass whose member class does not descend from its parent's."""
    if targets[parent] not in _lineage(targets[label], by_name):
        ctx.findings.problem(
            UmlRule.TOOLKIT_SLOT,
            label,
            f"dct:hasPart role to {targets[label]} does not narrow {parent}'s member class "
            f"{targets[parent]}: a subclass's member class descends from its parent's",
        )


def fix_member_classes(ctx: Context, members: list[Usage], shared: SharedSlots) -> None:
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
