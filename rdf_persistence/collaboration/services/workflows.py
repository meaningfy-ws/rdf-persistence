"""Workflows: the files that define them, their validation at start-up, and the write guard's rule (PD-17, PD-19).

A workflow is configuration: one YAML file validated into the generated ``Workflow``, checked once
against the role definitions and the schema, so a bad file stops the service before it serves.
``Workflows`` maps each class that names a workflow (or inherits the name) to it.
"""

from collections.abc import Iterable, Sequence
from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import ValidationError
from rdflib import RDF, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.collaboration.services.workflow_checks import (
    by_class,
    by_iri,
    by_name,
    check,
    require_same_workflows,
)
from rdf_persistence.collaboration.services.workflow_guard import (
    SEVERAL,
    Object,
    added,
    replaced,
    values,
)
from rdf_persistence.core.domain.exceptions import (
    Forbidden,
    InvalidBody,
    InvalidWorkflow,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.sparql import Triple, is_absolute_iri
from rdf_persistence.core.services.yaml_files import problems_of, read_mapping, shown
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v


def load_workflow(path: Path) -> Workflow:
    """The workflow in the YAML file ``path``, validated against ``rp_workflow``.

    Raises:
        InvalidWorkflow: The file cannot be read, is not UTF-8 or too deeply nested, is not YAML or
            not a mapping, gives a key twice, or is not a valid workflow (an ``id`` that is not an
            absolute IRI or ends with a slash, a state listed twice, a transition with no roles
            included); the message names the file and the element.
    """
    data = read_mapping(path, "workflow", InvalidWorkflow)
    try:
        workflow = Workflow.model_validate(data)
    except ValidationError as error:
        raise InvalidWorkflow(f"{path}: {problems_of(error, echo_input=True)}") from error
    if problem := workflow_file_problem(workflow):
        raise InvalidWorkflow(f"{path}: {problem}")
    return workflow


def workflow_file_problem(workflow: Workflow) -> str | None:
    """What a valid ``Workflow`` still gets wrong that the schema does not say, or None (PD-31 item 5, PD-32 item 4)."""
    if not is_absolute_iri(workflow.id) or workflow.id.endswith(("/", "#")):
        return (
            f"id {shown(workflow.id)} must be an absolute IRI with none of the characters an IRI "
            'may not hold (as in SPARQL: space, < > " { } | \\ ^ `, control characters), '
            "and no slash or hash at the end"
        )
    states = workflow.workflow_states
    if twice := sorted({s for s in states if states.count(s) > 1}):
        return f"workflow_states lists {shown(twice)} more than once"
    return _transition_problem(workflow)


def _transition_problem(workflow: Workflow) -> str | None:
    """The first transition of ``workflow`` that its file gets wrong, or None."""
    for move in workflow.workflow_transitions or []:
        if not move.transition_roles:
            return f"transition {move.from_state} -> {move.to_state} has no transition_roles"
        if move.clears_assignees and not workflow.assignable:
            return (
                f"transition {move.from_state} -> {move.to_state} sets clears_assignees, "
                "but the workflow is not assignable (set assignable: true)"
            )
    return None


def workflow_of(workflows: "Workflows | None", iri: str, graph: Graph) -> Workflow:
    """The one workflow the stored classes of ``iri`` follow; ``workflows`` may be ``None`` (none).

    Raises:
        InvalidBody: ``iri`` is under no workflow.
        StoredDataInvalid: Its classes follow more than one workflow.
    """
    found = (
        workflows.of_types(graph.objects(URIRef(iri), RDF.type)) if workflows is not None else []
    )
    if not found:
        raise InvalidBody(f"{iri} is not under a workflow")
    if len(found) > 1:
        raise StoredDataInvalid(f"{iri} has classes under more than one workflow")
    return found[0]


class Workflows:
    """The workflows of a service, checked, and the class each one governs."""

    def __init__(
        self,
        definitions: Sequence[Workflow],
        view: SchemaView,
        rules: AccessRules,
        *,
        places: Sequence[str] = (),
    ) -> None:
        """Raise ``InvalidWorkflow``, naming the workflow and the element, when a state, the initial
        state or a transition end is not among the states, a role is not defined, two transitions
        have the same ends, two workflows share a name or an ``id``, a class names a workflow that
        is not given, or two classes with one class IRI name different workflows.

        ``places`` is where each definition came from (``Workflows.from_files`` gives the files);
        without it a definition is labelled by its name.
        """
        labels = [
            f"{places[n]} (workflow {w.workflow_name!r})"
            if n < len(places)
            else f"workflow {w.workflow_name!r}"
            for n, w in enumerate(definitions)
        ]
        self._labels = labels
        self._places = list(places)
        self._by_name = by_name(definitions, labels)
        for workflow, label in zip(definitions, labels, strict=True):
            check(workflow, label, rules)
        self._by_class = by_class(view, self._by_name, places)
        self._by_iri = by_iri(view, self._by_class)

    def require_consistent(self, view: SchemaView, rules: AccessRules) -> None:
        """Check these workflows, built earlier, against ``view`` and ``rules``; read no file.

        Use it for a ``Workflows`` that another part built over a view of its own (the kit does,
        for one it is given). Views are not compared as objects (``load_schema`` and
        ``service_view`` give different ones for one file); the workflow each class and each class
        IRI follows is.

        Raises:
            InvalidWorkflow: A workflow names a role ``rules`` lacks, or a class or a class IRI
                follows another workflow under ``view`` than here, or is in only one of the two
                (the message names it and both workflows, or "none").
        """
        for workflow, label in zip(self._by_name.values(), self._labels, strict=True):
            check(workflow, label, rules)
        rebuilt = by_class(view, self._by_name, self._places)
        require_same_workflows("class", self._by_class, rebuilt)
        require_same_workflows("class IRI", self._by_iri, by_iri(view, rebuilt))

    @classmethod
    def from_files(cls, paths: Sequence[Path], view: SchemaView, rules: AccessRules) -> "Workflows":
        """The workflows in the YAML files ``paths``; an error names the file it came from.

        Raises:
            InvalidWorkflow: A file is no valid workflow (``load_workflow``), or the workflows are
                inconsistent (``Workflows``).
        """
        return cls(
            [load_workflow(path) for path in paths], view, rules, places=[str(p) for p in paths]
        )

    def for_class(self, name: str) -> Workflow | None:
        """The workflow the schema class ``name`` follows, if any."""
        return self._by_class.get(name)

    def definitions(self) -> list[Workflow]:
        """The workflows of the service, sorted by name."""
        return [self._by_name[name] for name in sorted(self._by_name)]

    def followed(self) -> list[tuple[str, Workflow]]:
        """The ``(class name, workflow)`` pairs of the classes that follow a workflow, sorted by class name."""
        return sorted(self._by_class.items(), key=lambda pair: pair[0])

    def for_iri(self, class_iri: str) -> Workflow | None:
        """The workflow the class with IRI ``class_iri`` follows, if any."""
        return self._by_iri.get(URIRef(class_iri))

    async def keep_state(  # noqa: PLR0913 -- the WriteGuard.prepare port's signature
        self,
        session: Session,
        iri: str,
        triples: list[Triple],
        stored: Tracked | None,
        allowed_state: str | None,
        *,
        allowed_assignees: frozenset[str] | None = None,
    ) -> list[Triple]:
        """The triples to write for the root ``iri`` so that a plain write never changes its state or its assignees (PD-19, PD-32 item 1, workflow-assignees D-2).

        S is the workflow of the stored root's types, N that of the written ones. A service with no
        class under a workflow writes as it is, with no query, as does any write with neither S nor N.
        An add (``stored`` is ``None``) reads nothing: under N a state is the initial one, which is
        set when none is written; with no N the triples are the application's own. A replace reads the
        stored types and state in one query: under S it keeps a class under S and, with no state
        written, the stored state (none stays none, PD-22); with no S but an N the aggregate holds
        and writes no state. ``allowed_state`` is the one state this write may set (a transition's).

        The assignees are kept in the same query. An add under a workflow writes none. A replace under
        one: when ``allowed_assignees`` is given it is the exact set to write (empty included, RDF
        cannot tell omitted from empty); else none written puts the stored set back and any set but
        the stored one is refused.

        Raises:
            Forbidden: A set of types names two workflows; the state is not the initial one (add) or
                the stored one (replace) and ``allowed_state`` is not it; an aggregate under a workflow
                loses its class or takes one under another; an aggregate takes a class under a
                workflow and holds or writes a state or assignees; an add names an assignee; a
                replace writes assignees other than the allowed or the stored ones.
        """
        if not self._by_iri:
            return triples
        root = URIRef(iri)
        named = values(triples, root, v.WORKFLOW_STATUS)
        written = self._single(values(triples, root, RDF.type))
        assigned = values(triples, root, v.WORKFLOW_ASSIGNEES)
        if stored is None:
            return added(written, root, triples, named, assigned)
        read = await session.root_values(iri, [RDF.type, v.WORKFLOW_STATUS, v.WORKFLOW_ASSIGNEES])
        held = self._single(read[RDF.type])
        return replaced(
            (held, written),
            root,
            triples,
            (named, read[v.WORKFLOW_STATUS], allowed_state),
            (assigned, read[v.WORKFLOW_ASSIGNEES], allowed_assignees),
        )

    def of_types(self, types: Iterable[Node]) -> list[Workflow]:
        """The distinct workflows the classes with these IRIs follow: none, one, or several (a fault)."""
        found = {
            w.workflow_name: w for t in types if (w := self._by_iri.get(URIRef(str(t)))) is not None
        }
        return list(found.values())

    def _single(self, types: Iterable[Object]) -> Workflow | None:
        found = self.of_types(types)
        if len(found) > 1:
            raise Forbidden(SEVERAL)
        return found[0] if found else None
