"""Assignments: the one write that changes who an aggregate is assigned to, and the activities it leaves (workflow-assignees D-3, D-4).

An assignment replaces the set of assignees of an aggregate under an assignable workflow. Who may
make it is decided here, not by the guard of the session: ``modify``, or the right of an assignee to
drop itself, or of a holder of a role on an edge that leaves the current state to take the work. The
aggregate and the record of the change (an ``Assignment``) are written in one transaction.
``Collaboration`` hands ``assign`` and ``assignments`` over to it.
"""

import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import NamedTuple, cast

from linkml_runtime.utils.schemaview import SchemaView
from opentelemetry.trace import Status, StatusCode
from opentelemetry.util.types import AnyValue
from pydantic import ValidationError
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_workflow import Assignment, Workflow
from rdf_persistence.collaboration.services.aggregate_activities import (
    activities_about,
    assignment_record,
)
from rdf_persistence.collaboration.services.toolkit_writes import trusted_transaction
from rdf_persistence.collaboration.services.workflows import (
    Workflows,
    assignees_of,
    current_state,
    state_iri,
    with_root_values,
    workflow_of,
)
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra, traced
from rdf_persistence.core.domain.exceptions import (
    Conflict,
    Forbidden,
    InvalidBody,
    InvalidIri,
    KeyConflict,
    NotFound,
    RuleRefusal,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.sparql import Triple, is_absolute_iri
from rdf_persistence.core.services.yaml_files import SHOWN
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.write_request import changed_text
from rdf_persistence.schema.services import vocabulary as v

log = logging.getLogger(__name__)

ASSIGNMENT_CLASS = "Assignment"
# what leaves one root in the release, with no retry (assignee-release-hardening D-4)
_ROOT_REFUSALS = (
    Forbidden,
    InvalidBody,
    ValidationError,
    InvalidIri,
    StoredDataInvalid,
    RuleRefusal,
)

AccessOf = Callable[[str], Awaitable[CallerAccess]]


class Assignments:
    """What a caller may ask of the assignees of the aggregates of a tenant."""

    def __init__(  # noqa: PLR0913 -- the collaborators of one tenant's session, wired by Collaboration
        self,
        session: Session,
        *,
        view: SchemaView,
        policy: AccessPolicy,
        mapper: Mapper,
        caller: VerifiedCaller,
        access: CallerAccess,
        workflows: Workflows | None,
        access_of: AccessOf | None = None,
    ) -> None:
        self._session = session
        self._view = view
        self._policy = policy
        self._mapper = mapper
        self._caller = caller
        self._access = access
        self._workflows = workflows
        self._access_of = access_of

    async def assign(
        self,
        iri: str,
        principals: list[str],
        *,
        if_version: str,
        command: Assignment | None = None,
    ) -> str:
        """Make ``principals`` the assignees of the aggregate ``iri``, if it still has ``if_version``;
        returns its new version, or ``if_version``'s own when the set is the stored one.

        The set is replaced as a whole, the empty one included. The change is stored with its
        activity, an ``Assignment`` (who, when, the principals added and those released), kept when
        the aggregate is deleted. ``command`` is the ``Assignment`` to store (a consumer's
        subclass, say); the aggregate and the principals it carries are overwritten by the computed
        ones. ``modify`` decides who may change the set; an assignee may also drop itself, and the
        holder of a role on an edge that leaves the current state may take the work.

        Raises:
            LookupError: The schema does not import the module rp_workflow, or a principal other
                than the caller is added and no reader of their access is wired.
            NotFound: The caller can see nothing of ``iri``, or ``iri`` has no graph.
            Forbidden: The caller may see ``iri`` but not read it; ``modify`` is prohibited on it;
                or the change is not one the caller may make.
            Conflict: The version of ``iri`` is not ``if_version`` (checked first, so it hides every
                refusal below it), or ``iri`` was removed meanwhile; nothing was stored.
            InvalidBody: A principal is not an absolute IRI; ``iri`` is under no workflow, or its
                workflow is not assignable and ``principals`` is not empty; or an added principal
                may not read ``iri`` (the first is named).
            StoredDataInvalid: ``iri`` holds more than one state, or classes under more than one
                workflow; nothing was stored.
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        if self._policy.prohibits(self._caller, self._access, iri, Action.MODIFY):
            raise Forbidden("modify is prohibited")
        graph, _, held = await self._session.stored_graph(iri)
        if held != if_version:  # the caller read an older state: say so before anything about it
            raise Conflict(changed_text(iri, held), iris=(iri,))
        wanted = set(principals)
        for principal in sorted(wanted):
            if not is_absolute_iri(principal):
                raise InvalidBody(f"{principal[:SHOWN]!r} is not an absolute IRI")
        workflow = workflow_of(self._workflows, iri, graph)
        if wanted and not workflow.assignable:
            raise InvalidBody(f"the workflow {workflow.workflow_name} is not assignable")
        stored = assignees_of(graph, iri)
        added, removed = wanted - stored, stored - wanted
        if not added and not removed:
            return held
        self._require_authority(iri, graph, workflow, added, removed)
        await self._require_readers(iri, added)
        return await self._store(
            iri, graph, if_version, assignment_record(iri, command, added, removed)
        )

    async def change_self(self, iri: str, *, take: bool) -> str:
        """Add the caller to the assignees of ``iri`` (``take``) or remove it, and return the new version.

        The set is computed here from the stored one, so the caller needs no version: ``assign``
        decides, with the version just read. After a lost race it reads again and tries once more;
        a second loss propagates. A set that is already as wanted stores nothing and returns the
        version held.

        Raises:
            The ``Raises`` of ``assign``; ``Conflict`` when the version changed twice running.
        """
        self._require_module()
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        me = self._caller.principal
        for attempt in range(2):  # one retry after a lost race
            graph, _, held = await self._session.stored_graph(iri)
            stored = assignees_of(graph, iri)
            wanted = stored | {me} if take else stored - {me}
            try:
                return await self.assign(iri, sorted(wanted), if_version=held)
            except Conflict:
                if attempt:
                    raise
        raise AssertionError("unreachable")  # pragma: no cover

    async def assignments(self, iri: str) -> list[Assignment]:
        """The changes of the assignees of the aggregate ``iri``, oldest first, ties by IRI.

        A change whose aggregate was deleted is kept in the provenance graph and returned by no
        call; an aggregate added again at the same IRI shows the old changes.

        Raises:
            LookupError: The schema does not import the module rp_workflow.
            NotFound: The caller can see nothing of ``iri``, or ``iri`` has no graph.
            Forbidden: The caller may see ``iri`` but not read it.
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        if not await self._session.heads([iri]):  # an aggregate that is not stored has no changes
            raise NotFound(f"no graph for {iri}")
        return await activities_about(self._session, self._mapper, Assignment, v.ASSIGNMENT, iri)

    async def release_unreadable(self) -> None:
        """Release, on every aggregate under a workflow, the assignees who may no longer read it.

        Every assignee is tested against the access record the object was built with: the whole
        record of the tenant (every principal's grants and prohibitions), taken after a change of
        grants; no query is made to test it. Each root that loses assignees is stored with an
        ``Assignment`` naming them as released and the caller of the session as its agent. The
        caller is not checked: this is a system act after the grants changed. A root that is
        refused, or that stays in conflict after one more try, is logged and left, and the release
        goes on with the next; a root deleted meanwhile is skipped. Anything else stops the
        release. It runs in one span, ``rp.assignees.release``, which ends in error when a root
        was left or the release stopped. Running it again changes nothing.

        Raises:
            LookupError: The schema does not import the module rp_workflow.
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store failed; the roots after the failing one are not tried.
        """
        self._require_module()
        workflows = self._workflows
        if workflows is None:
            return
        context = LogContext(step="release-assignees", tenant_id=self._access.tenant)
        with traced("rp.assignees.release", context) as span:
            first_left: str | None = None
            scanned = await self._session.graphs_with(v.WORKFLOW_ASSIGNEES)
            for iri, graph in sorted(scanned.items()):
                if workflows.of_types(graph.objects(URIRef(iri), RDF.type)) and self._unreadable(
                    iri, graph
                ):
                    # the scan's graph answers "is there anything to release"; _release_root reads the root again
                    left = await self._release_root(iri)
                    first_left = first_left or left
            if first_left is not None:
                failed = LogContext(step=context.step, error_type=first_left)
                span.set_attributes(cast(Mapping[str, AnyValue], log_extra(failed)))
                span.set_status(Status(StatusCode.ERROR))

    def _unreadable(self, iri: str, graph: Graph) -> set[str]:
        """The assignees of ``iri`` in ``graph`` who may not read it by the access of this object."""
        return {
            principal
            for principal in assignees_of(graph, iri)
            if not self._policy.may(
                VerifiedCaller(principal=principal, global_roles=[]),
                self._access,
                iri,
                Action.READ,
            )
        }

    async def _release_root(self, iri: str) -> str | None:
        """Store ``iri`` without the assignees who may not read it; once more after a conflict.

        Returns ``None`` when the root is released, was released meanwhile or is gone, else the
        ``error.type`` that left it (logged as a WARNING, without a traceback: a validator's text
        can quote tenant data). A ``KeyConflict`` is no lost race, so it is not retried. What is
        not a refusal of this root (a store that is gone, a bug) propagates and stops the release.
        """
        reason = ""
        for _attempt in range(2):  # one retry after a lost race
            try:
                # the scan's graph and this fresh one can differ: the answer on this one is what is stored
                graph, _, version = await self._session.stored_graph(iri)
                dropped = self._unreadable(iri, graph)
                if dropped:  # else released meanwhile
                    record = assignment_record(iri, None, set(), dropped)
                    await self._store(iri, graph, version, record, by_verb=False)
                return None
            except NotFound:  # deleted since the scan: nothing to release
                return None
            except KeyConflict as error:
                reason = error_type(error)
                break
            except Conflict as error:
                reason = error_type(error)
            except _ROOT_REFUSALS as error:
                reason = error_type(error)
                break
        log.warning(
            "left the assignees of an aggregate that lost its readers",
            extra=log_extra(LogContext(step="release-assignees", resource=iri, error_type=reason)),
        )
        return reason

    def _require_module(self) -> None:
        if self._view.get_class(ASSIGNMENT_CLASS) is None:
            raise LookupError("the schema does not import the module rp_workflow")

    def _require_authority(
        self, iri: str, graph: Graph, workflow: Workflow, added: set[str], removed: set[str]
    ) -> None:
        """``modify``, or the caller dropping itself, or taking the work with a role on a leaving edge; an agent needs ``modify`` in its ceiling for each (DD-18)."""
        self._policy.within_ceiling(self._caller, Action.MODIFY)
        if self._policy.may(self._caller, self._access, iri, Action.MODIFY):
            return
        if not added and removed == {self._caller.principal}:
            return
        if added == {self._caller.principal} and not removed:
            current = current_state(workflow, iri, graph)
            held = self._policy.roles(self._caller, self._access, iri)
            if any(
                state_iri(workflow, e.from_state) == current and set(e.transition_roles) & held
                for e in workflow.workflow_transitions or []
            ):
                return
        raise Forbidden("the caller may not make this change of assignees")

    async def _require_readers(self, iri: str, added: set[str]) -> None:
        """Each added principal, but the caller, may read ``iri`` by its stored grants (D-4)."""
        others = sorted(added - {self._caller.principal})
        if not others:
            return
        access_of = self._access_of
        if access_of is None:
            raise LookupError("no access reader is wired for assignees")
        for principal in others:
            access = await access_of(principal)
            reader = VerifiedCaller(principal=principal, global_roles=[])
            if not self._policy.may(reader, access, iri, Action.READ):
                raise InvalidBody(f"{principal[:SHOWN]!r} may not read {iri}")

    async def _store(
        self, iri: str, graph: Graph, version: str, record: Assignment, *, by_verb: bool = True
    ) -> str:
        """Store ``iri``, read at ``version`` in ``graph``, with the ``record`` of its change.

        The set written is the stored one, plus the principals the record assigns, less those it releases.
        """
        wanted = (assignees_of(graph, iri) | set(record.assigned_principals or ())) - set(
            record.released_principals or ()
        )
        served = self._mapper.served(record)
        opened = (  # the release is a system act: only a caller's assignment is a verb's block
            trusted_transaction(self._session, "assign", served=served)
            if by_verb
            else self._session.transaction(served=served)
        )
        async with opened as transaction:
            transaction._allow_assignees(iri, frozenset(wanted))
            return await transaction.replace_graph(iri, _assigned(iri, graph, wanted), version)


class Assignable(NamedTuple):
    """A principal who may be assigned in a tenant, with the sorted names of its roles on the tenant."""

    principal: str
    roles: list[str]


def assignable_principals(
    access: CallerAccess, policy: AccessPolicy, tenant: str
) -> list[Assignable]:
    """The principals sorted by IRI that hold a grant on ``tenant`` itself and may read it by the whole ``access`` record.

    A grant on an aggregate lists nobody; a read prohibition removes the principal; a direct-action
    grant names no role (``roles`` is empty for a principal that holds none by role).
    """
    held: dict[str, set[str]] = {}
    for grant in access.grants or []:
        if grant.target == tenant:
            held.setdefault(grant.assignee, set()).update([grant.role] if grant.role else [])
    return [
        Assignable(principal, sorted(roles))
        for principal, roles in sorted(held.items())
        if policy.may(
            VerifiedCaller(principal=principal, global_roles=[]), access, tenant, Action.READ
        )
    ]


def _assigned(iri: str, graph: Graph, wanted: set[str]) -> list[Triple]:
    """The stored triples with the assignees ``wanted`` in place of the ones held."""
    root = URIRef(iri)
    return with_root_values(
        graph,
        iri,
        {v.WORKFLOW_ASSIGNEES},
        [(root, v.WORKFLOW_ASSIGNEES, URIRef(p)) for p in sorted(wanted)],
    )
