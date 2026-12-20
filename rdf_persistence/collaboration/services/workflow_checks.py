"""The start-up checks of a set of workflows: names, ids, states, roles, classes (PD-17)."""

from collections.abc import Mapping, Sequence

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.core.domain.exceptions import InvalidWorkflow
from rdf_persistence.core.services.yaml_files import SHOWN, shown
from rdf_persistence.schema.services.schema_annotations import workflow_name_of


def name_or_none(workflow: Workflow | None) -> str:
    """The name of ``workflow`` as ``repr``, or ``'none'`` quoted as the message shows it."""
    return repr(workflow.workflow_name if workflow else "none")


def require_same_workflows[K](
    what: str, given: Mapping[K, Workflow], rebuilt: Mapping[K, Workflow]
) -> None:
    """Raise ``InvalidWorkflow`` for the first key of ``what`` that follows another workflow in ``rebuilt`` than in ``given``."""
    for key in [*given, *(k for k in rebuilt if k not in given)]:
        here, there = given.get(key), rebuilt.get(key)
        if (here and here.workflow_name) != (there and there.workflow_name):
            raise InvalidWorkflow(
                f"{what} {key} follows workflow {name_or_none(here)} in the given workflows "
                f"but {name_or_none(there)} in the schema of the kit"
            )


def by_name(definitions: Sequence[Workflow], places: Sequence[str]) -> dict[str, Workflow]:
    named: dict[str, Workflow] = {}
    ids: dict[str, str] = {}
    for workflow, place in zip(definitions, places, strict=True):
        if workflow.workflow_name in named:
            raise InvalidWorkflow(f"{place} is defined twice")
        if workflow.id in ids:
            raise InvalidWorkflow(f"{place} has the id {shown(workflow.id)} of {ids[workflow.id]}")
        named[workflow.workflow_name] = workflow
        ids[workflow.id] = place
    return named


def check(workflow: Workflow, where: str, rules: AccessRules) -> None:
    states = set(workflow.workflow_states)
    if workflow.initial_state not in states:
        raise InvalidWorkflow(
            f"{where}: initial_state {shown(workflow.initial_state)} is not one of its states"
        )
    seen: set[tuple[str, str]] = set()
    for move in workflow.workflow_transitions or []:
        ends = (move.from_state, move.to_state)
        label = f"{where}: transition {ends[0][:SHOWN]} -> {ends[1][:SHOWN]}"
        for state in ends:
            if state not in states:
                raise InvalidWorkflow(
                    f"{label} names {shown(state)}, which is not one of its states"
                )
        if ends in seen:
            raise InvalidWorkflow(f"{label} is given twice")
        seen.add(ends)
        for role in move.transition_roles:
            if not rules.defines(role):
                raise InvalidWorkflow(
                    f"{label} names role {shown(role)}, which no role definition has"
                )


def by_class(
    view: SchemaView, named: dict[str, Workflow], files: Sequence[str]
) -> dict[str, Workflow]:
    """Each class that names a workflow, or has an ancestor (by ``is_a``) that does, with that workflow."""
    found: dict[str, Workflow] = {}
    for name in view.all_classes():
        wanted = workflow_name_of(view, name)
        if wanted is None:
            continue
        if wanted not in named:
            raise InvalidWorkflow(
                f"class {name} names workflow {shown(wanted)}, which no file defines "
                f"(files given: {', '.join(files) or 'none'})"
            )
        found[name] = named[wanted]
    return found


def by_iri(view: SchemaView, by_class: dict[str, Workflow]) -> dict[URIRef, Workflow]:
    """Each class IRI with its workflow; two classes that share an IRI may not name different workflows."""
    found: dict[URIRef, Workflow] = {}
    for name, workflow in by_class.items():
        iri = URIRef(view.get_uri(name, expand=True))
        if (first := found.setdefault(iri, workflow)).workflow_name != workflow.workflow_name:
            raise InvalidWorkflow(
                f"class {name} shares the class IRI {iri} with a class of workflow "
                f"{first.workflow_name!r} but names workflow {workflow.workflow_name!r}"
            )
    return found
