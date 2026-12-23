"""The routes of a tenant's prefix registry: ``…/{t}/rp-prefixes`` (tenant-prefix-registry D-5).

Each route is a thin closure on a tenant gate: it builds the caller's ``Authorised``, opens the
collaboration and calls ``Collaboration.prefixes``, which checks access again (the gate answers 403
or 404 before the body is read). Only a schema that imports ``rp_prefixes`` gets the routes.
"""

from http import HTTPMethod, HTTPStatus
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.openapi.models import Response as ResponseDocs
from fastapi.openapi.models import Schema

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    PrefixDeclarationBody,
    PrefixProblem,
    Problem,
    ProblemKind,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import MODIFY_TENANT, READ_TENANT, Need
from rdf_persistence.api.entrypoints.negotiation import IF_MATCH, matched_version
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_doc_constants import (
    AUTHENTICATED,
    BODY,
    IN_A_TENANT,
    PREFIX_DECLARE,
    PREFIX_LIST,
    WRITES,
)
from rdf_persistence.api.entrypoints.route_docs import (
    EXPECTED_VERSION,
    RouteDocs,
    body,
    media,
    problem,
    ref,
    route_options,
    success,
)
from rdf_persistence.api.entrypoints.router import read_model
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    PrefixEntry,
    PrefixList,
)
from rdf_persistence.collaboration.services.prefixes import DECLARATION
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.core.domain.media import JSON, PROBLEM_JSON
from rdf_persistence.schema.services.schema_annotations import annotation_text


class PrefixOpenApi:
    """What the document says about each prefix route (D-5), over the tenant routes' pieces."""

    TAG = TenantOpenApi.TAG
    _PREFIX_KINDS = (problem_kinds.INVALID_PREFIX_DECLARATION, problem_kinds.PREFIX_TAKEN)

    def _operation(
        self,
        summary: str,
        success: tuple[HTTPStatus, ResponseDocs],
        kinds: tuple[ProblemKind, ...],
        need: Need,
        **options: Any,
    ) -> RouteDocs:
        """The operation, its answers of the prefix kinds' statuses a ``Problem`` or a ``PrefixProblem``.

        The status is shared with ``invalid-body`` and ``conflict``, which carry no ``field`` (DD-13).
        """
        docs = route_options(summary, self.TAG, success, kinds, need=need, **options)
        responses = docs.responses or {}
        either = Schema(anyOf=[ref(Problem.__name__), ref(PrefixProblem.__name__)])
        for kind in (k for k in self._PREFIX_KINDS if k in kinds):
            title = responses[str(kind.status)].description
            answer = problem(kind, title)
            answer.content = media(either, PROBLEM_JSON)
            responses[str(kind.status)] = answer
        docs.responses = responses
        return docs

    def listing(self, need: Need) -> RouteDocs:
        listed = success(media(ref(PrefixList.__name__), JSON))
        return self._operation(
            "List the prefixes a tenant declares",
            (HTTPStatus.OK, listed),
            (*AUTHENTICATED, *IN_A_TENANT),
            need,
            description=PREFIX_LIST,
        )

    def declare(self, need: Need) -> RouteDocs:
        created = success(media(ref(PrefixEntry.__name__), JSON), versioned=True, located=True)
        return self._operation(
            "Declare a prefix of a tenant",
            (HTTPStatus.CREATED, created),
            (*WRITES, *BODY, *self._PREFIX_KINDS),
            need,
            request=body(ref(PrefixDeclarationBody.__name__)),
            description=PREFIX_DECLARE,
        )

    def replace(self, need: Need) -> RouteDocs:
        replaced = success(media(ref(PrefixEntry.__name__), JSON), versioned=True)
        return self._operation(
            "Replace a prefix declaration of a tenant",
            (HTTPStatus.OK, replaced),
            (*WRITES, *BODY, problem_kinds.PRECONDITION_REQUIRED, *self._PREFIX_KINDS),
            need,
            parameters=[EXPECTED_VERSION],
            request=body(ref(PrefixDeclarationBody.__name__)),
        )

    def remove(self, need: Need) -> RouteDocs:
        removed = success(description="Removed")
        return self._operation(
            "Remove a prefix declaration of a tenant",
            (HTTPStatus.NO_CONTENT, removed),
            (*WRITES, problem_kinds.PRECONDITION_REQUIRED),
            need,
            parameters=[EXPECTED_VERSION],
        )


def add_prefix_routes(router: APIRouter, kit: ServiceKit, gate: Gate) -> None:
    """``GET`` and ``POST …/{t}/rp-prefixes``, ``PUT`` and ``DELETE …/{t}/rp-prefixes/{prefix_id}``.

    No route when the schema has no ``PrefixDeclaration``: the module is not imported (E8).
    """
    declaration = kit.view.get_class(DECLARATION)
    if declaration is None:
        return
    # the path is the class's ``rp_path``, as the service mints and resolves it
    rp_path = annotation_text(declaration, RpAnnotation.RP_PATH)
    as_caller = Depends(gate.caller)
    may_read = Depends(gate.need(READ_TENANT))
    may_modify = Depends(gate.need(MODIFY_TENANT))
    collection = f"/{kit.settings.tenant_segment}/{{t}}/{rp_path}"
    member = f"{collection}/{{prefix_id}}"

    async def listing(
        caller: VerifiedCaller = as_caller, access: CallerAccess = may_read
    ) -> Response:
        async with kit.collaboration(Gate.authorised(caller, access, access.tenant)) as opened:
            return model_response(await opened.prefixes.entries())

    async def declare(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_modify
    ) -> Response:
        body = await read_model(request, PrefixDeclarationBody, kit.max_body_bytes)
        async with kit.collaboration(Gate.authorised(caller, access, access.tenant)) as opened:
            entry = await opened.prefixes.declare(body.prefix_name, body.namespace_iri)
        location = f"{request.url.path.rstrip('/')}/{entry.prefix_id}"
        return model_response(
            entry, status=HTTPStatus.CREATED, version=entry.version, location=location
        )

    async def replace(
        request: Request,
        prefix_id: str,
        caller: VerifiedCaller = as_caller,
        access: CallerAccess = may_modify,
    ) -> Response:
        async with kit.collaboration(Gate.authorised(caller, access, access.tenant)) as opened:
            registry = opened.prefixes

            async def current() -> str:
                return await registry.version_of(prefix_id)

            expected = await matched_version(request.headers.get(IF_MATCH), current)
            body = await read_model(request, PrefixDeclarationBody, kit.max_body_bytes)
            entry = await registry.replace(
                prefix_id, body.prefix_name, body.namespace_iri, expected
            )
        return model_response(entry, version=entry.version)

    async def remove(
        request: Request,
        prefix_id: str,
        caller: VerifiedCaller = as_caller,
        access: CallerAccess = may_modify,
    ) -> Response:
        async with kit.collaboration(Gate.authorised(caller, access, access.tenant)) as opened:
            registry = opened.prefixes

            async def current() -> str:
                return await registry.version_of(prefix_id)

            expected = await matched_version(request.headers.get(IF_MATCH), current)
            await registry.remove(prefix_id, expected)
        return Response(status_code=HTTPStatus.NO_CONTENT)

    docs = PrefixOpenApi()
    routes = (
        (collection, HTTPMethod.GET, listing, docs.listing(READ_TENANT)),
        (collection, HTTPMethod.POST, declare, docs.declare(MODIFY_TENANT)),
        (member, HTTPMethod.PUT, replace, docs.replace(MODIFY_TENANT)),
        (member, HTTPMethod.DELETE, remove, docs.remove(MODIFY_TENANT)),
    )
    for path, method, endpoint, doc in routes:
        doc.add_to(router, path, method, endpoint)
