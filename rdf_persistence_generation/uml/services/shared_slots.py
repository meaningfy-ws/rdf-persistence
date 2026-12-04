"""Shared slots (R-13, R-24, PD-16, D-8): one slot for each name, its home module and the class usages."""

from collections.abc import Mapping

from linkml_runtime.linkml_model import SlotDefinition

from rdf_persistence_generation.generated.rp_generation import UmlElement, UmlRule
from rdf_persistence_generation.uml.models.modules import ModulePath
from rdf_persistence_generation.uml.services.context import Context, path_of
from rdf_persistence_generation.uml.services.multiplicity import MAXIMUM, own_maximum
from rdf_persistence_generation.uml.services.shapes import (
    Usage,
    differing_fields,
    slot_of,
    usage_of,
)


class SharedSlots:
    """The slots of a run: each defined once, in a home module, with the ``slot_usage`` of each class."""

    def __init__(self) -> None:
        self.definitions: dict[str, SlotDefinition] = {}
        self.home: dict[str, str] = {}
        self.class_usage: dict[str, dict[str, SlotDefinition]] = {}
        self.toolkit_imports: dict[
            str, set[str]
        ] = {}  # class label -> toolkit modules its slots need


def _check_one_iri(ctx: Context, name: str, usages: list[Usage]) -> None:
    iris = sorted({usage.iri for usage in usages})
    if len(iris) > 1:
        ctx.findings.problem(UmlRule.CLASS_IRI, name, f"{iris[0]} and {iris[1]} both map to {name}")


def _check_role_ranges(ctx: Context, name: str, usages: list[Usage]) -> None:
    """A class draws one role to one class (D-10, DEC-7): two ranges on one holder are a problem."""
    ranges: dict[str, set[str]] = {}
    for usage in usages:
        ranges.setdefault(usage.holder.label, set()).add(usage.shape.range)
    for holder, drawn in sorted(ranges.items()):
        if len(drawn) > 1:
            first, second, *_ = sorted(drawn)
            ctx.findings.problem(
                UmlRule.ROLE_RANGES,
                f"{holder}.{name}",
                f"{holder}.{name} draws {name} to {first} and {second}: "
                "draw one association to an abstract parent of both",
            )


def choose_homes(
    used_in: Mapping[str, set[ModulePath]], reach: Mapping[ModulePath, set[ModulePath]]
) -> dict[str, ModulePath | None]:
    """The home module of each slot used in several modules (R-24, PD-16).

    It is the one every other using module reaches by imports; when several qualify, the first in path
    order; None when none does.
    """
    homes: dict[str, ModulePath | None] = {}
    for name, modules in used_in.items():
        if len(modules) > 1:
            fits = sorted(m for m in modules if all(m in reach[other] for other in modules - {m}))
            homes[name] = fits[0] if fits else None
    return homes


def shared_edges(
    by_name: Mapping[str, list[Usage]],
    used_in: Mapping[str, set[ModulePath]],
    homes: Mapping[str, ModulePath | None],
    by_label: Mapping[str, UmlElement],
) -> dict[ModulePath, set[ModulePath]]:
    """The imports a shared slot adds: each using module imports the home, which imports its range's module."""
    added: dict[ModulePath, set[ModulePath]] = {}
    for name, modules in used_in.items():
        home = homes.get(name)
        if home is None:
            continue
        for other in modules - {home}:
            added.setdefault(other, set()).add(home)
        first = min(
            by_name[name],
            key=lambda each: (path_of(each.holder), each.holder.label, each.order),
        )
        target = by_label.get(first.shape.range)
        if target is not None:
            added.setdefault(home, set()).add(path_of(target))
    return added


def _no_home(ctx: Context, name: str, modules: list[str]) -> None:
    ctx.findings.problem(
        UmlRule.SHARED_SLOT_ACROSS_PACKAGES,
        name,
        f"used in {', '.join(modules)} and no one of them is imported by the others",
    )


def _place_key(module_of: Mapping[int, str], usage: Usage) -> tuple[str, str, tuple[int, int, str]]:
    """Where a usage sits in PD-16 order: its module, its class, its place in the class."""
    return (module_of[usage.holder.uml_class.object_id], usage.holder.label, usage.order)


def _ancestor_bound(
    usage: Usage, held: Mapping[str, Usage], lineage: tuple[Mapping[int, str], Mapping[str, int]]
) -> tuple[str, int] | None:
    """The nearest ``is_a`` ancestor that draws the same slot with a finite maximum, and that maximum (D-8).

    The walk goes by label through every class, those with no attributes included, and stops on a cycle.
    """
    parent_of, ids_by_label = lineage
    label, seen = usage.holder.label, {usage.holder.label}
    while (label := parent_of.get(ids_by_label.get(label, -1), "")) and label not in seen:
        seen.add(label)
        ancestor = held.get(label)
        bound = own_maximum(ancestor.shape) if ancestor is not None else None
        if bound is not None:
            return label, bound
    return None


def _check_unbounded(
    ctx: Context,
    name: str,
    ordered: list[Usage],
    lineage: tuple[Mapping[int, str], Mapping[str, int]],
    differing: frozenset[str],
) -> None:
    """An unbounded role cannot redraw a bounded ``is_a`` ancestor's (D-8, DEC-5); only a differing maximum can."""
    if MAXIMUM not in differing:
        return
    held = {each.holder.label: each for each in ordered}
    for each in ordered:
        found = _ancestor_bound(each, held, lineage) if own_maximum(each.shape) is None else None
        if found is not None:
            ancestor, bound = found
            ctx.findings.problem(
                UmlRule.CARDINALITY_UNBOUNDED,
                f"{each.holder.label}.{name}",
                f"{ancestor}.{name} is bounded at {bound}, and an unbounded role cannot redraw a bounded one: "
                "bound the role or unbind the ancestor's",
            )


def share(
    ctx: Context,
    by_name: Mapping[str, list[Usage]],
    module_of: dict[int, str],
    homes: Mapping[str, str | None],
    lineage: tuple[Mapping[int, str], Mapping[str, int]],
) -> SharedSlots:
    """One slot for each name (R-13): the slot states what every usage agrees on, each class its own rest.

    ``homes`` names the module that defines each slot used in several modules (``choose_homes``);
    ``lineage`` is ``parent_of`` (object id to parent label) and the object id of each class label.
    """
    shared = SharedSlots()
    for name in sorted(by_name):
        ordered = sorted(by_name[name], key=lambda each: _place_key(module_of, each))
        _check_one_iri(ctx, name, ordered)
        _check_role_ranges(ctx, name, ordered)
        modules = sorted({module_of[u.holder.uml_class.object_id] for u in ordered})
        if len(modules) > 1 and homes.get(name) is None:
            _no_home(ctx, name, modules)
        first = ordered[0]
        shapes = [each.shape for each in ordered]
        differing = differing_fields(shapes)
        slot = slot_of(first.identity, shapes, differing)
        _check_unbounded(ctx, name, ordered, lineage, differing)
        shared.definitions[name] = slot
        shared.home[name] = homes.get(name) or module_of[first.holder.uml_class.object_id]
        for each in ordered:
            narrowed = usage_of(name, each.shape, differing, slot)
            if narrowed is not None:
                shared.class_usage.setdefault(each.holder.label, {})[name] = narrowed
    return shared
