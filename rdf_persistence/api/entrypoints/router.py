"""The generic router's face and its tenant routes (PD-13, PD-14).

The face is what the route modules share: ``limited_body``, ``read_model`` and the readers of an
aggregate's version. The document, reach, workflow and aggregate routes are in ``document_api``,
``reach_api``, ``workflow_routes`` and ``aggregate_routes``; the router itself is built in
``route_assembly`` and the queries of the reach routes are in ``reach_queries``. This module imports no
route module, so ``prefix_routes`` imports ``read_model`` from it at the top.

The routes are built when the service is installed, from the schema as it is then: a class added to the
model and a restart add its routes. Each route names the action it needs (PD-9); the access check runs
as a dependency, so a refused request never reaches the route's own code. Writes carry the version
of what they replace in ``If-Match`` (428 without, 409 when stale).
"""

import json
import logging
from collections.abc import Awaitable, Callable
from http import HTTPMethod, HTTPStatus
from typing import Protocol

from fastapi import APIRouter, Depends, Request, Response
from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    LabelUpdate,
    TenantCreate,
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
    WriteResult,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import (
    IF_MATCH,
    RECORD_ETAG,
    accepted_listing_type,
    etag_of,
    matched_version,
    request_media_type,
)
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.core.domain.exceptions import (
    CommitTooLarge,
    InvalidBody,
    PayloadTooLarge,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import (
    ACCEPT,
    CONTENT_LENGTH,
    CONTENT_TYPE,
    JSON,
)
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.persistence.services.listing import page_request
from rdf_persistence.schema.services.schema_structure import (
    is_service_written,
    stored_file_class,
)
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary

log = logging.getLogger(__name__)

TRANSACTIONS_ROUTE = "rp-transactions"


class RootDocuments(Protocol):
    """What ``TenantApi`` asks of the tenant root's ``DocumentApi``, which ``route_assembly`` builds and passes in."""

    async def read(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess, iri: str
    ) -> Response: ...

    async def replace(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess, iri: str
    ) -> Response: ...


def _last_segment(path_or_iri: str) -> str:
    return path_or_iri.rstrip("/").rsplit("/", 1)[-1]


def _media_type_of(operation: WriteOperation) -> str | None:
    """The media type string of an operation's body, as the model carries its enum values (D-7); none when absent."""
    return None if operation.content_type is None else str(operation.content_type)


async def limited_body(request: Request, limit: int) -> bytes:
    """The body of the request, if it is at most ``limit`` bytes.

    A ``Content-Length`` over the limit is refused before a byte is read, and a body without one
    (chunked) is refused as soon as it has outgrown the limit.

    Raises:
        PayloadTooLarge: The body is larger than ``limit``.
    """
    refusal = PayloadTooLarge(f"a body holds at most {limit} bytes")
    declared = request.headers.get(CONTENT_LENGTH, "")
    if declared.isdigit() and int(declared) > limit:
        raise refusal
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise refusal
        chunks.append(chunk)
    return b"".join(chunks)


async def read_model[M: BaseModel](request: Request, model: type[M], limit: int) -> M:
    """The JSON body of the request as a ``model``.

    Raises:
        UnsupportedMediaType: The body is not JSON.
        PayloadTooLarge: The body is larger than ``limit`` bytes.
        ValidationError: The body is not valid JSON, or does not fit the model (pydantic's).
    """
    request_media_type(request.headers.get(CONTENT_TYPE), (JSON,))
    return model.model_validate_json(await limited_body(request, limit))


async def _read(
    kit: ServiceKit, cls: ClassDefinition, caller: VerifiedCaller, access: CallerAccess, iri: str
) -> Stored:
    """The aggregate ``iri`` as stored, read in the caller's checked session."""
    principal, guard = Principal(id=caller.principal), kit.guard(caller, access)
    return await kit.aggregates.read(access.tenant, principal, iri, cls, guard=guard)


def _version_reader(
    kit: ServiceKit, cls: ClassDefinition, caller: VerifiedCaller, access: CallerAccess, iri: str
) -> Callable[[], Awaitable[str]]:
    """A read of the version ``iri`` has now, in the caller's checked session, for ``If-Match`` to match."""

    async def current() -> str:
        return (await _read(kit, cls, caller, access, iri))[2]

    return current


def _operation_marker(request: Request) -> Callable[[int | None], None]:
    """Sets ``request.state.operation_index`` to an index, or removes it for ``None`` (PD-13)."""

    def mark(index: int | None) -> None:
        if index is not None:
            request.state.operation_index = index
        elif hasattr(request.state, "operation_index"):
            del request.state.operation_index

    return mark


class TenantApi:
    """The tenant routes: create, list, the root object, delete, the grants and the label."""

    def __init__(self, kit: ServiceKit, root: RootDocuments) -> None:
        self._kit = kit
        self._root = root

    async def create(self, request: Request, caller: VerifiedCaller) -> Response:
        body = await read_model(request, TenantCreate, self._kit.max_body_bytes)
        if not isinstance(body.root, dict):
            raise InvalidBody("root must be an object holding the slots of the tenant's root")
        summary = await self._kit.tenancy.create(
            body.label, body.root, Principal(id=caller.principal)
        )
        location = f"{request.url.path.rstrip('/')}/{_last_segment(summary.id)}"
        return model_response(summary, status=HTTPStatus.CREATED, location=location)

    async def read_root(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """The tenant's root object, with the access record's version in ``Record-ETag`` (PD-6)."""
        response = await self._root.read(request, caller, access, access.tenant)
        _, version = await self._kit.tenancy.get(access.tenant)
        response.headers[RECORD_ETAG] = etag_of(version)
        return response

    async def replace_root(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        return await self._root.replace(request, caller, access, access.tenant)

    async def transactions(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """Write the operations of a batch in one transaction, all or none (PD-11).

        Every operation is checked as its own route checks it, in order, before anything is opened for
        writing: ``request.state.operation_index`` names the operation being checked, so a refusal
        carries its ``Operation-Index`` (PD-13).

        Raises:
            CommitTooLarge: The batch holds more operations than the mapper's ``max_roots``.
            InvalidBody: An operation is of a class not written through the generic routes, has the
                wrong shape for its method, or names an aggregate an earlier one named.
            NotFound: A replaced or deleted aggregate is not stored, is of another class, or has an
                id the IRI policy does not mint; or a permission is refused as not visible.
            PreconditionRequired: A replace or a delete has no usable ``if_match``.
            Conflict: A version is stale, or changed before the commit.
        """
        kit = self._kit
        batch = await read_model(request, WriteBatch, kit.max_body_bytes)
        limit = kit.mapper.max_roots
        if len(batch.operations) > limit:
            raise CommitTooLarge(f"a transaction holds at most {limit} operations")
        planned: list[PlannedWrite] = []
        mark = _operation_marker(request)
        for index, operation in enumerate(batch.operations):
            mark(index)
            planned.append(await self._plan(operation, caller, access, planned))
        mark(None)

        async with kit.collaboration(kit.gate.authorised(caller, access, access.tenant)) as c:
            done = await kit.aggregates.write_all(
                access.tenant,
                Principal(id=caller.principal),
                planned,
                at=mark,
                guard=kit.guard(caller, access),
                readable=c.readable_referrers,
            )
        return model_response(WriteBatchResult(results=[self._result(write) for write in done]))

    async def _plan(
        self,
        operation: WriteOperation,
        caller: VerifiedCaller,
        access: CallerAccess,
        planned: list[PlannedWrite],
    ) -> PlannedWrite:
        """The checked write one operation asks for: its class, shape, IRI, permission and version (PD-11 step 3)."""
        kit = self._kit
        rp_path, method, tenant = operation.rp_path, operation.method, access.tenant
        cls = self._written_class(operation)
        creating, deleting = method == WriteMethod.POST, method == WriteMethod.DELETE
        if creating:
            kit.policy.decide(caller, access, tenant, Action.MODIFY)
            return PlannedWrite(
                planned_method=method,
                planned_rp_path=rp_path,
                planned_media_type=_media_type_of(operation),
                planned_body=json.dumps(operation.body),
            )
        if operation.id is None:
            raise InvalidBody("a POST names no id, a PUT and a DELETE name one")
        iri = kit.aggregates.iri_of(tenant, rp_path, operation.id)
        if any(iri == write.planned_iri for write in planned):
            raise InvalidBody("an aggregate is written once per transaction")
        kit.policy.decide(caller, access, iri, Action.DELETE if deleting else Action.MODIFY)
        current = _version_reader(kit, cls, caller, access, iri)
        expected = await matched_version(operation.if_match, current)
        return PlannedWrite(
            planned_method=method,
            planned_rp_path=rp_path,
            planned_iri=iri,
            planned_version=expected,
            planned_media_type=None if deleting else _media_type_of(operation),
            planned_body=None if deleting else json.dumps(operation.body),
        )

    def _written_class(self, operation: WriteOperation) -> ClassDefinition:
        """The class an operation writes, if clients write it and the operation has the shape of its method.

        Raises:
            InvalidBody: The path is not served or is written by the service, a POST names an id, a PUT
                or a DELETE names none, a POST or a PUT has no body, or a DELETE has one.
        """
        kit = self._kit
        cls = kit.documents.aggregates.get(operation.rp_path)
        if cls is None or is_service_written(
            kit.view, cls, stored_file=stored_file_class(kit.view)
        ):
            raise InvalidBody(f"{operation.rp_path} is not written through the generic routes")
        creating, deleting = (
            operation.method == WriteMethod.POST,
            operation.method == WriteMethod.DELETE,
        )
        if creating == (operation.id is not None):
            raise InvalidBody("a POST names no id, a PUT and a DELETE name one")
        if deleting == (operation.body is not None):
            raise InvalidBody("a POST and a PUT carry a body, a DELETE none")
        if deleting and operation.content_type is not None:
            raise InvalidBody("a DELETE carries no body")
        return cls

    @staticmethod
    def _result(write: PlannedWrite) -> WriteResult:
        """What a written operation answers: its route's success status, its IRI and its new version."""
        status = {
            WriteMethod.POST: HTTPStatus.CREATED,
            WriteMethod.PUT: HTTPStatus.OK,
            WriteMethod.DELETE: HTTPStatus.NO_CONTENT,
        }[write.planned_method]
        iri = write.planned_iri or ""
        return WriteResult(
            status=status,
            iri=iri,
            rp_path=write.planned_rp_path,
            id=_last_segment(iri),
            version=write.planned_version,
        )

    async def listing(self, request: Request, caller: VerifiedCaller) -> Response:
        """One page of the tenants the caller may read, ordered by IRI.

        Raises:
            NotAcceptable: ``Accept`` is neither JSON nor JSON-LD (NDJSON is an aggregate listing's, D-13).
            BadQuery: The query has a filter or a sort key (tenants are paged only), or a bad
                ``limit`` or ``offset``.
        """
        accepted_listing_type(request.headers.get(ACCEPT))
        paging = page_request(
            request.query_params.multi_items(),
            "tenants are listed by IRI; only limit and offset are taken",
        )
        page = await self._kit.tenancy.visible_tenants(
            caller, self._kit.policy, limit=paging.limit, offset=paging.offset
        )
        return model_response(page)

    def _access_version(self, access: CallerAccess) -> Callable[[], Awaitable[str]]:
        """A read of the access record's version, which the tenant routes compare."""

        async def current() -> str:
            return (await self._kit.tenancy.get(access.tenant))[1]

        return current

    async def delete(self, request: Request, access: CallerAccess) -> Response:
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._access_version(access)
        )
        await self._kit.tenancy.delete(access.tenant, expected)
        return Response(status_code=HTTPStatus.NO_CONTENT)

    async def grants(self, access: CallerAccess) -> Response:
        record, version = await self._kit.tenancy.get(access.tenant)
        grants = GrantSet(grants=record.grants, prohibitions=record.prohibitions)
        return model_response(grants, version=version)

    async def set_grants(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._access_version(access)
        )
        grants = await read_model(request, GrantSet, self._kit.max_body_bytes)
        version = await self._kit.set_grants(
            access.tenant, grants, expected, Principal(id=caller.principal)
        )
        return model_response(grants, version=version)

    async def set_label(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._access_version(access)
        )
        update = await read_model(request, LabelUpdate, self._kit.max_body_bytes)
        version = await self._kit.tenancy.rename(
            access.tenant,
            update.label,
            expected,
            Principal(id=caller.principal),
            guard=self._kit.guard(caller, access),
        )
        summary = TenantSummary(id=access.tenant, label=update.label, state=TenantState.ACTIVE)
        return model_response(summary, version=version)


def add_tenant_routes(router: APIRouter, kit: ServiceKit, gate: Gate, root: RootDocuments) -> None:
    """``/{tenant_segment}`` and below: the tenants, their root object, grants and label (PD-13).

    ``root`` is the ``DocumentApi`` of the tenant's root class, built by ``route_assembly``.
    """
    api = TenantApi(kit, root)
    segment = kit.settings.tenant_segment
    collection, member = f"/{segment}", f"/{segment}/{{t}}"
    as_caller = Depends(gate.caller)
    may_create = Depends(gate.tenant_creation())
    may_read = Depends(gate.tenant(Action.READ))
    may_modify = Depends(gate.tenant(Action.MODIFY))
    may_administer = Depends(gate.tenant(Action.ADMINISTER))

    async def create(request: Request, caller: VerifiedCaller = may_create) -> Response:
        return await api.create(request, caller)

    async def listing(request: Request, caller: VerifiedCaller = as_caller) -> Response:
        return await api.listing(request, caller)

    async def read_root(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_read
    ) -> Response:
        return await api.read_root(request, caller, access)

    async def replace_root(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_modify
    ) -> Response:
        return await api.replace_root(request, caller, access)

    async def delete(request: Request, access: CallerAccess = may_administer) -> Response:
        return await api.delete(request, access)

    async def grants(access: CallerAccess = may_administer) -> Response:
        return await api.grants(access)

    async def set_grants(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_administer
    ) -> Response:
        return await api.set_grants(request, caller, access)

    async def set_label(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_modify
    ) -> Response:
        return await api.set_label(request, caller, access)

    docs = TenantOpenApi(kit.documents.tenant_root, kit.view)
    routes = (
        (collection, HTTPMethod.GET, listing, docs.listing()),
        (collection, HTTPMethod.POST, create, docs.create()),
        (member, HTTPMethod.GET, read_root, docs.read_root()),
        (member, HTTPMethod.PUT, replace_root, docs.replace_root()),
        (member, HTTPMethod.DELETE, delete, docs.delete()),
        (f"{member}/grants", HTTPMethod.GET, grants, docs.grants()),
        (f"{member}/grants", HTTPMethod.PUT, set_grants, docs.set_grants()),
        (f"{member}/label", HTTPMethod.PUT, set_label, docs.set_label()),
    )
    for path, method, endpoint, doc in routes:
        doc.add_to(router, path, method, endpoint)
    add_transactions_route(router, kit, gate, api, docs)


def add_transactions_route(
    router: APIRouter, kit: ServiceKit, gate: Gate, api: TenantApi, docs: TenantOpenApi
) -> None:
    """``POST /{tenant_segment}/{t}/rp-transactions``, under the toolkit's reserved prefix so no aggregate shadows it (D-15)."""
    as_caller = Depends(gate.caller)
    may_read = Depends(gate.tenant(Action.READ))

    async def transactions(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_read
    ) -> Response:
        return await api.transactions(request, caller, access)

    path = f"/{kit.settings.tenant_segment}/{{t}}/{TRANSACTIONS_ROUTE}"
    docs.transactions().add_to(router, path, HTTPMethod.POST, transactions)
