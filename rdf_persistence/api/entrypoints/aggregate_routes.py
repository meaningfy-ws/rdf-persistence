"""The aggregate routes of one type of the schema: listing, read, members, referrers, collections, moves and writes (PD-13).

The routes are built when the service is installed, from the schema as it is then: a class added to the
model and a restart add its routes. Each route names the action it needs (PD-9); the access check runs
as a dependency, so a refused request never reaches the route's own code. Writes carry the version
of what they replace in ``If-Match`` (428 without, 409 when stale).

A listing (``GET /{tenant_segment}/{t}/{rp_path}``) needs ``read`` on the tenant: a permission on one
aggregate alone lists nothing. It leaves out the aggregates a Prohibition of ``read`` hides from the
caller, before it counts and pages. It is JSON or JSON-LD, never Turtle (PD-15).
"""

from http import HTTPMethod

from fastapi import APIRouter, Depends, Request, Response
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.aggregate_openapi import AggregateOpenApi
from rdf_persistence.api.entrypoints.assignee_routes import add_assignee_routes
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.file_routes import add_file_routes
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised
from rdf_persistence.api.entrypoints.history_routes import add_history_routes
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import (
    DELETE_IT,
    MODIFY_IT,
    MODIFY_TENANT,
    READ_IT,
    READ_TENANT,
    Need,
    Scope,
)
from rdf_persistence.api.entrypoints.route_checks import (
    NOTHING_DECLINED,
    Declined,
    is_collection,
    mounts_file_routes,
)
from rdf_persistence.api.entrypoints.surface_around import (
    COLLECTIONS_ACTION,
    MEMBERS_ACTION,
    REFERRERS_ACTION,
)
from rdf_persistence.api.entrypoints.workflow_routes import add_workflow_routes
from rdf_persistence.schema.services.schema_roots import is_service_written

SEE_MEMBERS = Need(Scope.AGGREGATE, MEMBERS_ACTION)
SEE_REFERRERS = Need(Scope.AGGREGATE, REFERRERS_ACTION)
SEE_COLLECTIONS = Need(Scope.AGGREGATE, COLLECTIONS_ACTION)


def add_collections_route(  # noqa: PLR0913 -- the router, the gate, the class's api and documents, its member path and rp_path
    router: APIRouter,
    gate: Gate,
    api: DocumentApi,
    docs: AggregateOpenApi,
    member: str,
    rp_path: str,
    *,
    has_collections: bool,
) -> None:
    """``GET …/{aggregate_id}/collections`` under ``read`` on the aggregate, as ``referrers`` (DEC-1).

    Only when some served class is a collection (``has_collections``, found once in ``build_router``).
    """
    if not has_collections:
        return
    as_caller = Depends(gate.caller)
    may_read = Depends(gate.need(SEE_COLLECTIONS, rp_path))

    async def collections(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_read,
    ) -> Response:
        return await api.collections(request, caller, checked)

    docs.collections(SEE_COLLECTIONS).add_to(
        router, f"{member}/collections", HTTPMethod.GET, collections
    )


def add_aggregate_routes(  # noqa: PLR0913 -- the router, the kit, the gate, the aggregate's path and class, and its stored-file class
    router: APIRouter,
    kit: ServiceKit,
    gate: Gate,
    rp_path: str,
    cls: ClassDefinition,
    *,
    stored_file: str | None,
    has_collections: bool,
    declined_moves: frozenset[str] = frozenset(),
    declined: Declined = NOTHING_DECLINED,
) -> list[tuple[str, str]]:
    """``/{tenant_segment}/{t}/{rp_path}`` and ``…/{aggregate_id}`` for one aggregate type (PD-13).

    ``stored_file`` is the schema's stored-file class, found once for all the aggregates (PD-6).
    ``declined_moves`` names the classes whose move ``POST`` is left to the consumer;
    ``declined`` the families of toolkit routes (D-11) and the classes whose file routes
    (file-routes-per-class D-3) it serves itself.
    ``has_collections`` is true when some served class is a collection, found once too: every
    aggregate type then has ``…/{aggregate_id}/collections``.

    Returns the ``(method, path)`` of the file routes it mounted, relative to ``router``.
    """
    has_members = is_collection(kit, cls)
    api = DocumentApi(kit, cls, cascades=has_members)
    collection = f"/{kit.settings.tenant_segment}/{{t}}/{rp_path}"
    member = f"{collection}/{{aggregate_id}}"
    as_caller = Depends(gate.caller)
    may_create = Depends(gate.need(MODIFY_TENANT))
    may_list = Depends(gate.need(READ_TENANT))
    may_read = Depends(gate.need(READ_IT, rp_path))
    may_see_members = Depends(gate.need(SEE_MEMBERS, rp_path))
    may_see_referrers = Depends(gate.need(SEE_REFERRERS, rp_path))
    may_modify = Depends(gate.need(MODIFY_IT, rp_path))
    may_delete = Depends(gate.need(DELETE_IT, rp_path))

    async def listing(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_list
    ) -> Response:
        return await api.listing(request, caller, access)

    async def create(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_create
    ) -> Response:
        return await api.create(request, caller, access, rp_path)

    async def read(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_read,
    ) -> Response:
        return await api.read(request, caller, checked.caller_access, checked.checked_target)

    async def members(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_see_members,
    ) -> Response:
        return await api.members(request, caller, checked)

    async def referrers(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_see_referrers,
    ) -> Response:
        return await api.referrers(request, caller, checked)

    async def replace(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_modify,
    ) -> Response:
        return await api.replace(request, caller, checked.caller_access, checked.checked_target)

    async def remove(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_delete,
    ) -> Response:
        return await api.remove(request, caller, checked)

    docs = AggregateOpenApi(
        kit.view,
        cls,
        rp_path,
        cascades=has_members,
        wholes=kit.wholes,
        write_set=kit.write_set,
        collections=has_collections,
    )
    docs.listing(READ_TENANT).add_to(router, collection, HTTPMethod.GET, listing)
    docs.read(READ_IT).add_to(router, member, HTTPMethod.GET, read)
    # a collection class lists its members, also one the consumer writes (PD-2, DEC-4)
    if has_members:
        docs.members(SEE_MEMBERS).add_to(router, f"{member}/members", HTTPMethod.GET, members)
    docs.referrers(SEE_REFERRERS).add_to(router, f"{member}/referrers", HTTPMethod.GET, referrers)
    # who changed it, on every root (model-extension D-6)
    add_history_routes(router, gate, api, member, rp_path)
    # what holds the aggregate, by name or by rule, when some served class is a collection (DEC-1)
    add_collections_route(router, gate, api, docs, member, rp_path, has_collections=has_collections)
    # a move is by the edge's roles, so a service-written root under a workflow has it too (DEC-5)
    add_workflow_routes(
        router, kit, gate, cls, api, docs, member, rp_path, declined=cls.name in declined_moves
    )
    # the assignees and their history, under a workflow, unless the consumer serves them (D-7, D-11)
    add_assignee_routes(router, kit, gate, cls, api, member, rp_path, declined=declined.families)
    # a stored-file class has no generic create, replace or delete: the file routes take their place (D-7)
    file_routes = add_file_routes(
        router,
        kit,
        gate,
        cls,
        api,
        collection,
        rp_path,
        stored_file=stored_file,
        declined=not mounts_file_routes(kit.view, cls, declined, stored_file),
    )
    # the consumer writes it through a session (PD-3)
    if is_service_written(kit.view, cls, stored_file=stored_file):
        return file_routes
    docs.create(MODIFY_TENANT).add_to(router, collection, HTTPMethod.POST, create)
    docs.replace(MODIFY_IT).add_to(router, member, HTTPMethod.PUT, replace)
    docs.remove(DELETE_IT).add_to(router, member, HTTPMethod.DELETE, remove)
    return file_routes
