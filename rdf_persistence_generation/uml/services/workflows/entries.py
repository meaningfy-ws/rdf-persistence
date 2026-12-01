"""PD-5, PD-6, PD-8: the workflows a model's Statechart diagrams draw, and the file of each."""

from collections.abc import Collection

from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence_generation.config import WORKFLOWS_FOLDER, WORKFLOWS_SUFFIX
from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    UmlModel,
    UmlRule,
    UmlStatechart,
    UmlStateFlow,
)
from rdf_persistence_generation.uml.models.dump import yaml_text
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.workflows.placement import (
    Drawn,
    Nodes,
    assigned,
    check_duplicates,
    placed_once,
    placement,
    resolved,
    usable,
)
from rdf_persistence_generation.uml.services.workflows.statechart import workflow

WORKFLOW_TAG = RpAnnotation.WORKFLOW.value  # the class tag that names a workflow


def workflow_file_text(entry: Workflow) -> str:
    """PD-6: the workflow in the key order of the library's fixture, ``comment_required`` only when true."""
    return yaml_text(entry)


def workflow_files(entries: Collection[Workflow]) -> dict[str, str]:
    """PD-8: each workflow's file, a path relative to ``--out`` to its text."""
    return {
        f"{WORKFLOWS_FOLDER}{each.workflow_name}{WORKFLOWS_SUFFIX}": workflow_file_text(each)
        for each in entries
    }


def workflow_entries(ctx: Context, model: UmlModel, roles: Collection[str]) -> list[Workflow]:
    """The workflows the model's Statechart diagrams draw, sorted by name; problems and report lines go to ``ctx``.

    ``roles`` are the role names the model draws as role definitions: a transition may name no other (DEC-5).
    """
    nodes = usable(ctx, model)
    charts = model.uml_statecharts or []
    on = placement(ctx, nodes, charts)
    drawn = resolved(ctx, [c for c in charts if placed_once(c, nodes, on)])
    check_duplicates(ctx, drawn)
    flows = assigned(ctx, model.uml_state_flows or [], nodes, on)
    built = _built(ctx, drawn, nodes, flows, roles)
    _check_classes(
        ctx, charts, {each.name for each in drawn}, {n: d for n, (d, _) in built.items()}
    )
    return sorted((found for _, found in built.values()), key=lambda each: each.workflow_name)


def _built(
    ctx: Context,
    drawn: list[Drawn],
    nodes: Nodes,
    flows: dict[int, list[UmlStateFlow]],
    roles: Collection[str],
) -> dict[str, tuple[Drawn, Workflow]]:
    """The workflow of each diagram that has one, by workflow name, each with its report line."""
    built: dict[str, tuple[Drawn, Workflow]] = {}
    for each in drawn:
        found = workflow(ctx, each, nodes, flows[each.chart.diagram_id], roles)
        if found is not None:
            built[each.name] = (each, found)
            ctx.findings.note(ReportKind.WORKFLOW, each.drawn, _counts(found))
    return built


def _counts(found: Workflow) -> str:
    return (
        f"{len(found.workflow_states)} states, {len(found.workflow_transitions or [])} transitions"
    )


def _check_classes(
    ctx: Context, charts: list[UmlStatechart], names: set[str], built: dict[str, Drawn]
) -> None:
    """With a Statechart converted, a class's ``workflow`` tag names a drawn workflow; a workflow no class names is reported."""
    if not charts:
        return
    named: set[str] = set()
    for element in sorted(ctx.classified.elements.values(), key=lambda each: each.label):
        written = ctx.classified.tags.get(element.uml_class.object_id, {}).get(WORKFLOW_TAG)
        if written is None:
            continue
        named.add(written)
        if written not in names:
            message = f"{WORKFLOW_TAG}: {written!r} is drawn by no Statechart diagram"
            ctx.findings.problem(UmlRule.WORKFLOW_CLASS, element.label, message)
    for name, each in sorted(built.items()):
        if name not in named:
            ctx.findings.note(ReportKind.WORKFLOW, each.drawn, "named by no class")
