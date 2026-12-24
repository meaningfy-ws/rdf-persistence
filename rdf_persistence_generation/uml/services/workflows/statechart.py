"""PD-5: a Statechart diagram read as a workflow, validated by the toolkit's own ``Workflow``.

A diagram names the workflow (a CURIE gives its IRI, a plain name derives one), its State nodes are the states,
the one flow leaving the Initial node names the initial state, and every other flow is a transition tagged with
``roles`` and, optionally, ``comment_required`` and ``clears_assignees``. The EA ``StateMachine`` that owns the
diagram carries the workflow's own tag, ``assignable``; a diagram with no machine is not assignable. The patterns of the names are the library's (F-5), never a copy.
"""

from collections.abc import Collection

from pydantic import ValidationError

from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow, WorkflowTransition
from rdf_persistence.collaboration.services.workflows import workflow_file_problem
from rdf_persistence_generation.generated.rp_generation import (
    UmlRule,
    UmlStateFlow,
    UmlStateNode,
    UmlStateNodeKind,
    UmlTaggedValue,
)
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.workflows.placement import Drawn, Nodes, label

ROLES_TAG = "roles"
COMMENT_TAG = "comment_required"
CLEARS_TAG = "clears_assignees"
ASSIGNABLE_TAG = "assignable"
TRANSITION_TAGS = (
    ROLES_TAG,
    COMMENT_TAG,
    CLEARS_TAG,
)  # the tags of a transition, in the order the message names them
WORKFLOW_TAGS = (ASSIGNABLE_TAG,)  # the tags of the machine that owns the diagram
ROLE_SEPARATOR = ","
BOOLEAN_VALUES = {"true": True, "false": False}


def workflow(
    ctx: Context, drawn: Drawn, nodes: Nodes, flows: list[UmlStateFlow], roles: Collection[str]
) -> Workflow | None:
    """The workflow of one diagram, or None after naming each way it is wrong (PD-5 steps 3 to 6)."""
    chart_nodes = [nodes[each] for each in drawn.chart.node_ids or [] if each in nodes]
    assignable = _assignable(ctx, drawn)
    start = _initial(ctx, drawn, nodes, chart_nodes, flows)
    if start is None:
        return None
    first, initial_state = start
    states = _states(ctx, drawn, chart_nodes)
    transitions = _transitions(ctx, nodes, [each for each in flows if each is not first], roles)
    if transitions is None or states is None or assignable is None:
        return None
    return _validated(ctx, drawn, states, initial_state, transitions, assignable)


def _assignable(ctx: Context, drawn: Drawn) -> bool | None:
    """The workflow's ``assignable`` from its machine's tags; None after naming what is wrong with them."""
    tags = _tags_of(drawn.chart.uml_tagged_values or [], WORKFLOW_TAGS)
    flag = tags if isinstance(tags, str) else _flag(tags, ASSIGNABLE_TAG)
    if isinstance(flag, str):
        message = f"state machine {drawn.chart.machine_name}: {flag}"
        ctx.findings.problem(UmlRule.WORKFLOW_DEFINITION, drawn.drawn, message)
        return None
    return flag


def _states(ctx: Context, drawn: Drawn, chart_nodes: list[UmlStateNode]) -> list[str] | None:
    """The State names as drawn, sorted; None after naming each one drawn twice."""
    states = sorted(
        each.uml_name for each in chart_nodes if each.node_kind == UmlStateNodeKind.STATE
    )
    twice = sorted({name for name in states if states.count(name) > 1})
    for name in twice:
        ctx.findings.problem(
            UmlRule.WORKFLOW_DEFINITION, drawn.drawn, f"state {name} is drawn twice"
        )
    return None if twice else states


def _leaving_initial(
    ctx: Context, drawn: Drawn, chart_nodes: list[UmlStateNode], flows: list[UmlStateFlow]
) -> UmlStateFlow | None:
    """The one flow that leaves the one Initial node; None after naming a count that is not one."""
    starts = [each for each in chart_nodes if each.node_kind == UmlStateNodeKind.INITIAL]
    if len(starts) != 1:
        message = f"{len(starts)} Initial nodes, expected one"
        ctx.findings.problem(UmlRule.WORKFLOW_INITIAL, drawn.drawn, message)
        return None
    leaving = [each for each in flows if each.source_id == starts[0].object_id]
    if len(leaving) != 1:
        message = f"{len(leaving)} flows leave the Initial node, expected one"
        ctx.findings.problem(UmlRule.WORKFLOW_INITIAL, drawn.drawn, message)
        return None
    return leaving[0]


def _initial(
    ctx: Context,
    drawn: Drawn,
    nodes: Nodes,
    chart_nodes: list[UmlStateNode],
    flows: list[UmlStateFlow],
) -> tuple[UmlStateFlow, str] | None:
    """The flow that leaves the Initial node and the state it names; None after a problem."""
    flow = _leaving_initial(ctx, drawn, chart_nodes, flows)
    if flow is None:
        return None
    target = nodes[flow.target_id]
    why = _start_problem(flow, target)
    if why is not None:
        ctx.findings.problem(UmlRule.WORKFLOW_INITIAL, label(nodes, flow), why)
        return None
    return flow, target.uml_name


def _start_problem(flow: UmlStateFlow, target: UmlStateNode) -> str | None:
    """What is wrong with the flow from the Initial node: it carries tags, or does not lead to a state."""
    if flow.uml_tagged_values:
        return "the flow from the Initial node carries tagged values"
    if target.node_kind != UmlStateNodeKind.STATE:
        return "the flow from the Initial node does not lead to a state"
    return None


def _transitions(
    ctx: Context, nodes: Nodes, flows: list[UmlStateFlow], roles: Collection[str]
) -> list[WorkflowTransition] | None:
    """The transitions sorted by source and target; None after a problem."""
    found: dict[tuple[str, str], WorkflowTransition] = {}
    failed = False
    for flow in flows:
        entry = _transition(ctx, nodes, flow, roles)
        key = (nodes[flow.source_id].uml_name, nodes[flow.target_id].uml_name)
        if entry is None:
            failed = True
        elif key in found:
            ctx.findings.problem(UmlRule.WORKFLOW_TRANSITION, label(nodes, flow), "is drawn twice")
            failed = True
        else:
            found[key] = entry
    return None if failed else [found[key] for key in sorted(found)]


def _transition(
    ctx: Context, nodes: Nodes, flow: UmlStateFlow, roles: Collection[str]
) -> WorkflowTransition | None:
    name = label(nodes, flow)
    why = _transition_problem(nodes, flow, roles)
    if isinstance(why, str):
        ctx.findings.problem(UmlRule.WORKFLOW_TRANSITION, name, why)
        return None
    named, comment, clears = why
    return WorkflowTransition(
        from_state=nodes[flow.source_id].uml_name,
        to_state=nodes[flow.target_id].uml_name,
        transition_roles=named,
        comment_required=comment,
        clears_assignees=clears,
    )


def _transition_problem(
    nodes: Nodes, flow: UmlStateFlow, roles: Collection[str]
) -> str | tuple[list[str], bool, bool]:
    """What is wrong with a transition, else its roles and whether it needs a comment and clears the assignees."""
    if nodes[flow.target_id].node_kind == UmlStateNodeKind.INITIAL:
        return "leads into the Initial node"
    tags = _tags_of(flow.uml_tagged_values or [], TRANSITION_TAGS)
    if isinstance(tags, str):
        return tags
    named = _roles_of(tags.get(ROLES_TAG, ""), roles)
    comment = _flag(tags, COMMENT_TAG)
    clears = _flag(tags, CLEARS_TAG)
    if isinstance(named, str):
        return named
    if isinstance(comment, str):
        return comment
    if isinstance(clears, str):
        return clears
    return named, comment, clears


def _tags_of(given: list[UmlTaggedValue], allowed: tuple[str, ...]) -> dict[str, str] | str:
    """The tagged values by name, or what is wrong with them: one twice, or another than the ``allowed`` names."""
    tags = {each.name: (each.tag_value or "").strip() for each in given}
    other = sorted(set(tags) - set(allowed))
    if len(tags) != len(given):
        return "a tagged value is given twice"
    if other:
        return f"tagged value {', '.join(other)} is not {_or(allowed)}"
    return tags


def _or(names: tuple[str, ...]) -> str:
    """``a``, ``a or b``, ``a, b or c``."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"


def _flag(tags: dict[str, str], name: str) -> bool | str:
    """The boolean a tag holds (false when absent), or the message that it is not true or false."""
    written = tags.get(name, "false")
    if written not in BOOLEAN_VALUES:
        return f"{name}: {written!r} is not true or false"
    return BOOLEAN_VALUES[written]


def _roles_of(written: str, roles: Collection[str]) -> list[str] | str:
    """The roles a ``roles`` tag names, or what is wrong with it: none, or one no role definition draws."""
    named = [each.strip() for each in written.split(ROLE_SEPARATOR) if each.strip()]
    unknown = sorted(set(named) - set(roles))
    if not named:
        return f"{ROLES_TAG}: none given in {written!r}"
    if unknown:
        return f"{ROLES_TAG}: {', '.join(unknown)} is not drawn as a role definition"
    return named


def _validated(  # noqa: PLR0913 -- one argument per field the diagram gives the workflow
    ctx: Context,
    drawn: Drawn,
    states: list[str],
    initial_state: str,
    transitions: list[WorkflowTransition],
    assignable: bool,
) -> Workflow | None:
    """The workflow the library accepts: the schema's checks, then the library's own file rule (D-4)."""
    try:
        built = Workflow(
            id=drawn.iri,
            workflow_name=drawn.name,
            workflow_states=states,
            initial_state=initial_state,
            workflow_transitions=transitions,
            assignable=assignable,
        )
    except ValidationError as error:
        for found in error.errors():
            field = ".".join(str(part) for part in found["loc"])
            message = f"{field}: {found['msg']} (given {found['input']!r})"
            ctx.findings.problem(UmlRule.WORKFLOW_DEFINITION, drawn.drawn, message)
        return None
    why = workflow_file_problem(built)
    if why is not None:
        ctx.findings.problem(UmlRule.WORKFLOW_DEFINITION, drawn.drawn, why)
        return None
    return built
