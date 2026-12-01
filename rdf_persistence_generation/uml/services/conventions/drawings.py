"""The convention lines about what a model draws: its diagrams and its boundaries (PD-12, PD-13, D-1).

A convention line is no problem: a normal run writes with it and ``--check`` fails on it. Every pass
here takes records and returns report lines; none reads or fills a ``Context`` (pinned by
``test_uml_pass_signatures``).
"""

from typing import Final

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    ReportLine,
    UmlAggregates,
    UmlComposition,
    UmlDiagram,
    UmlElement,
    UmlLink,
    UmlLinkKind,
    UmlModel,
)
from rdf_persistence_generation.uml.models.ea_terms import (
    ARROW,
    ENUMERATION_TYPE,
    STATECHART_TYPE,
)
from rdf_persistence_generation.uml.models.naming import local_of

AGGREGATES_SUFFIX: Final = " · aggregates"  # U+00B7 between two spaces (PD-12)
BOUNDARY_PREFIX: Final = "Aggregate:"


def _other_members(model: UmlModel) -> dict[int, str]:
    """The objects and the states of a model by id, as a line names them."""
    named = {each.object_id: f"object {each.uml_name}" for each in model.uml_objects or []}
    named.update({each.object_id: f"state {each.uml_name}" for each in model.uml_state_nodes or []})
    return named


class _Drawing:
    """The names of what a model draws, by id: classes, enumerations, objects and states (a lookup, no state)."""

    def __init__(self, model: UmlModel, elements: list[UmlElement]) -> None:
        self.classes = {
            each.object_id: each
            for each in [*(model.uml_classes or []), *(model.uml_outside_classes or [])]
        }
        self.labels = {key: local_of(each.name) for key, each in self.classes.items()}
        self.labels.update({each.uml_class.object_id: each.label for each in elements})
        self.others = _other_members(model)
        self.boundaries = {each.object_id for each in model.uml_boundaries or []}

    def name(self, object_id: int) -> str:
        return self.labels.get(object_id, str(object_id))

    def odd_one(self, object_id: int) -> str | None:
        """What a member is when it is no class, note, text or boundary (PD-12), else None."""
        found = self.classes.get(object_id)
        if object_id in self.boundaries or (
            found is not None and found.object_type != ENUMERATION_TYPE
        ):
            return None
        if found is not None:
            return f"enumeration {self.name(object_id)}"
        return self.others.get(object_id, f"element {object_id}")

    def link_text(self, each: UmlLink) -> str:
        """A connector as a line names it: its kind and the slot it gives, or its two ends."""
        role = each.target_role or each.source_role
        holder = each.source_id if each.target_role else each.target_id
        ends = f"{self.name(each.source_id)} -> {self.name(each.target_id)}"
        named = f"{self.name(holder)}.{local_of(role)}" if role else ends
        return f"{UmlLinkKind(each.link_kind).value} {named}"

    def composition_text(self, each: UmlComposition) -> str:
        return f"composition {self.name(each.whole_id)} {ARROW} {self.name(each.part_id)}"


def _shown(diagram: UmlDiagram, connector_id: int, ends: tuple[int, int]) -> bool:
    """EA's display rule (RISK-6): both ends are on the diagram and no row hides the connector."""
    members = set(diagram.element_ids or [])
    return set(ends) <= members and connector_id not in (diagram.hidden_connector_ids or [])


def _is_aggregates(diagram: UmlDiagram) -> bool:
    return diagram.name.endswith(AGGREGATES_SUFFIX)


def _aggregates_lines(
    model: UmlModel, drawing: _Drawing, diagram: UmlDiagram, package: str
) -> list[ReportLine]:
    """What an aggregates diagram may not show: an element that is no class, an association, a wrong name."""
    found = _odd_members(drawing, diagram) + _shown_associations(model, drawing, diagram)
    prefix = diagram.name.removesuffix(AGGREGATES_SUFFIX)
    if prefix != package:
        found.append(f"starts with {prefix}, not the package name {package}")
    return [
        ReportLine(report_kind=ReportKind.AGGREGATES_DIAGRAM, element=diagram.name, message=message)
        for message in found
    ]


def _odd_members(drawing: _Drawing, diagram: UmlDiagram) -> list[str]:
    """What the diagram shows that is no class, note, text or boundary, named."""
    odd = (drawing.odd_one(each) for each in sorted(diagram.element_ids or []))
    return [f"shows the {text}" for text in odd if text is not None]


def _shown_associations(model: UmlModel, drawing: _Drawing, diagram: UmlDiagram) -> list[str]:
    """The associations and dependencies the diagram shows: both ends on it and no row hiding them."""
    return [
        f"shows the {drawing.link_text(each)}"
        for each in sorted(model.uml_links or [], key=lambda link: link.connector_id)
        if each.link_kind != UmlLinkKind.GENERALISATION
        and _shown(diagram, each.connector_id, (each.source_id, each.target_id))
    ]


def _composition_lines(model: UmlModel, drawing: _Drawing, diagram: UmlDiagram) -> list[ReportLine]:
    """A diagram that is no aggregates diagram shows no composition: it belongs on the aggregates one."""
    return [
        ReportLine(
            report_kind=ReportKind.COMPOSITION_DIAGRAM,
            element=diagram.name,
            message=f"shows the {drawing.composition_text(each)}",
        )
        for each in sorted(model.uml_compositions or [], key=lambda each: each.composition_id)
        if _shown(diagram, each.composition_id, (each.whole_id, each.part_id))
    ]


def diagram_lines(model: UmlModel, elements: list[UmlElement]) -> list[ReportLine]:
    """The lines of the class diagrams of the converted packages (PD-12); a Statechart is read apart."""
    drawing = _Drawing(model, elements)
    packages = {each.package_id: each.name for each in model.uml_packages or []}
    found: list[ReportLine] = []
    for diagram in model.uml_diagrams or []:
        package = packages.get(diagram.package_id or -1)
        if package is None or diagram.diagram_type == STATECHART_TYPE:
            continue
        if _is_aggregates(diagram):
            found += _aggregates_lines(model, drawing, diagram, package)
        else:
            found += _composition_lines(model, drawing, diagram)
    return found


def _boundary_subject(name: str) -> str:
    """The class a boundary is named for: its name after an optional leading ``Aggregate:``."""
    text = name.strip()
    return text.removeprefix(BOUNDARY_PREFIX).strip() if text.startswith(BOUNDARY_PREFIX) else text


def boundary_lines(
    model: UmlModel, elements: list[UmlElement], aggregates: UmlAggregates
) -> list[ReportLine]:
    """A boundary of a converted package that names no derived root or the tenant root (PD-7, D-1)."""
    written = _root_names(elements, aggregates)
    packages = {each.package_id for each in model.uml_packages or []}
    return [
        ReportLine(
            report_kind=ReportKind.BOUNDARY_DISAGREES,
            element=each.name,
            message="names no root; a boundary is an annotation",
        )
        for each in sorted(model.uml_boundaries or [], key=lambda found: found.object_id)
        if each.package_id in packages and _boundary_subject(each.name) not in written
    ]


def _root_names(elements: list[UmlElement], aggregates: UmlAggregates) -> set[str]:
    """The names a derived root or the tenant root goes by: its label and its written name."""
    tops = {*(aggregates.root_ids or []), aggregates.tenant_root_id}
    held = [each for each in elements if each.uml_class.object_id in tops]
    return {each.label for each in held} | {each.uml_class.name for each in held}
