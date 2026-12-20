"""The release of assignees who may no longer read what they are assigned to (assignee-release-hardening)."""

import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import cast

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
from rdf_persistence.collaboration.domain.generated.rp_workflow import Assignment
from rdf_persistence.collaboration.services.workflow_states import assignees_of
from rdf_persistence.collaboration.services.workflows import Workflows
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
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.provenance.services.activity_reads import activity_record
from rdf_persistence.schema.services import vocabulary as v

# what leaves one root in the release, with no retry (assignee-release-hardening D-4)
_ROOT_REFUSALS = (
    Forbidden,
    InvalidBody,
    ValidationError,
    InvalidIri,
    StoredDataInvalid,
    RuleRefusal,
)

# the face's ``_store``, bound: (iri, graph, version, record, by_verb=...) -> the new version
Store = Callable[..., Awaitable[str]]


def assignment_record(
    iri: str, command: Assignment | None, added: set[str], removed: set[str]
) -> Assignment:
    """The ``Assignment`` of a change of the assignees of ``iri``: the principals added and released.

    Here, not in ``provenance``: ``Assignment`` is a collaboration class, which provenance may not import."""
    return activity_record(
        Assignment,
        command,
        used_resource=iri,
        assigned_principals=sorted(added) or None,
        released_principals=sorted(removed) or None,
    )


class AssigneeRelease:
    """The release of the assignees of a tenant who may not read their aggregate."""

    def __init__(  # noqa: PLR0913 -- what one release needs, wired by Assignments
        self,
        session: Session,
        *,
        policy: AccessPolicy,
        access: CallerAccess,
        workflows: Workflows | None,
        store: Store,
        log: logging.Logger,
    ) -> None:
        self._session = session
        self._policy = policy
        self._access = access
        self._workflows = workflows
        self._store = store
        self._log = log

    async def run(self) -> None:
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
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store failed; the roots after the failing one are not tried.
        """
        workflows = self._workflows
        if workflows is None:
            return
        context = LogContext(step="release-assignees", tenant_id=self._access.tenant)
        with traced("rp.assignees.release", context) as span:
            first_left: str | None = None
            scanned = await self._session.graphs_with(v.WORKFLOW_ASSIGNEES)
            for iri, graph in sorted(scanned.items()):
                if workflows.of_types(graph.objects(URIRef(iri), RDF.type)) and self.unreadable(
                    iri, graph
                ):
                    # the scan's graph answers "is there anything to release"; release_root reads the root again
                    left = await self.release_root(iri)
                    first_left = first_left or left
            if first_left is not None:
                failed = LogContext(step=context.step, error_type=first_left)
                span.set_attributes(cast(Mapping[str, AnyValue], log_extra(failed)))
                span.set_status(Status(StatusCode.ERROR))

    def unreadable(self, iri: str, graph: Graph) -> set[str]:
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

    async def release_root(self, iri: str) -> str | None:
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
                dropped = self.unreadable(iri, graph)
                if dropped:  # else released meanwhile
                    record: Assignment = assignment_record(iri, None, set(), dropped)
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
        self._log.warning(
            "left the assignees of an aggregate that lost its readers",
            extra=log_extra(LogContext(step="release-assignees", resource=iri, error_type=reason)),
        )
        return reason
