"""The catalogue's read routes, registered together: lookup, then search, each with its OpenAPI docs.

It keeps ``route_assembly`` under the module-size limit; nothing but ``route_assembly`` imports it.
"""

from fastapi import APIRouter

from rdf_persistence.api.entrypoints.catalogue_routes import add_lookup_route
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.search_routes import add_search_route
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi


def add_catalogue_routes(router: APIRouter, kit: ServiceKit) -> None:
    """Add the lookup route, then the search route, each documented under the tenant."""
    docs = TenantOpenApi(kit.documents.tenant_root)
    add_lookup_route(router, kit, docs.lookup())
    add_search_route(router, kit, docs.search())
