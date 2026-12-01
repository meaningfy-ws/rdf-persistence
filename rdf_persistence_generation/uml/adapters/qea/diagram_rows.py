"""The boundaries and the class diagrams of the converted packages."""

from collections import defaultdict
from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import UmlBoundary, UmlDiagram
from rdf_persistence_generation.uml.adapters.qea.rows import FURNITURE_TYPES, integer, text
from rdf_persistence_generation.uml.adapters.qea.subtree import Subtree
from rdf_persistence_generation.uml.models.ea_terms import STATECHART_TYPE


def boundaries(subtree: Subtree) -> list[UmlBoundary]:
    """The boundaries of the converted packages, by name and package only (PD-7, PD-18).

    A boundary is an annotation: no membership and no geometry is read. It is kept when a diagram
    shows it, with the first such diagram.
    """
    diagrams: dict[int, int] = {}
    for row in subtree.diagram_object_rows:
        diagrams[row["Object_ID"]] = min(
            diagrams.get(row["Object_ID"], row["Diagram_ID"]), row["Diagram_ID"]
        )
    return [
        UmlBoundary(
            object_id=row["Object_ID"],
            name=row["Name"] or "",
            diagram_id=diagrams[row["Object_ID"]],
            package_id=row["Package_ID"],
        )
        for row in sorted(subtree.boundary_rows, key=lambda each: each["Object_ID"])
        if row["Object_ID"] in diagrams
    ]


def _placed(subtree: Subtree) -> defaultdict[int, set[int]]:
    """The objects each diagram shows, by diagram id, drawing furniture aside."""
    placed: defaultdict[int, set[int]] = defaultdict(set)
    for row in subtree.diagram_object_rows:
        if subtree.object_types.get(row["Object_ID"]) not in FURNITURE_TYPES:
            placed[row["Diagram_ID"]].add(row["Object_ID"])
    return placed


def _hidden(subtree: Subtree, placed: Mapping[int, set[int]]) -> defaultdict[int, set[int]]:
    """The connectors each diagram hides although both their ends are on it, by diagram id."""
    ends = {
        row["Connector_ID"]: (row["Start_Object_ID"], row["End_Object_ID"])
        for row in subtree.connector_rows
    }
    hidden: defaultdict[int, set[int]] = defaultdict(set)
    for row in subtree.select("t_diagramlinks"):
        members = placed.get(row["DiagramID"], set())
        on_it = row["ConnectorID"] in ends and set(ends[row["ConnectorID"]]) <= members
        if integer(row["Hidden"]) and on_it:
            hidden[row["DiagramID"]].add(row["ConnectorID"])
    return hidden


def diagrams(subtree: Subtree) -> list[UmlDiagram]:
    """The class diagrams of the converted packages, by membership only (PD-12, RISK-6).

    A member is an object placed on the diagram, drawing furniture (a note, a text, a package
    object) aside. A connector is hidden when ``t_diagramlinks`` has a row of that diagram that says
    so and both its ends are members; with no row, EA shows it. A Statechart is read apart.
    """
    placed = _placed(subtree)
    hidden = _hidden(subtree, placed)
    return [
        UmlDiagram(
            diagram_id=row["Diagram_ID"],
            name=row["Name"] or "",
            package_id=row["Package_ID"],
            diagram_type=text(row["Diagram_Type"]),
            element_ids=sorted(placed[row["Diagram_ID"]]),
            hidden_connector_ids=sorted(hidden[row["Diagram_ID"]]),
        )
        for row in sorted(subtree.select("t_diagram"), key=lambda each: each["Diagram_ID"])
        if row["Package_ID"] in subtree.package_ids and row["Diagram_Type"] != STATECHART_TYPE
    ]
