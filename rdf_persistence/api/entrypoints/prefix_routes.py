"""The routes of a tenant's prefix registry: ``…/{t}/rp-prefixes`` (tenant-prefix-registry D-5).

Each route is a thin closure on a tenant gate: it builds the caller's ``Authorised``, opens the
collaboration and calls ``Collaboration.prefixes``, which checks access again (the gate answers 403
or 404 before the body is read). Only a schema that imports ``rp_prefixes`` gets the routes.
"""

from http import HTTPMethod, HTTPStatus

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.generated.rp_access_services import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import PrefixDeclarationBody
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import IF_MATCH, matched_version
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.collaboration.services.prefixes import DECLARATION, RP_PATH


def add_prefix_routes(router: APIRouter, kit: ServiceKit, gate: Gate) -> None:
    """``GET`` and ``POST …/{t}/rp-prefixes``, ``PUT`` and ``DELETE …/{t}/rp-prefixes/{prefix_id}``.

    No route when the schema has no ``PrefixDeclaration``: the module is not imported (E8).
    """
    if kit.view.get_class(DECLARATION) is None:
        return
    # router.py imports this module to mount it, and holds ``read_model``: import it once mounted
    from rdf_persistence.api.entrypoints.router import read_model

    as_caller = Depends(gate.caller)
    may_read = Depends(gate.tenant(Action.READ))
    may_modify = Depends(gate.tenant(Action.MODIFY))
    collection = f"/{kit.settings.tenant_segment}/{{t}}/{RP_PATH}"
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

    routes = (
        (collection, HTTPMethod.GET, listing),
        (collection, HTTPMethod.POST, declare),
        (member, HTTPMethod.PUT, replace),
        (member, HTTPMethod.DELETE, remove),
    )
    for path, method, endpoint in routes:
        router.add_api_route(path, endpoint, methods=[method], response_model=None)
