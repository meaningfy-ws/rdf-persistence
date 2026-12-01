"""PD-5: where the State nodes and flows of a model sit, by Statechart diagram.

A node belongs to one diagram, a flow to the diagram of its two ends; a diagram also gets the workflow name and
IRI its drawn name stands for (``Drawn``).
"""

from collections import defaultdict
from collections.abc import Callable

from rdf_persistence_generation.config import WORKFLOWS_FOLDER
from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    UmlModel,
    UmlRule,
    UmlStatechart,
    UmlStateFlow,
    UmlStateNode,
)
from rdf_persistence_generation.uml.services.context import Context

Nodes = dict[int, UmlStateNode]
Placement = dict[int, list[UmlStatechart]]


class Drawn:
    """A Statechart diagram with the workflow name and IRI its drawn name stands for."""

    def __init__(self, chart: UmlStatechart, name: str, iri: str) -> None:
        self.chart = chart
        self.drawn = chart.uml_name
        self.name = name
        self.iri = iri


def placed_once(chart: UmlStatechart, nodes: Nodes, on: Placement) -> bool:
    """Whether every usable node of the diagram is on this diagram alone; else it is not judged further."""
    return all(len(on[each]) == 1 for each in chart.node_ids or [] if each in nodes)


def usable(ctx: Context, model: UmlModel) -> Nodes:
    """The state nodes a workflow can hold; a node that is neither a State nor Initial is ``no_rule`` (D-5)."""
    nodes: Nodes = {}
    for each in model.uml_state_nodes or []:
        if each.node_kind is None:
            ctx.findings.no_rule(each.uml_name, f"StateNode kind {each.node_type}")
        else:
            nodes[each.object_id] = each
    return nodes


def placement(ctx: Context, nodes: Nodes, charts: list[UmlStatechart]) -> Placement:
    """The diagrams each usable node is placed on; a node on none, or on two, is a problem naming it."""
    on: Placement = defaultdict(list)
    for chart in charts:
        for node_id in chart.node_ids or []:
            if node_id in nodes:
                on[node_id].append(chart)
    for node_id, node in sorted(nodes.items()):
        why = _placement_problem(sorted(chart.uml_name for chart in on[node_id]))
        if why is not None:
            ctx.findings.problem(UmlRule.WORKFLOW_NODE, node.uml_name, why)
    return on


def _placement_problem(names: list[str]) -> str | None:
    if not names:
        return "is on no Statechart diagram"
    return f"is on the diagrams {', '.join(names)}" if len(names) > 1 else None


def resolved(ctx: Context, charts: list[UmlStatechart]) -> list[Drawn]:
    """Each diagram with its workflow name and IRI; a plain name derives the IRI (DEC-4), an unknown prefix is skipped."""
    drawn = []
    for chart in sorted(charts, key=lambda each: (each.uml_name, each.diagram_id)):
        name = ctx.resolve(chart.uml_name, chart.uml_name)
        if name is None:
            continue
        iri = name.iri or f"{ctx.settings.schema_base}{WORKFLOWS_FOLDER}{name.name}"
        if name.iri is None:
            message = f"the IRI {iri} is derived from the diagram name"
            ctx.findings.note(ReportKind.DERIVED_IRI, chart.uml_name, message)
        drawn.append(Drawn(chart, name.name, iri))
    return drawn


def check_duplicates(ctx: Context, drawn: list[Drawn]) -> None:
    """Two diagrams with one workflow name, or else one IRI, are a problem naming both."""
    by_name = _repeated(drawn, lambda each: each.name)
    reported = {each.drawn for group in by_name.values() for each in group}
    groups = {f"name {value}": group for value, group in by_name.items()}
    for value, group in _repeated(drawn, lambda each: each.iri).items():
        if not {each.drawn for each in group} <= reported:  # not already reported as one name
            groups[f"IRI {value}"] = group
    for what, group in sorted(groups.items()):
        others = ", ".join(each.drawn for each in group[1:])
        message = f"workflow {what} is also drawn by {others}"
        ctx.findings.problem(UmlRule.WORKFLOW_DUPLICATE, group[0].drawn, message)


def _repeated(drawn: list[Drawn], key: Callable[[Drawn], str]) -> dict[str, list[Drawn]]:
    """The diagrams that share a value of ``key``, by that value; the ones alone are left out."""
    groups: dict[str, list[Drawn]] = defaultdict(list)
    for each in drawn:
        groups[key(each)].append(each)
    return {value: group for value, group in groups.items() if len(group) > 1}


def label(nodes: Nodes, flow: UmlStateFlow) -> str:
    return f"{nodes[flow.source_id].uml_name} -> {nodes[flow.target_id].uml_name}"


def assigned(
    ctx: Context, flows: list[UmlStateFlow], nodes: Nodes, on: Placement
) -> dict[int, list[UmlStateFlow]]:
    """The flows of each diagram; a flow between two diagrams is a problem naming it."""
    by_diagram: dict[int, list[UmlStateFlow]] = defaultdict(list)
    for flow in flows:
        if flow.source_id not in nodes or flow.target_id not in nodes:
            continue
        start, end = on[flow.source_id], on[flow.target_id]
        if len(start) != 1 or len(end) != 1:
            continue  # a node on no diagram or two is already a problem
        if start[0].diagram_id == end[0].diagram_id:
            by_diagram[start[0].diagram_id].append(flow)
        else:
            message = f"runs between the diagrams {start[0].uml_name} and {end[0].uml_name}"
            ctx.findings.problem(UmlRule.WORKFLOW_TRANSITION, label(nodes, flow), message)
    return by_diagram
