"""The convention lines of a model besides ``no-note`` (PD-13, PD-15, PD-19).

A convention line is no problem: a normal run writes with it and ``--check`` fails on it.
``convention_lines`` takes records (and ``Usage``) and returns report lines; it reads or fills no
``Context`` (pinned by ``test_uml_pass_signatures``). It holds the diagrams and boundaries (from
``drawings``), the names (from ``names``), enumerations, toolkit parents and the tenant's required
pointers.
"""

from collections.abc import Mapping
from typing import Final

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    ReportLine,
    UmlAggregates,
    UmlElement,
    UmlLink,
    UmlLinkKind,
    UmlModel,
)
from rdf_persistence_generation.uml.services.conventions.drawings import (
    boundary_lines,
    diagram_lines,
)
from rdf_persistence_generation.uml.services.conventions.names import unprefixed_lines
from rdf_persistence_generation.uml.services.conventions.notes import NO_NOTE
from rdf_persistence_generation.uml.services.roles import TOOLKIT_CLASS
from rdf_persistence_generation.uml.services.shapes import Usage, is_owned

# The report kinds whose lines fail ``--check``: exactly the eleven of PD-13. ``deprecated_root`` and
# ``toolkit_slot_kept`` are informational, so a model that still draws an agreeing «root», or follows
# the reference-collection pattern, passes.
CONVENTION_KINDS: Final = frozenset(
    {
        ReportKind.BOUNDARY_DISAGREES,
        ReportKind.COMPOSITION_NAMED,
        ReportKind.AGGREGATES_DIAGRAM,
        ReportKind.COMPOSITION_DIAGRAM,
        ReportKind.UNPREFIXED_NAME,
        ReportKind.UNUSED_ENUMERATION,
        ReportKind.DRAWN_TOOLKIT_PARENT,
        ReportKind.TENANT_REQUIRED_POINTER,
        NO_NOTE,
        ReportKind.UNSPECIFIED_MULTIPLICITY,
        ReportKind.IMPLICIT_MEANING,
    }
)


def _unused_enumeration_lines(elements: list[UmlElement], usages: list[Usage]) -> list[ReportLine]:
    """An enumeration no slot ranges over (C-5): it is generated all the same."""
    used = {str(each.shape.range) for each in usages}
    return [
        ReportLine(
            report_kind=ReportKind.UNUSED_ENUMERATION,
            element=each.label,
            message="used by no dependency",
        )
        for each in elements
        if each.is_enum and each.label not in used
    ]


def _generalisations(model: UmlModel) -> list[UmlLink]:
    found = [each for each in model.uml_links or [] if each.link_kind == UmlLinkKind.GENERALISATION]
    return sorted(found, key=lambda link: link.connector_id)


def _reported_parents(
    drawn_toolkit: Mapping[int, str], classifiers: set[int | None]
) -> dict[int, str]:
    """The drawn toolkit classes a child should name by a tag; a role definition that types Objects is not one."""
    return {
        key: name
        for key, name in drawn_toolkit.items()
        if not (name == TOOLKIT_CLASS and key in classifiers)
    }


def _toolkit_parent_lines(
    model: UmlModel, elements: list[UmlElement], drawn_toolkit: Mapping[int, str]
) -> list[ReportLine]:
    """A generalisation to a drawn toolkit class, which ``rp_mixins`` says as well (C-11, R-28).

    A drawn ``RoleDefinition`` that classifies Objects is the roles file's type, not a parent.
    """
    held = {each.uml_class.object_id: each for each in elements}
    classifiers = {each.classifier_id for each in model.uml_objects or []}
    parents = _reported_parents(drawn_toolkit, classifiers)
    generalisations = _generalisations(model)
    return [
        ReportLine(
            report_kind=ReportKind.DRAWN_TOOLKIT_PARENT,
            element=held[each.source_id].label,
            message=f"prefer rp_mixins={parents[each.target_id]}",
        )
        for each in generalisations
        if each.source_id in held and each.target_id in parents
    ]


def _tenant_aggregate(aggregates: UmlAggregates) -> set[int]:
    """The tenant root and the classes it reaches; empty when the model has no tenant root."""
    tenant = aggregates.tenant_root_id
    if tenant is None:
        return set()
    reached = {
        row.part_id for row in aggregates.reached_from or [] if tenant in (row.top_ids or [])
    }
    return {tenant, *reached}


def _points_outside(usage: Usage, target: UmlElement | None, inside: set[int]) -> bool:
    """A required, not owned slot of the tenant's aggregate whose range class lies outside it."""
    return (
        usage.holder.uml_class.object_id in inside
        and usage.shape.required
        and not is_owned(usage.shape)
        and target is not None
        and target.uml_class.object_id not in inside
    )


def _tenant_pointer_lines(
    elements: list[UmlElement], aggregates: UmlAggregates, usages: list[Usage]
) -> list[ReportLine]:
    """A required pointer from the tenant's aggregate to a class outside it (C-12, D-3)."""
    inside = _tenant_aggregate(aggregates)
    by_label = {each.label: each for each in elements if not each.is_enum}
    found: list[ReportLine] = []
    for usage in usages:
        target = by_label.get(str(usage.shape.range))
        if _points_outside(usage, target, inside):
            found.append(
                ReportLine(
                    report_kind=ReportKind.TENANT_REQUIRED_POINTER,
                    element=f"{usage.holder.label}.{usage.name}",
                    message="required, cannot be set when the tenant is created",
                )
            )
    return found


def convention_lines(
    model: UmlModel,
    elements: list[UmlElement],
    aggregates: UmlAggregates,
    usages: list[Usage],
    drawn_toolkit: Mapping[int, str],
) -> list[ReportLine]:
    """The convention lines a model earns besides ``no-note`` (PD-13, PD-15, D-1, D-3), sorted.

    Args:
        model: What the reader took from the file: the packages, links, compositions, boundaries,
            objects and diagrams.
        elements: The classes and enumerations the conversion generates.
        aggregates: The result of ``derive_aggregates``: the roots, the tenant root, the reach.
        usages: Every slot of the run, the toolkit's included (an enumeration a toolkit slot uses is used).
        drawn_toolkit: The toolkit classes the model draws, by id (R-28); not an element.

    Returns:
        The ``aggregates-diagram``, ``composition-diagram``, ``boundary-disagrees``, ``unprefixed-name``,
        ``unused-enumeration``, ``drawn-toolkit-parent`` and ``tenant-required-pointer`` lines.
    """
    found = [
        *diagram_lines(model, elements),
        *boundary_lines(model, elements, aggregates),
        *unprefixed_lines(model, elements),
        *_unused_enumeration_lines(elements, usages),
        *_toolkit_parent_lines(model, elements, drawn_toolkit),
        *_tenant_pointer_lines(elements, aggregates, usages),
    ]
    return sorted(
        found,
        key=lambda each: (str(ReportKind(each.report_kind).value), each.element, each.message),
    )
