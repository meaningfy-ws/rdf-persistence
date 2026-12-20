"""The states of a workflow as stored: their IRIs, the state and the assignees of a root (PD-22)."""

from collections.abc import Collection, Iterable
from typing import cast

from rdflib import Graph, URIRef

from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.schema.services import vocabulary as v


def state_iri(workflow: Workflow, state: str) -> str:
    """The IRI of the state named ``state``: the workflow's identifier, a slash and the name."""
    return f"{workflow.id}/{state}"


def current_state(workflow: Workflow, iri: str, graph: Graph) -> str:
    """The state IRI stored on ``iri``, or the initial state's when it has none (PD-22)."""
    stored = set(graph.objects(URIRef(iri), v.WORKFLOW_STATUS))
    if len(stored) > 1:
        raise StoredDataInvalid(f"{iri} has more than one stored state")
    return str(next(iter(stored))) if stored else state_iri(workflow, workflow.initial_state)


def assignees_of(graph: Graph, iri: str) -> set[str]:
    """The principals the root ``iri`` is assigned to in ``graph``, as text."""
    return {str(o) for o in graph.objects(URIRef(iri), v.WORKFLOW_ASSIGNEES)}


def with_root_values(
    graph: Graph, iri: str, dropped: Collection[URIRef], added: Iterable[Triple]
) -> list[Triple]:
    """The stored triples of ``graph`` without the root's ``dropped`` predicates, then ``added``."""
    root = URIRef(iri)
    kept = cast(list[Triple], [t for t in graph if not (t[0] == root and t[1] in dropped)])
    return [*kept, *added]


def state_name(workflow: Workflow, iri: str) -> str:
    """The name of the state with IRI ``iri``, the inverse of ``state_iri``.

    Raises:
        ValueError: ``iri`` is not the IRI of a state of ``workflow``; the message names both.
    """
    prefix = f"{workflow.id}/"
    name = iri.removeprefix(prefix)
    if not iri.startswith(prefix) or name not in workflow.workflow_states:
        raise ValueError(f"{iri} is not a state of workflow {workflow.workflow_name}")
    return name
