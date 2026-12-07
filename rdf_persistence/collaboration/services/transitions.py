"""Transitions: the one write that changes the state of an aggregate, and the activities it leaves (PD-15, PD-20 to PD-22; message-bus PD-11).

A transition moves an aggregate along an edge of its workflow. Who may make it is decided by the
roles on the edge, not by ``modify``; the aggregate and the comment that goes with it are written in
one transaction, whose activity is the ``Transition``. ``Transitions`` holds one ``Session`` and the caller it acts for;
``Collaboration`` hands ``transition`` and ``transitions`` over to it.
"""

from collections.abc import Collection

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment, Motivation
from rdf_persistence.collaboration.domain.generated.rp_workflow import (
    Transition,
    Workflow,
    WorkflowTransition,
)
from rdf_persistence.collaboration.services.aggregate_activities import (
    activities_about,
    activity_record,
)
from rdf_persistence.collaboration.services.toolkit_writes import mint_iri, trusted_transaction
from rdf_persistence.collaboration.services.workflows import (
    Workflows,
    assignees_of,
    current_state,
    state_iri,
    with_root_values,
    workflow_of,
)
from rdf_persistence.core.domain.exceptions import Conflict, Forbidden, InvalidBody, NotFound
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.core.services.yaml_files import SHOWN
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.write_request import changed_text
from rdf_persistence.schema.services import vocabulary as v

TRANSITION_CLASS = "Transition"
COMMENT = "Comment"


class Transitions:
    """What a caller may ask of the workflows of a tenant."""

    def __init__(
        self,
        session: Session,
        *,
        view: SchemaView,
        policy: AccessPolicy,
        iris: Iris,
        mapper: Mapper,
        caller: VerifiedCaller,
        access: CallerAccess,
        workflows: Workflows | None,
    ) -> None:
        self._session = session
        self._view = view
        self._policy = policy
        self._iris = iris
        self._mapper = mapper
        self._caller = caller
        self._access = access
        self._workflows = workflows

    async def transition(
        self,
        iri: str,
        to: str,
        *,
        if_version: str,
        comment: str | None = None,
        command: Transition | None = None,
    ) -> str:
        """Move the aggregate ``iri`` to the state named ``to``, if it still has ``if_version``;
        returns its new version.

        The state and, with ``comment``, a comment in the thread of ``iri`` for everyone who reads
        it, are stored in one request, and that request's activity is the move: a ``Transition``
        (who, when, from and to), kept when the aggregate is deleted. ``command`` is the
        ``Transition`` to store (a consumer's subclass, say; none: a new one); the states and the
        comment it carries are overwritten by the computed ones. The roles on the edge decide who
        may make the move; a Prohibition of ``modify`` freezes the aggregate.

        Raises:
            LookupError: The schema does not import the module rp_workflow.
            NotFound: The caller can see nothing of ``iri``, or ``iri`` has no graph.
            Forbidden: The caller may see ``iri`` but not read it; ``modify`` is prohibited on it;
                ``annotate`` is prohibited on it and a comment that is not blank is given; or none
                of the roles on the edge is the caller's.
            InvalidBody: ``iri`` is under no workflow; or the edge needs a comment and ``comment``
                is none or blank.
            Conflict: The version of ``iri`` is not ``if_version`` (checked first, so it hides every
                refusal below it), or ``iri`` was removed meanwhile; or the workflow has no edge from
                the current state to ``to``, or ``to`` is no state of it (a stored state the file no
                longer lists has none); nothing was stored.
            StoredDataInvalid: ``iri`` holds more than one state, or classes under more than one
                workflow; nothing was stored.
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        comment = comment if comment and comment.strip() else None  # a blank one is none
        self._policy.within_ceiling(
            self._caller, Action.MODIFY
        )  # an agent acts within its ceiling (DD-18)
        if comment:
            self._policy.within_ceiling(self._caller, Action.ANNOTATE)
        if self._policy.prohibits(self._caller, self._access, iri, Action.MODIFY):
            raise Forbidden("modify is prohibited")
        if comment and self._policy.prohibits(self._caller, self._access, iri, Action.ANNOTATE):
            raise Forbidden("annotate is prohibited")
        graph, _, held = await self._session.stored_graph(iri)
        if held != if_version:  # the caller read an older state: say so before anything about it
            raise Conflict(changed_text(iri, held), iris=(iri,))
        workflow = workflow_of(self._workflows, iri, graph)
        current = current_state(workflow, iri, graph)
        edge = self._edge(workflow, iri, current, to, assignees_of(graph, iri))
        if edge.comment_required and comment is None:
            raise InvalidBody(f"the move to {to} needs a comment")
        return await self._store(iri, graph, workflow, current, edge, comment, if_version, command)

    async def transitions(self, iri: str) -> list[Transition]:
        """The moves of the aggregate ``iri``, oldest first, ties by IRI.

        A move whose aggregate was deleted is kept in the provenance graph and returned by no call;
        an aggregate added again at the same IRI shows the old moves.

        Raises:
            LookupError: The schema does not import the module rp_workflow.
            NotFound: The caller can see nothing of ``iri``, or ``iri`` has no graph.
            Forbidden: The caller may see ``iri`` but not read it.
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        if not await self._session.heads([iri]):  # an aggregate that is not stored has no moves
            raise NotFound(f"no graph for {iri}")
        return await activities_about(self._session, self._mapper, Transition, v.TRANSITION, iri)

    async def roles_held(self, iri: str) -> frozenset[str]:
        """The roles the caller holds on ``iri``; a role that needs a relation counts for an assignee only (D-9).

        The root's assignees are read only when a grant of the caller names such a role.

        Raises:
            NotFound: The caller can see nothing of ``iri``.
            Forbidden: The caller may see ``iri`` but not read it.
        """
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        assigned: set[str] = set()
        if self._policy.holds_relation_role(self._caller, self._access, iri):
            read = await self._session.root_values(iri, [v.WORKFLOW_ASSIGNEES])
            assigned = {str(o) for o in read[v.WORKFLOW_ASSIGNEES]}
        relations = self._relations(assigned)
        return frozenset(self._policy.roles(self._caller, self._access, iri, relations=relations))

    def _relations(self, assigned: Collection[str]) -> frozenset[RelationCondition]:
        """``{assignee}`` when the caller is among ``assigned``, else nothing."""
        return (
            frozenset({RelationCondition.ASSIGNEE})
            if self._caller.principal in assigned
            else frozenset()
        )

    def _require_module(self) -> None:
        if self._view.get_class(TRANSITION_CLASS) is None:
            raise LookupError("the schema does not import the module rp_workflow")

    def _edge(
        self, workflow: Workflow, iri: str, current: str, to: str, assigned: Collection[str]
    ) -> WorkflowTransition:
        """The edge from ``current`` to the state ``to`` that the caller may take; ``assigned`` are the root's assignees."""
        if to not in workflow.workflow_states:
            raise Conflict(
                f"{to[:SHOWN]!r} is an unknown state of the workflow {workflow.workflow_name}"
            )
        edge = next(
            (
                e
                for e in workflow.workflow_transitions or []
                if state_iri(workflow, e.from_state) == current and e.to_state == to
            ),
            None,
        )
        if edge is None:
            raise Conflict(f"the workflow has no transition from {current} to {to}")
        held = self._policy.roles(
            self._caller, self._access, iri, relations=self._relations(assigned)
        )
        if not set(edge.transition_roles) & held:
            raise Forbidden(f"the move to {to} needs one of the roles {edge.transition_roles}")
        return edge

    async def _store(
        self,
        iri: str,
        graph: Graph,
        workflow: Workflow,
        current: str,
        edge: WorkflowTransition,
        comment: str | None,
        if_version: str,
        command: Transition | None,
    ) -> str:
        entered = state_iri(workflow, edge.to_state)
        posted = self._mint(COMMENT) if comment else None
        released = sorted(assignees_of(graph, iri)) if edge.clears_assignees else []
        record = activity_record(  # the slots the toolkit fills, over any a command carries (D-3)
            Transition,
            command,
            used_resource=iri,
            from_state_iri=current,
            to_state_iri=entered,
            transition_comment=posted,
            released_principals=released or None,
        )
        models: list[Comment] = []
        if comment:
            models.append(
                Comment(
                    id=str(posted),
                    has_target=iri,
                    body_value=comment,
                    motivated_by=Motivation.COMMENTING,
                    from_state_iri=current,
                    to_state_iri=entered,
                )
            )
        served = self._mapper.served(record)
        async with trusted_transaction(self._session, "transition", served=served) as transaction:
            transaction._allow_state(iri, entered)
            if released:
                transaction._allow_assignees(iri, frozenset())
            version = await transaction.replace_graph(
                iri, _moved(iri, graph, entered, clear=bool(released)), if_version
            )
            for model in models:
                await transaction.add_graph(model.id, self._mapper.to_triples(model))
        return version

    def _mint(self, class_name: str) -> str:
        return mint_iri(self._view.get_class(class_name), self._iris, self._access.tenant)


def _moved(iri: str, graph: Graph, entered: str, *, clear: bool = False) -> list[Triple]:
    """The stored triples with the state ``entered`` in place of the one held, and, with ``clear``, no assignee."""
    dropped = {v.WORKFLOW_STATUS, v.WORKFLOW_ASSIGNEES} if clear else {v.WORKFLOW_STATUS}
    return with_root_values(
        graph, iri, dropped, [(URIRef(iri), v.WORKFLOW_STATUS, URIRef(entered))]
    )
