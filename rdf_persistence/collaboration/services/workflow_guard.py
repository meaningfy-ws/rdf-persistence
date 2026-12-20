"""The write guard's rule for a root under a workflow: what a plain write may keep or change (PD-19)."""

from rdflib import BNode, Literal, URIRef

from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.collaboration.services.workflow_states import state_iri
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.schema.services import vocabulary as v

Object = URIRef | Literal | BNode  # what a triple's object can be
CHANGED_BY_TRANSITION = "the state is changed only by a transition"
KEEPS_A_CLASS = "an aggregate under a workflow keeps a class under it"
TAKES_A_CLASS = "an aggregate that takes a class under a workflow holds no state"
CHANGED_ASSIGNEES = "the assignees are changed only by an assignment or a clearing transition"
TAKES_A_CLASS_ASSIGNED = "an aggregate that takes a class under a workflow holds no assignees"
SEVERAL = "the classes of an aggregate name more than one workflow"


def values(triples: list[Triple], root: URIRef, predicate: URIRef) -> set[Object]:
    return {o for s, p, o in triples if s == root and p == predicate}


def added(
    workflow: Workflow | None,
    root: URIRef,
    triples: list[Triple],
    named: set[Object],
    assigned: set[Object],
) -> list[Triple]:
    if workflow is None:
        return triples  # the application's own adms:status and assigned_to are its own
    if assigned:
        raise Forbidden(CHANGED_ASSIGNEES)
    initial = URIRef(state_iri(workflow, workflow.initial_state))
    if not named:
        return [*triples, (root, v.WORKFLOW_STATUS, initial)]
    if named != {initial}:
        raise Forbidden(CHANGED_BY_TRANSITION)
    return triples


def taking_a_class(
    written_flow: Workflow | None,
    triples: list[Triple],
    state: tuple[set[Object], set[Object]],
    assignees: tuple[set[Object], set[Object]],
) -> list[Triple]:
    """A replace of a root whose stored classes follow no workflow: its state and assignees stay the
    application's own, unless it takes a class under a workflow, which it may do only holding and
    writing no state and no assignee. Each slot is its (written, stored) values."""
    if written_flow is not None and any(state):
        raise Forbidden(TAKES_A_CLASS)
    if written_flow is not None and any(assignees):
        raise Forbidden(TAKES_A_CLASS_ASSIGNED)
    return triples


def replaced(
    flows: tuple[Workflow | None, Workflow | None],
    root: URIRef,
    triples: list[Triple],
    state: tuple[set[Object], set[Object], str | None],
    assignees: tuple[set[Object], set[Object], frozenset[str] | None],
) -> list[Triple]:
    """``flows`` is (stored, written); ``state`` and ``assignees`` are (named, held, allowed)."""
    stored_flow, written_flow = flows
    if stored_flow is None:
        return taking_a_class(written_flow, triples, state[:2], assignees[:2])
    if written_flow is None or written_flow.workflow_name != stored_flow.workflow_name:
        raise Forbidden(KEEPS_A_CLASS)
    kept = kept_state(root, triples, *state)
    return kept_assignees(root, kept, *assignees)


def kept_state(
    root: URIRef,
    triples: list[Triple],
    named: set[Object],
    held: set[Object],
    allowed: str | None,
) -> list[Triple]:
    if not named:
        return [*triples, *((root, v.WORKFLOW_STATUS, s) for s in sorted(held))]
    permitted = [held] if allowed is None else [held, {URIRef(allowed)}]
    if named not in permitted:
        raise Forbidden(CHANGED_BY_TRANSITION)
    return triples


def kept_assignees(
    root: URIRef,
    triples: list[Triple],
    named: set[Object],
    held: set[Object],
    allowed: frozenset[str] | None,
) -> list[Triple]:
    """D-2: an allowed set is exact and checked first, since RDF cannot tell omitted from empty."""
    if allowed is not None:
        if named != {URIRef(a) for a in allowed}:
            raise Forbidden(CHANGED_ASSIGNEES)
        return triples
    if not named:
        return [*triples, *((root, v.WORKFLOW_ASSIGNEES, a) for a in sorted(held))]
    if named != held:
        raise Forbidden(CHANGED_ASSIGNEES)
    return triples
