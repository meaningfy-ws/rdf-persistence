"""The generalisations: each class's domain parent and the abstract roots (R-23, R-28; PD-9, PD-30 of `uml-to-linkml`)."""

from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import UmlElement, UmlLinkKind, UmlModel
from rdf_persistence_generation.uml.services.context import Context


def parents(ctx: Context, model: UmlModel) -> tuple[dict[int, str], dict[int, list[str]]]:
    """The domain parent of each class (PD-9, PD-30 of `uml-to-linkml`); others are problems.

    A generalisation to a drawn toolkit class is returned second, as the class's drawn parents for the
    mixins (R-28); ``convert`` stores it in ``ctx.drawn_parents``.
    """
    found, drawn_parents = _read_generalisations(ctx, model)
    parent_of = {
        child: name
        for child, targets in found.items()
        if (name := _one_parent(ctx, ctx.classified.elements[child], targets)) is not None
    }
    return parent_of, drawn_parents


def _read_generalisations(
    ctx: Context, model: UmlModel
) -> tuple[dict[int, list[int]], dict[int, list[str]]]:
    """The target classes of each child's generalisations, and its drawn toolkit parents; enum children are problems."""
    found: dict[int, list[int]] = {}
    drawn_parents: dict[int, list[str]] = {}
    for each in sorted(model.uml_links or [], key=lambda link: link.connector_id):
        if (
            each.link_kind != UmlLinkKind.GENERALISATION
            or each.source_id not in ctx.classified.elements
        ):
            continue
        child = ctx.classified.elements[each.source_id]
        if child.is_enum:
            ctx.findings.no_rule(child.label, "generalisation from an enumeration")
        elif each.target_id in ctx.classified.drawn_toolkit:
            drawn_parents.setdefault(each.source_id, []).append(
                ctx.classified.drawn_toolkit[each.target_id]
            )
        else:
            found.setdefault(each.source_id, []).append(each.target_id)
    return found, drawn_parents


def _concrete_below(
    label: str, children: dict[str, list[UmlElement]], seen: set[str]
) -> list[UmlElement]:
    """The concrete classes that descend from ``label`` through any number of abstract ones."""
    found: list[UmlElement] = []
    for child in children.get(label, []):
        if child.label in seen:
            continue
        seen.add(child.label)
        found += _concrete_below(child.label, children, seen) if child.is_abstract else [child]
    return found


def abstract_roots(ctx: Context, ranges: set[str], parent_of: Mapping[int, str]) -> dict[int, bool]:
    """Whether each abstract class that is not a root is an abstract root (R-23, PD-19 of `uml-to-linkml`), by class id.

    An abstract class is one when it is the range of a generated slot (``ranges``), has concrete descendants
    and all of them are «root». A class not decided here is not in the result; ``convert`` sets the flag of
    those in it.
    """
    decided: dict[int, bool] = {}
    children = _children_by_parent(ctx, parent_of)
    for element in ctx.classified.elements.values():
        if element.is_enum or not element.is_abstract or element.is_root:
            continue
        below = _concrete_below(element.label, children, {element.label})
        decided[element.uml_class.object_id] = (
            element.label in ranges and bool(below) and all(each.is_root for each in below)
        )
    return decided


def _children_by_parent(ctx: Context, parent_of: Mapping[int, str]) -> dict[str, list[UmlElement]]:
    children: dict[str, list[UmlElement]] = {}
    for element in ctx.classified.elements.values():
        parent = parent_of.get(element.uml_class.object_id)
        if parent is not None:
            children.setdefault(parent, []).append(element)
    return children


def _parent_label(ctx: Context, target: int) -> str | None:
    element = ctx.classified.elements.get(target)
    return element.label if element is not None and not element.is_enum else None


def _one_parent(ctx: Context, child: UmlElement, targets: list[int]) -> str | None:
    labels = [_parent_label(ctx, target) for target in targets]
    if len(targets) > 1:
        ctx.findings.no_rule(child.label, "two or more parent classes")
    elif labels[0] is None:
        ctx.findings.no_rule(child.label, "generalisation to a class that is not converted")
    else:
        return labels[0]
    return None
