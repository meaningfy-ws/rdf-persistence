"""The assignee routes of an aggregate: put its assignees, list the changes made to them (split-the-api-kit D-7, D-8).

``AssigneeApi`` serves the ``DocumentApi`` it is given and reaches its kit, its class, ``_response``
and ``_version_of`` through it, as ``WorkflowApi`` does; this module names
``document_api`` for that type only, under ``TYPE_CHECKING`` (D-4's ignored edge). It reaches the
library only through ``ServiceKit`` (D-4, ``toolkit-route-modules``): the gate asks ``read`` and
``Collaboration.assign`` decides who may change the set.
"""

from collections.abc import Awaitable
from http import HTTPMethod, HTTPStatus
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, Response
from fastapi.openapi.models import Schema
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.exceptions import AppliedUnread
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssigneesRequest,
    AssignmentPage,
    Authorised,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import Need, Scope
from rdf_persistence.api.entrypoints.negotiation import (
    IF_MATCH,
    accepted_media_type,
    matched_version,
)
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_checks import (
    ASSIGNEES,
    follows_workflow,
    has_assignees,
)
from rdf_persistence.api.entrypoints.route_doc_constants import (
    ASSIGNMENTS_DESCRIPTION,
    AUTHENTICATED,
    BODY,
    IN_A_TENANT,
    WRITES,
)
from rdf_persistence.api.entrypoints.route_docs import (
    EXPECTED_VERSION,
    PAGING,
    RouteDocs,
    body,
    document_media,
    media,
    ref,
    route_options,
    success,
)
from rdf_persistence.api.entrypoints.router import read_model
from rdf_persistence.api.entrypoints.surface_around import ASSIGNMENTS_ACTION, assignments_of
from rdf_persistence.api.entrypoints.surface_collaboration import ASSIGN_ACTION, assign_to
from rdf_persistence.api.entrypoints.surface_collaboration import drop as drop_it
from rdf_persistence.api.entrypoints.surface_collaboration import take as take_it
from rdf_persistence.api.entrypoints.surface_writes import Written
from rdf_persistence.core.domain.media import ACCEPT, JSON
from rdf_persistence.schema.services.schema_families import family_kinds

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi

# the gate asks read; ``Collaboration.assign`` then decides who may change the set (D-3)
ASSIGN = Need(Scope.AGGREGATE, ASSIGN_ACTION, extra="; the workflow decides who may change the set")
CHANGE_SELF = Need(Scope.AGGREGATE, ASSIGN_ACTION)
SEE_ASSIGNMENTS = Need(Scope.AGGREGATE, ASSIGNMENTS_ACTION)
LIBRARY_DECIDES = (
    "Replaces its assignees with the body's principals, with `If-Match`. On every class under an "
    "assignable workflow, unless `declined_routes` names `assignees`. The library decides who may "
    "change the set: a caller who may modify the aggregate, an assignee dropping itself, or the "
    "holder of a role on an edge that leaves the aggregate's state, taking the work."
)
SELF_DECIDES = (
    "Adds (POST) or removes (DELETE) the caller in the aggregate's assignees; the body is empty and "
    "If-Match is not read. " + LIBRARY_DECIDES
)


class AssigneeApi:
    """The assignees routes of one class of the schema."""

    def __init__(self, documents: "DocumentApi") -> None:
        self._documents = documents
        self._kit = documents._kit

    async def assignments(self, request: Request, checked: Authorised) -> Response:
        """One page of the changes of the assignees of the aggregate ``checked`` names, oldest first.

        The page is ``assignments_of``'s. The answer is JSON, ``Accept`` is not negotiated.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        page = await assignments_of(
            self._kit,
            self._kit.caller_of(checked),
            checked.caller_access.tenant,
            checked.checked_target,
            request.query_params.multi_items(),
            access=checked.caller_access,
            cls=self._documents._cls,
        )
        return model_response(page)

    async def assign(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Make the body's principals the assignees of the aggregate ``checked`` names, if ``If-Match`` is current.

        Who may change the set, and the principals' checks, are ``Collaboration.assign``'s own;
        the route asks only ``read`` and answers the document as a read renders it, with its new
        ``ETag``.

        Raises:
            NotAcceptable: ``Accept`` names none of the seven representations of an aggregate
                (JSON, JSON-LD, Turtle, N-Triples, N-Quads, TriG, RDF/XML), which the answer
                is negotiated among as a read's is.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        documents = self._documents
        access, iri = checked.caller_access, checked.checked_target
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        expected = await matched_version(
            request.headers.get(IF_MATCH),
            documents._version_of(caller, access, iri),
        )
        wanted = await read_model(request, AssigneesRequest, self._kit.max_body_bytes)
        principals, cls = wanted.assigned_to, documents._cls
        change = assign_to(
            self._kit, caller, access.tenant, iri, expected, principals, access=access, cls=cls
        )
        return await self._answered(change, media_type)

    async def change_self(
        self, request: Request, caller: VerifiedCaller, checked: Authorised, *, take: bool
    ) -> Response:
        """Add (``take``) or remove the caller in the assignees of the aggregate ``checked`` names.

        No body and no ``If-Match``: ``Collaboration.take`` and ``drop`` read the set and store the
        change, once more after a lost race. The answer is the ``PUT``'s: the document as a read
        renders it, with its new ``ETag`` (the held one when the set already was as asked).

        Raises:
            NotAcceptable: ``Accept`` names none of the seven representations of an aggregate;
                nothing is stored.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        access, iri, cls = checked.caller_access, checked.checked_target, self._documents._cls
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        act = take_it if take else drop_it
        change = act(self._kit, caller, access.tenant, iri, access=access, cls=cls)
        return await self._answered(change, media_type)

    async def _answered(self, change: Awaitable[Written], media_type: str) -> Response:
        """The document as ``change`` left it; the read's own error when the read after it failed."""
        try:
            written = await change
        except AppliedUnread as unread:
            assert unread.__cause__ is not None, "it is raised from the read's error"
            raise unread.__cause__  # noqa: B904 -- the read's own error, with the cause it has
        return await self._documents._response(written.stored, written.iri, media_type)


def _self_docs(
    kit: ServiceKit, cls: ClassDefinition, rp_path: str, need: Need, *, take: bool
) -> RouteDocs:
    """``POST`` or ``DELETE …/{aggregate_id}/assignees/self``: add or remove the caller in the assignees."""
    kinds = family_kinds(kit.view, cls)
    schema = ref(cls.name) if len(kinds) == 1 else Schema(anyOf=[ref(kind.name) for kind in kinds])
    verb = "Take" if take else "Drop"
    return route_options(
        f"{verb} a {cls.name}",
        rp_path,
        (HTTPStatus.OK, success(document_media(schema), versioned=True)),
        (*WRITES, problem_kinds.NOT_ACCEPTABLE),
        need=need,
        description=SELF_DECIDES,
    )


def _assign_docs(kit: ServiceKit, cls: ClassDefinition, rp_path: str, need: Need) -> RouteDocs:
    """``PUT …/{aggregate_id}/assignees``: replace the assignees of the aggregate."""
    kinds = family_kinds(kit.view, cls)
    schema = ref(cls.name) if len(kinds) == 1 else Schema(anyOf=[ref(kind.name) for kind in kinds])
    return route_options(
        f"Assign a {cls.name}",
        rp_path,
        (HTTPStatus.OK, success(document_media(schema), versioned=True)),
        (*WRITES, problem_kinds.NOT_ACCEPTABLE, *BODY, problem_kinds.PRECONDITION_REQUIRED),
        need=need,
        parameters=[EXPECTED_VERSION],
        request=body(ref(AssigneesRequest.__name__)),
        description=LIBRARY_DECIDES,
    )


def _assignments_docs(cls: ClassDefinition, rp_path: str, need: Need) -> RouteDocs:
    """``GET …/{aggregate_id}/assignments``: a page of the changes of the assignees, oldest first."""
    return route_options(
        f"The changes of the assignees of a {cls.name}",
        rp_path,
        (HTTPStatus.OK, success(media(ref(AssignmentPage.__name__), JSON))),
        (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY),  # the answer is JSON: no 406
        need=need,
        parameters=PAGING,
        description=ASSIGNMENTS_DESCRIPTION,
    )


def add_assignee_routes(  # noqa: PLR0913 -- the router, the kit, the gate, the class's api, its member path and rp_path
    router: APIRouter,
    kit: ServiceKit,
    gate: Gate,
    cls: ClassDefinition,
    api: "DocumentApi",
    member: str,
    rp_path: str,
    *,
    declined: frozenset[str] = frozenset(),
) -> None:
    """``GET …/{aggregate_id}/assignments`` for a class under a workflow, and ``PUT …/assignees`` when that workflow is assignable.

    The gate is ``read`` for both: ``Collaboration.assign`` decides who may change the set (D-3).
    Neither is mounted when ``declined`` (the consumer's ``declined_routes``) holds ``ASSIGNEES`` (D-11).
    """
    if ASSIGNEES in declined or not follows_workflow(kit, cls):
        return
    assignees = AssigneeApi(api)
    may_assign = Depends(gate.need(ASSIGN, rp_path))
    may_read = Depends(gate.need(CHANGE_SELF, rp_path))
    may_see = Depends(gate.need(SEE_ASSIGNMENTS, rp_path))
    as_caller = Depends(gate.caller)

    async def assign(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_assign
    ) -> Response:
        return await assignees.assign(request, caller, checked)

    async def assignments(request: Request, checked: Authorised = may_see) -> Response:
        return await assignees.assignments(request, checked)

    async def take(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_read
    ) -> Response:
        return await assignees.change_self(request, caller, checked, take=True)

    async def drop(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_read
    ) -> Response:
        return await assignees.change_self(request, caller, checked, take=False)

    if has_assignees(kit, cls):
        _assign_docs(kit, cls, rp_path, ASSIGN).add_to(
            router, f"{member}/assignees", HTTPMethod.PUT, assign
        )
        for method, handler, taking in (
            (HTTPMethod.POST, take, True),
            (HTTPMethod.DELETE, drop, False),
        ):
            _self_docs(kit, cls, rp_path, CHANGE_SELF, take=taking).add_to(
                router, f"{member}/assignees/self", method, handler
            )
    _assignments_docs(cls, rp_path, SEE_ASSIGNMENTS).add_to(
        router, f"{member}/assignments", HTTPMethod.GET, assignments
    )
