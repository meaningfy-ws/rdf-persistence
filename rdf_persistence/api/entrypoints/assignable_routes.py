"""The tenant-level route that lists the principals who may be assigned (collaboration-for-clients D-2).

It reaches the library only through ``ServiceKit`` (D-4, ``toolkit-route-modules``): the gate asks
``read`` on the tenant and ``assignable_in``, which GraphQL shares, answers the page.
"""

from http import HTTPMethod, HTTPStatus

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AssignablePage
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import Need, Scope
from rdf_persistence.api.entrypoints.openapi_components import has_assignable_workflow
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_checks import ASSIGNEES
from rdf_persistence.api.entrypoints.route_doc_constants import AUTHENTICATED, IN_A_TENANT
from rdf_persistence.api.entrypoints.route_docs import (
    PAGING,
    RouteDocs,
    media,
    ref,
    route_options,
    success,
)
from rdf_persistence.api.entrypoints.surface_around import ASSIGNABLE_ACTION, assignable_in
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.core.domain.media import JSON

ASSIGNABLE_ROUTE = (
    "rp-assignable"  # under the reserved prefix, so no class's rp_path can clash (D-7)
)
SEE_ASSIGNABLE = Need(Scope.TENANT, ASSIGNABLE_ACTION)
ASSIGNABLE_DECIDES = (
    "Lists the principals granted a role or action on the tenant itself who may read it, sorted by "
    "principal, with their roles on the tenant and the name the identity provider gives them, "
    "when it is wired and knows them. It lists candidates: assigning one still checks it."
)


def _assignable_docs() -> RouteDocs:
    """``GET …/{t}/rp-assignable``: a page of the principals of the tenant who may be assigned."""
    return route_options(
        "The principals of a tenant who may be assigned",
        TenantOpenApi.TAG,
        (HTTPStatus.OK, success(media(ref(AssignablePage.__name__), JSON))),
        (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY),  # the answer is JSON: no 406
        need=SEE_ASSIGNABLE,
        parameters=PAGING,
        description=ASSIGNABLE_DECIDES,
    )


def add_assignable_route(
    router: APIRouter, kit: ServiceKit, gate: Gate, *, declined: frozenset[str] = frozenset()
) -> None:
    """``GET …/{t}/rp-assignable`` when a served class follows an assignable workflow, for a caller who may read the tenant.

    Not mounted when ``declined`` (the consumer's ``declined_routes``) holds ``ASSIGNEES`` (D-6), or when
    no served class follows an assignable workflow, so the assignees are never put.
    """
    if ASSIGNEES in declined or not has_assignable_workflow(kit):
        return

    may_read = Depends(gate.need(SEE_ASSIGNABLE))
    as_caller = Depends(gate.caller)

    async def assignable_principals(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_read
    ) -> Response:
        asked = request.query_params.multi_items()
        return model_response(await assignable_in(kit, caller, access.tenant, asked, access=access))

    _assignable_docs().add_to(
        router,
        f"/{kit.settings.tenant_segment}/{{t}}/{ASSIGNABLE_ROUTE}",
        HTTPMethod.GET,
        assignable_principals,
    )
