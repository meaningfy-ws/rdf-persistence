"""The transaction route: ``POST /{tenant_segment}/{t}/rp-transactions`` (PD-11, PD-13).

``TransactionApi`` plans and writes a batch of operations in one transaction; ``add_tenant_routes``
(``tenant_routes``) registers the route through ``add_transactions_route``.
"""

import json
from http import HTTPMethod, HTTPStatus
from typing import Protocol

from fastapi import APIRouter, Depends, Request, Response
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
    WriteResult,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import READ_TENANT, Need
from rdf_persistence.api.entrypoints.negotiation import matched_version
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.router import (
    _last_segment,
    _media_type_of,
    _operation_marker,
    _version_reader,
    read_model,
)
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.core.domain.exceptions import CommitTooLarge, InvalidBody
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class

TRANSACTIONS_ROUTE = "rp-transactions"
# the gate asks read; each operation of the batch is then checked as its own route would check it
TRANSACTIONS = Need(
    READ_TENANT.scope, READ_TENANT.action, extra=", and each operation's own permission"
)


class TransactionApi:
    """The transaction route's handler: plan each operation, then write the batch all or none."""

    def __init__(self, kit: ServiceKit) -> None:
        self._kit = kit
        self._stored_file = stored_file_class(kit.view)  # the view never changes after the kit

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
        await kit.guard(caller, access).decide(Action.DELETE if deleting else Action.MODIFY, iri)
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
        if cls is None or is_service_written(kit.view, cls, stored_file=self._stored_file):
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


class TransactionHandler(Protocol):
    """What the route asks of its handler: ``TransactionApi``, or ``TenantApi``'s delegate to it."""

    async def transactions(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response: ...


def add_transactions_route(
    router: APIRouter, kit: ServiceKit, gate: Gate, api: TransactionHandler, docs: TenantOpenApi
) -> None:
    """``POST /{tenant_segment}/{t}/rp-transactions``, under the toolkit's reserved prefix so no aggregate shadows it (D-15)."""
    as_caller = Depends(gate.caller)
    may_read = Depends(gate.need(TRANSACTIONS))

    async def transactions(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_read
    ) -> Response:
        return await api.transactions(request, caller, access)

    path = f"/{kit.settings.tenant_segment}/{{t}}/{TRANSACTIONS_ROUTE}"
    docs.transactions(TRANSACTIONS).add_to(router, path, HTTPMethod.POST, transactions)
