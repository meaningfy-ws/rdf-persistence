"""The assembly of the service's router: the context route, then the tenant, prefix, events, lookup and aggregate routes.

Only ``service.py`` imports this module, so ``router.py`` imports no route module and the old cycle
between the router and the routes cannot return (split-the-api-kit D-3).
"""

import json
from http import HTTPMethod, HTTPStatus

from fastapi import APIRouter, Response

from rdf_persistence.api.entrypoints.aggregate_routes import add_aggregate_routes
from rdf_persistence.api.entrypoints.catalogue_routes import add_lookup_route
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.prefix_routes import add_prefix_routes
from rdf_persistence.api.entrypoints.router import add_tenant_routes
from rdf_persistence.api.entrypoints.sse import add_events_route
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.collaboration.services.reference_collections import collection_classes
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.core.services.artifacts import CONTEXT_FILE, CONTEXT_KEY
from rdf_persistence.schema.services.schema_structure import stored_file_class

CONTEXT_ROUTE = "context"


class JsonLdResponse(Response):
    """A response of media type ``application/ld+json``: the class the document names for the route."""

    media_type = JSON_LD


def add_context_route(router: APIRouter, kit: ServiceKit) -> None:
    """``GET /context.jsonld``: the generated context, public, so the ``Link`` header leads somewhere."""

    async def context() -> Response:
        body = {CONTEXT_KEY: kit.documents.context}
        return JsonLdResponse(json.dumps(body, ensure_ascii=False))

    router.add_api_route(
        f"/{CONTEXT_FILE}",
        context,
        methods=[HTTPMethod.GET],
        name=CONTEXT_ROUTE,
        response_model=None,
        response_class=JsonLdResponse,
        responses={HTTPStatus.OK: {"content": {JSON_LD: {"schema": {"type": "object"}}}}},
    )


def build_router(kit: ServiceKit, declined_moves: frozenset[str] = frozenset()) -> APIRouter:
    """The router of the service: the context, the tenant routes, and the routes of each aggregate type.

    ``declined_moves`` are the served root classes under a workflow whose move ``POST`` is not
    mounted; a name that is none of them raises ``ValueError``.
    """
    movable = {
        cls.name
        for cls in kit.documents.aggregates.values()
        if kit.workflows.for_class(cls.name) is not None
    }
    if unknown := sorted(declined_moves - movable):
        raise ValueError(
            f"declined_moves names {unknown[0]}, which is no served root class under a workflow"
        )
    router = APIRouter()
    gate = kit.gate
    add_context_route(router, kit)
    add_tenant_routes(router, kit, gate, DocumentApi(kit, kit.documents.tenant_root))
    add_prefix_routes(router, kit, gate)
    # before the aggregates; ``rp-events`` is under the reserved prefix (D-15)
    add_events_route(router, kit, sse=kit.toolkit.sse)
    add_lookup_route(router, kit, TenantOpenApi(kit.documents.tenant_root).lookup())
    stored_file = stored_file_class(kit.view)
    # a served class is a collection; the mixin itself, which the map also holds, never is
    collections = set(collection_classes(kit.view).values())
    has_collections = any(cls.name in collections for cls in kit.documents.aggregates.values())
    for rp_path, cls in kit.documents.aggregates.items():
        add_aggregate_routes(
            router,
            kit,
            gate,
            rp_path,
            cls,
            stored_file=stored_file,
            has_collections=has_collections,
            declined_moves=declined_moves,
        )
    return router
