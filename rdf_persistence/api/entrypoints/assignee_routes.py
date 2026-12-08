"""The assignee routes of an aggregate: put its assignees, list the changes made to them (split-the-api-kit D-7, D-8).

``AssigneeApi`` serves the ``DocumentApi`` it is given and reaches its kit, its class, ``_response``,
``_require_stored`` and ``_version_of`` through it, as ``WorkflowApi`` does; this module names
``document_api`` for that type only, under ``TYPE_CHECKING`` (D-4's ignored edge). It reaches the
library only through ``ServiceKit`` (D-4, ``toolkit-route-modules``): the gate asks ``read`` and
``Collaboration.assign`` decides who may change the set.
"""

from http import HTTPMethod, HTTPStatus
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, Response
from fastapi.openapi.models import Schema
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints import problems
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    AssigneesRequest,
    AssignmentPage,
    Authorised,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import (
    IF_MATCH,
    accepted_media_type,
    matched_version,
)
from rdf_persistence.api.entrypoints.openapi_components import has_assignable_workflow
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_doc_constants import (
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
from rdf_persistence.api.entrypoints.router import _read, read_model
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.api.services.paging import page_request
from rdf_persistence.core.domain.media import ACCEPT, JSON
from rdf_persistence.schema.services.schema_structure import family_kinds

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi

FAMILY = "assignees"  # the name ``declined_routes`` takes for these routes
ASSIGNMENTS_REFUSAL = (
    "the changes of the assignees are listed oldest first; only limit and offset are taken"
)
ASSIGNABLE_ROUTE = (
    "rp-assignable"  # under the reserved prefix, so no class's rp_path can clash (D-7)
)
ASSIGNABLE_REFUSAL = (
    "the assignable principals are sorted by principal; only limit and offset are taken"
)
ASSIGNABLE_DECIDES = (
    "Lists the principals granted a role or action on the tenant itself who may read it, sorted by "
    "principal, with their roles on the tenant and the name the identity provider gives them, "
    "when it is wired and knows them. It lists candidates: assigning one still checks it."
)
LIBRARY_DECIDES = (
    "The route admits a caller who may read; the library then decides who may change the set: "
    "a caller who may modify the aggregate, an assignee dropping itself, or the holder of a role "
    "on an edge that leaves the aggregate's state, taking the work."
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

        The records and their order are ``Collaboration.assignments``'s own; ``total`` counts all of
        them, taken before the page is cut. The answer is JSON, ``Accept`` is not negotiated.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        paging = page_request(request.query_params.multi_items(), ASSIGNMENTS_REFUSAL)
        iri = checked.checked_target
        async with self._kit.collaboration(checked) as collaboration:
            await self._documents._require_stored(collaboration.session, iri)
            changes = await collaboration.assignments(iri)
        page = AssignmentPage(
            assignments=changes[paging.offset : paging.offset + paging.limit],
            total=len(changes),
            limit=paging.limit,
            offset=paging.offset,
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
        async with self._kit.collaboration(checked) as collaboration:
            await documents._require_stored(collaboration.session, iri)
            await collaboration.assign(iri, wanted.assigned_to, if_version=expected)
        read = await _read(self._kit, documents._cls, caller, access, iri)
        return await documents._response(read, iri, media_type)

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
        documents = self._documents
        access, iri = checked.caller_access, checked.checked_target
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        async with self._kit.collaboration(checked) as collaboration:
            await documents._require_stored(collaboration.session, iri)
            await (collaboration.take(iri) if take else collaboration.drop(iri))
        read = await _read(self._kit, documents._cls, caller, access, iri)
        return await documents._response(read, iri, media_type)


def _self_docs(kit: ServiceKit, cls: ClassDefinition, rp_path: str, *, take: bool) -> RouteDocs:
    """``POST`` or ``DELETE …/{aggregate_id}/assignees/self``: add or remove the caller in the assignees."""
    kinds = family_kinds(kit.view, cls)
    schema = ref(cls.name) if len(kinds) == 1 else Schema(anyOf=[ref(kind.name) for kind in kinds])
    verb = "Take" if take else "Drop"
    return route_options(
        f"{verb} a {cls.name}",
        rp_path,
        (HTTPStatus.OK, success(document_media(schema), versioned=True)),
        (*WRITES, problems.NOT_ACCEPTABLE),
        description=SELF_DECIDES,
    )


def _assign_docs(kit: ServiceKit, cls: ClassDefinition, rp_path: str) -> RouteDocs:
    """``PUT …/{aggregate_id}/assignees``: replace the assignees of the aggregate."""
    kinds = family_kinds(kit.view, cls)
    schema = ref(cls.name) if len(kinds) == 1 else Schema(anyOf=[ref(kind.name) for kind in kinds])
    return route_options(
        f"Assign a {cls.name}",
        rp_path,
        (HTTPStatus.OK, success(document_media(schema), versioned=True)),
        (*WRITES, problems.NOT_ACCEPTABLE, *BODY, problems.PRECONDITION_REQUIRED),
        parameters=[EXPECTED_VERSION],
        request=body(ref(AssigneesRequest.__name__)),
        description=LIBRARY_DECIDES,
    )


def _assignments_docs(cls: ClassDefinition, rp_path: str) -> RouteDocs:
    """``GET …/{aggregate_id}/assignments``: a page of the changes of the assignees, oldest first."""
    return route_options(
        f"The changes of the assignees of a {cls.name}",
        rp_path,
        (HTTPStatus.OK, success(media(ref(AssignmentPage.__name__), JSON))),
        (*AUTHENTICATED, *IN_A_TENANT, problems.BAD_QUERY),  # the answer is JSON: no 406
        parameters=PAGING,
    )


def _assignable_docs() -> RouteDocs:
    """``GET …/{t}/rp-assignable``: a page of the principals of the tenant who may be assigned."""
    return route_options(
        "The principals of a tenant who may be assigned",
        TenantOpenApi.TAG,
        (HTTPStatus.OK, success(media(ref(AssignablePage.__name__), JSON))),
        (*AUTHENTICATED, *IN_A_TENANT, problems.BAD_QUERY),  # the answer is JSON: no 406
        parameters=PAGING,
        description=ASSIGNABLE_DECIDES,
    )


def add_assignable_route(
    router: APIRouter, kit: ServiceKit, gate: Gate, *, declined: frozenset[str] = frozenset()
) -> None:
    """``GET …/{t}/rp-assignable`` when a served class follows an assignable workflow, for a caller who may read the tenant.

    Not mounted when ``declined`` (the consumer's ``declined_routes``) holds ``FAMILY`` (D-6), or when
    no served class follows an assignable workflow, so the assignees are never put.
    """
    if FAMILY in declined or not has_assignable_workflow(kit):
        return

    may_read = Depends(gate.tenant(Action.READ))

    async def assignable_principals(request: Request, access: CallerAccess = may_read) -> Response:
        paging = page_request(request.query_params.multi_items(), ASSIGNABLE_REFUSAL)
        return model_response(await kit.assignable(access, paging.limit, paging.offset))

    _assignable_docs().add_to(
        router,
        f"/{kit.settings.tenant_segment}/{{t}}/{ASSIGNABLE_ROUTE}",
        HTTPMethod.GET,
        assignable_principals,
    )


def add_assignee_routes(  # noqa: PLR0913 - the router, the kit, the gate, the class's api, its member path and rp_path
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
    Neither is mounted when ``declined`` (the consumer's ``declined_routes``) holds ``FAMILY`` (D-11).
    """
    workflow = kit.workflows.for_class(cls.name)
    if workflow is None or FAMILY in declined:
        return
    assignees = AssigneeApi(api)
    may_read = Depends(gate.aggregate(rp_path, Action.READ))
    as_caller = Depends(gate.caller)

    async def assign(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_read
    ) -> Response:
        return await assignees.assign(request, caller, checked)

    async def assignments(request: Request, checked: Authorised = may_read) -> Response:
        return await assignees.assignments(request, checked)

    async def take(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_read
    ) -> Response:
        return await assignees.change_self(request, caller, checked, take=True)

    async def drop(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_read
    ) -> Response:
        return await assignees.change_self(request, caller, checked, take=False)

    if workflow.assignable:
        _assign_docs(kit, cls, rp_path).add_to(
            router, f"{member}/assignees", HTTPMethod.PUT, assign
        )
        for method, handler, taking in (
            (HTTPMethod.POST, take, True),
            (HTTPMethod.DELETE, drop, False),
        ):
            _self_docs(kit, cls, rp_path, take=taking).add_to(
                router, f"{member}/assignees/self", method, handler
            )
    _assignments_docs(cls, rp_path).add_to(
        router, f"{member}/assignments", HTTPMethod.GET, assignments
    )
