"""The tenant routes: create, list, the root object, delete, the grants and the label (PD-13).

``TenantApi`` is the handler of each route; ``add_tenant_routes`` registers them, with the transaction
route of ``transaction_routes``, which sits below this module.
"""

from collections.abc import Awaitable, Callable
from http import HTTPMethod, HTTPStatus

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    LabelUpdate,
    TenantCreate,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import (
    ADMINISTER_TENANT,
    CREATE_TENANT,
    MODIFY_TENANT,
    READ_TENANT,
    TOKEN,
    Need,
)
from rdf_persistence.api.entrypoints.negotiation import (
    IF_MATCH,
    RECORD_ETAG,
    accepted_listing_type,
    etag_of,
    matched_version,
)
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.router import _last_segment, read_model
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.api.entrypoints.transaction_routes import (
    TransactionApi,
    add_transactions_route,
)
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import ACCEPT
from rdf_persistence.persistence.services.list_request import page_request
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary
from rdf_persistence.tenancy.services.tenant_routing import DEFAULT_STORE

# the gate is the token alone: the listing holds only the tenants the caller may read (DD-7)
LISTING = Need(TOKEN.scope, extra="; the page holds only the tenants the caller may read")


def require_wired_store(kit: ServiceKit, store: str) -> None:
    """Raise unless ``store`` names a store the service wires; the message names no store (D-10).

    Raises:
        InvalidBody: ``store`` is not a wired store.
    """
    if store not in kit.tenancy.stores():
        raise InvalidBody("not a wired store")


class TenantApi:
    """The tenant routes: create, list, the root object, delete, the grants and the label."""

    def __init__(self, kit: ServiceKit) -> None:
        self._kit = kit
        self._root = DocumentApi(kit, kit.documents.tenant_root)
        self._transactions = TransactionApi(kit)

    async def create(self, request: Request, caller: VerifiedCaller) -> Response:
        body = await read_model(request, TenantCreate, self._kit.max_body_bytes)
        if not isinstance(body.root, dict):
            raise InvalidBody("root must be an object holding the slots of the tenant's root")
        store = body.store or DEFAULT_STORE
        require_wired_store(self._kit, store)
        summary = await self._kit.tenancy.create(
            body.label, body.root, Principal(id=caller.principal), store=store
        )
        location = f"{request.url.path.rstrip('/')}/{_last_segment(summary.id)}"
        return model_response(summary, status=HTTPStatus.CREATED, location=location)

    async def read_root(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """The tenant's root object, with the access record's version in ``Record-ETag`` (PD-6)."""
        response = await self._root.read(request, caller, access, access.tenant)
        _, version = await self._kit.tenancy.records.get(access.tenant)
        response.headers[RECORD_ETAG] = etag_of(version)
        return response

    async def replace_root(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        return await self._root.replace(request, caller, access, access.tenant)

    async def transactions(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """The transaction route, which the tenant route set registers (``TransactionApi.transactions``)."""
        return await self._transactions.transactions(request, caller, access)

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
        page = await self._kit.tenancy.records.visible_tenants(
            caller, self._kit.policy, limit=paging.limit, offset=paging.offset
        )
        return model_response(page)

    def _access_version(self, access: CallerAccess) -> Callable[[], Awaitable[str]]:
        """A read of the access record's version, which the tenant routes compare."""

        async def current() -> str:
            return (await self._kit.tenancy.records.get(access.tenant))[1]

        return current

    async def delete(self, request: Request, access: CallerAccess) -> Response:
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._access_version(access)
        )
        await self._kit.tenancy.delete(access.tenant, expected)
        return Response(status_code=HTTPStatus.NO_CONTENT)

    async def grants(self, access: CallerAccess) -> Response:
        record, version = await self._kit.tenancy.records.get(access.tenant)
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


def add_tenant_routes(router: APIRouter, kit: ServiceKit, gate: Gate) -> None:
    """``/{tenant_segment}`` and below: the tenants, their root object, grants and label (PD-13)."""
    api = TenantApi(kit)
    segment = kit.settings.tenant_segment
    collection, member = f"/{segment}", f"/{segment}/{{t}}"
    as_caller = Depends(gate.caller)
    may_create = Depends(gate.need(CREATE_TENANT))
    may_list = Depends(gate.need(LISTING))
    may_read = Depends(gate.need(READ_TENANT))
    may_modify = Depends(gate.need(MODIFY_TENANT))
    may_administer = Depends(gate.need(ADMINISTER_TENANT))

    async def create(request: Request, caller: VerifiedCaller = may_create) -> Response:
        return await api.create(request, caller)

    async def listing(request: Request, caller: VerifiedCaller = may_list) -> Response:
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
        (collection, HTTPMethod.GET, listing, docs.listing(LISTING)),
        (collection, HTTPMethod.POST, create, docs.create(CREATE_TENANT)),
        (member, HTTPMethod.GET, read_root, docs.read_root(READ_TENANT)),
        (member, HTTPMethod.PUT, replace_root, docs.replace_root(MODIFY_TENANT)),
        (member, HTTPMethod.DELETE, delete, docs.delete(ADMINISTER_TENANT)),
        (f"{member}/grants", HTTPMethod.GET, grants, docs.grants(ADMINISTER_TENANT)),
        (f"{member}/grants", HTTPMethod.PUT, set_grants, docs.set_grants(ADMINISTER_TENANT)),
        (f"{member}/label", HTTPMethod.PUT, set_label, docs.set_label(MODIFY_TENANT)),
    )
    for path, method, endpoint, doc in routes:
        doc.add_to(router, path, method, endpoint)
    add_transactions_route(router, kit, gate, api, docs)
