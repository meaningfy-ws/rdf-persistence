"""States, StateFlows and Statechart diagrams of the converted packages (PD-1, PD-2)."""

import sqlite3
from collections import defaultdict
from collections.abc import Mapping

from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    UmlStatechart,
    UmlStateFlow,
    UmlStateNode,
    UmlStateNodeKind,
    UmlTaggedValue,
)
from rdf_persistence_generation.uml.adapters.qea.rows import (
    INITIAL_NODE_TYPE,
    PDATA_COLUMNS,
    STATE_FLOW_TYPE,
    STATE_MACHINE_TYPE,
    STATE_NODE_TYPE,
    integer,
    no_rule,
    of_types,
    tag_text,
    text,
)
from rdf_persistence_generation.uml.adapters.qea.subtree import Subtree
from rdf_persistence_generation.uml.models.ea_terms import STATECHART_TYPE


class StateMachines:
    """States, StateFlows and Statechart diagrams of the converted packages (PD-1, PD-2).

    The reader copies what the file holds and refuses, as ``no_rule``, every construct the probe did
    not see (DEC-6): a substate, a state with operations, a StateFlow with a name, PDATA, a
    stereotype or a trigger, and a StateFlow with one end outside the converted state nodes. It does
    not judge the kind of a state node: the workflow rule does (PD-5).
    """

    def __init__(self, subtree: Subtree) -> None:
        self.subtree = subtree

    def read(self) -> tuple[list[UmlStateNode], list[UmlStateFlow], list[UmlStatechart]]:
        nodes, flows, charts = self._nodes(), self._flows(), self._charts()
        self._machines()
        return nodes, flows, charts

    def _nodes(self) -> list[UmlStateNode]:
        subtree = self.subtree
        with_operations = {row["Object_ID"] for row in subtree.select("t_operation")}
        nodes = []
        for row in sorted(subtree.state_rows, key=lambda r: (r["Name"] or "", r["Object_ID"])):
            name = row["Name"] or ""
            parent = integer(row["ParentID"])
            if parent and subtree.object_types.get(parent) != STATE_MACHINE_TYPE:
                subtree.problems.append(no_rule(name, "substate"))
            if row["Object_ID"] in with_operations:
                subtree.problems.append(no_rule(name, "State with entry, do or exit behaviour"))
            nodes.append(self._node(row))
        return nodes

    @staticmethod
    def _node(row: sqlite3.Row) -> UmlStateNode:
        is_node = row["Object_Type"] == STATE_NODE_TYPE
        node_type = integer(row["NType"]) if is_node else None
        kind = None
        if not is_node:
            kind = UmlStateNodeKind.STATE
        elif node_type == INITIAL_NODE_TYPE:
            kind = UmlStateNodeKind.INITIAL
        return UmlStateNode(
            object_id=row["Object_ID"],
            uml_name=row["Name"] or "",
            node_kind=kind,
            node_type=node_type,
            note=text(row["Note"]),
        )

    def _flows(self) -> list[UmlStateFlow]:
        subtree = self.subtree
        tags = self._tags()
        triggered = {row["Client"] for row in subtree.select("t_xref")}
        flows = []
        for row in subtree.connector_rows:
            start, end = row["Start_Object_ID"], row["End_Object_ID"]
            if row["Connector_Type"] != STATE_FLOW_TYPE or not {start, end} & subtree.state_ids:
                continue
            label = f"{subtree.label(start)} -> {subtree.label(end)}"
            if not {start, end} <= subtree.state_ids:
                subtree.problems.append(no_rule(label, "StateFlow crossing the converted packages"))
                continue
            for what in self._unknown(row, triggered):
                subtree.problems.append(no_rule(label, f"StateFlow with {what}"))
            flows.append(
                UmlStateFlow(
                    connector_id=row["Connector_ID"],
                    source_id=start,
                    target_id=end,
                    uml_tagged_values=tags.get(row["Connector_ID"], []),
                )
            )
        return sorted(flows, key=lambda flow: flow.connector_id)

    @staticmethod
    def _unknown(row: sqlite3.Row, triggered: set[str]) -> list[str]:
        """What a StateFlow carries that the probe did not see, one phrase each."""
        found = []
        if text(row["Name"]) is not None:
            found.append("a name")
        found += [column for column in PDATA_COLUMNS if text(row[column]) is not None]
        if text(row["Stereotype"]) is not None:
            found.append("a stereotype")
        if row["ea_guid"] in triggered:
            found.append("a trigger")
        return found

    def _tags(self) -> dict[int, list[UmlTaggedValue]]:
        by_connector: dict[int, list[UmlTaggedValue]] = defaultdict(list)
        for row in self.subtree.select("t_connectortag"):
            by_connector[row["ElementID"]].append(
                UmlTaggedValue(
                    owner_id=row["ElementID"],
                    name=row["Property"] or "",
                    tag_value=tag_text(row["VALUE"], row["NOTES"]),
                )
            )
        return {key: sorted(tags, key=lambda tag: tag.name) for key, tags in by_connector.items()}

    def _placed(self) -> dict[int, set[int]]:
        """The converted state objects each diagram shows: diagram id -> object ids."""
        placed: dict[int, set[int]] = defaultdict(set)
        for row in self.subtree.diagram_object_rows:
            if row["Object_ID"] in self.subtree.state_ids:
                placed[row["Diagram_ID"]].add(row["Object_ID"])
        return placed

    def _chart_rows(self, placed: Mapping[int, set[int]]) -> list[sqlite3.Row]:
        """The workflow diagrams: Statechart diagrams that show a converted state, wherever they sit."""
        rows = [
            row
            for row in self.subtree.select("t_diagram")
            if row["Diagram_Type"] == STATECHART_TYPE and placed.get(row["Diagram_ID"])
        ]
        return sorted(rows, key=lambda r: (r["Name"] or "", r["Diagram_ID"]))

    def _machine_of(self, row: sqlite3.Row) -> sqlite3.Row | None:
        """The StateMachine that owns the diagram, if its parent is one."""
        owner = self.subtree.object_rows.get(integer(row["ParentID"]) or 0)
        return owner if owner is not None and owner["Object_Type"] == STATE_MACHINE_TYPE else None

    def _charts(self) -> list[UmlStatechart]:
        placed = self._placed()
        charts = []
        for row in self._chart_rows(placed):
            machine = self._machine_of(row)
            charts.append(
                UmlStatechart(
                    diagram_id=row["Diagram_ID"],
                    uml_name=row["Name"] or "",
                    package_path=self.subtree.paths[row["Package_ID"]],
                    node_ids=sorted(placed[row["Diagram_ID"]]),
                    machine_name=(machine["Name"] or "") if machine is not None else None,
                    uml_tagged_values=self._machine_tags(machine) if machine is not None else [],
                )
            )
        return charts

    def _machine_tags(self, machine: sqlite3.Row) -> list[UmlTaggedValue]:
        tags = [
            UmlTaggedValue(
                owner_id=row["Object_ID"],
                name=row["Property"] or "",
                tag_value=tag_text(row["Value"], row["Notes"]),
            )
            for row in self.subtree.select("t_objectproperties")
            if row["Object_ID"] == machine["Object_ID"]
        ]
        return sorted(tags, key=lambda tag: tag.name)

    def _machines(self) -> None:
        """Refuse, as ``no_rule``, a StateMachine that is not the sound shape of D-1 (DEC-5)."""
        owned = self._owned_diagrams()
        in_subtree = [
            row
            for row in of_types(self.subtree.object_rows.values(), (STATE_MACHINE_TYPE,))
            if row["Package_ID"] in self.subtree.package_ids
        ]
        for machine in sorted(in_subtree, key=lambda r: (r["Name"] or "", r["Object_ID"])):
            self.subtree.problems += self._machine_problems(machine, owned[machine["Object_ID"]])

    def _owned_diagrams(self) -> dict[int, list[str]]:
        """The names of the workflow diagrams each StateMachine owns: machine id -> names."""
        owned: dict[int, list[str]] = defaultdict(list)
        for row in self._chart_rows(self._placed()):
            machine = self._machine_of(row)
            if machine is not None:
                owned[machine["Object_ID"]].append(row["Name"] or "")
        return owned

    @staticmethod
    def _machine_problems(machine: sqlite3.Row, names: list[str]) -> list[CheckProblem]:
        name = machine["Name"] or ""
        what = []
        if integer(machine["ParentID"]):
            what.append("StateMachine inside another element")
        if not names:
            what.append("StateMachine owning no Statechart diagram of the converted states")
        elif len(names) > 1:
            what.append(f"StateMachine owning the diagrams {', '.join(names)}")
        return [no_rule(name, phrase) for phrase in what]
