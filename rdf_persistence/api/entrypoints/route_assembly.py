"""The assembly of the service's router: the context route, then the tenant, prefix, events, lookup and aggregate routes.

Only ``service.py`` imports this module, so ``router.py`` imports no route module and the old cycle
between the router and the routes cannot return (split-the-api-kit D-3).
"""

import json
import re
from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping, Sequence
from http import HTTPMethod, HTTPStatus

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from fastapi.routing import iter_route_contexts
from starlette.routing import BaseRoute, compile_path

from rdf_persistence.api.entrypoints.aggregate_routes import add_aggregate_routes
from rdf_persistence.api.entrypoints.catalogue_routes import add_lookup_route
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    ServedWorkflowClass,
    ServedWorkflows,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import NOTHING
from rdf_persistence.api.entrypoints.prefix_routes import add_prefix_routes
from rdf_persistence.api.entrypoints.route_doc_constants import PUBLIC_FILES
from rdf_persistence.api.entrypoints.sse import add_events_route
from rdf_persistence.api.entrypoints.tenant_dump_routes import add_tenant_dump_routes
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.api.entrypoints.tenant_routes import add_tenant_routes
from rdf_persistence.api.entrypoints.thread_routes import add_thread_routes
from rdf_persistence.collaboration.services.discussion import COMMENT
from rdf_persistence.collaboration.services.reference_collections import collection_classes
from rdf_persistence.core.domain.media import JSON, JSON_LD, TURTLE
from rdf_persistence.core.services.artifacts import (
    COMPONENT_REFERENCES,
    CONTEXT_FILE,
    CONTEXT_KEY,
    SHAPES_FILE,
)
from rdf_persistence.schema.services.schema_structure import stored_file_class

# Not in ``core.services.artifacts``: that file is an input of the generation manifests, and the
# workflows file is no generator output (the route builds it at start-up).
WORKFLOWS_FILE = "workflows.json"
CONTEXT_ROUTE = "context"
SHAPES_ROUTE = "shapes"
WORKFLOWS_ROUTE = "workflows"

COMMENTS = "comments"
FAMILIES = frozenset({COMMENTS, "assignees", "files", "tenant-dump"})
"""The families of toolkit routes a consumer may decline with ``declined_routes`` (D-11)."""

TENANT_DUMP = "tenant-dump"  # the family of the dump and restore routes

_GROUP_NAME = re.compile(r"\(\?P<\w+>")


def checked_families(declined_routes: Iterable[str]) -> frozenset[str]:
    """The declined families as a set; a name outside ``FAMILIES`` raises ``ValueError`` naming it."""
    declined = frozenset(declined_routes)
    if unknown := sorted(declined - FAMILIES):
        raise ValueError(
            f"declined_routes names {unknown[0]}, which is none of {', '.join(sorted(FAMILIES))}"
        )
    return declined


class JsonLdResponse(Response):
    """A response of media type ``application/ld+json``: the class the document names for the route."""

    media_type = JSON_LD


def add_public_route(  # noqa: PLR0913 - the router, the file, its endpoint and name, its response class, its media and their schema
    router: APIRouter,
    file: str,
    endpoint: Callable[[], Awaitable[Response]],
    name: str,
    response_class: type[Response],
    schemas: Mapping[str, Mapping[str, object]],
) -> None:
    """A public ``GET /<file>``: it needs nothing, and its description says so (``schemas`` by media type)."""
    router.add_api_route(
        f"/{file}",
        endpoint,
        methods=[HTTPMethod.GET],
        name=name,
        description=f"{NOTHING.sentence()} {PUBLIC_FILES[file]}",
        response_model=None,
        response_class=response_class,
        responses={HTTPStatus.OK: {"content": {m: {"schema": s} for m, s in schemas.items()}}},
    )


def add_context_route(router: APIRouter, kit: ServiceKit) -> None:
    """``GET /context.jsonld``: the generated context, public, so the ``Link`` header leads somewhere."""

    async def context() -> Response:
        body = {CONTEXT_KEY: kit.documents.context}
        return JsonLdResponse(json.dumps(body, ensure_ascii=False))

    add_public_route(
        router, CONTEXT_FILE, context, CONTEXT_ROUTE, JsonLdResponse, {JSON_LD: {"type": "object"}}
    )


class TurtleResponse(Response):
    """A response of media type ``text/turtle``."""

    media_type = TURTLE


def add_shapes_route(router: APIRouter, kit: ServiceKit) -> None:
    """``GET /shapes.ttl``: the SHACL shapes the service validates with, public, serialised once."""
    body = kit.documents.shapes.serialize(format=TURTLE)

    async def shapes() -> Response:
        return TurtleResponse(body)

    add_public_route(
        router, SHAPES_FILE, shapes, SHAPES_ROUTE, TurtleResponse, {TURTLE: {"type": "string"}}
    )


def add_workflows_route(router: APIRouter, kit: ServiceKit, declined_moves: frozenset[str]) -> None:
    """``GET /workflows.json``: the workflows and the served root classes that follow each, public, built once.

    ``moves_served`` is false for a class in ``declined_moves``.
    """
    served = {cls.name for cls in kit.documents.aggregates.values()}
    body = ServedWorkflows(
        workflows=kit.workflows.definitions(),
        followed_by=[
            ServedWorkflowClass(
                class_name=name,
                workflow_name=workflow.workflow_name,
                moves_served=name not in declined_moves,
            )
            for name, workflow in kit.workflows.followed()
            if name in served
        ],
    ).model_dump(mode="json", exclude_none=True)

    async def workflows() -> JSONResponse:
        return JSONResponse(body)

    schema = {"$ref": f"{COMPONENT_REFERENCES}{ServedWorkflows.__name__}"}
    add_public_route(
        router, WORKFLOWS_FILE, workflows, WORKFLOWS_ROUTE, JSONResponse, {JSON: schema}
    )


def build_router(
    kit: ServiceKit,
    declined_moves: frozenset[str] = frozenset(),
    declined_routes: frozenset[str] = frozenset(),
    publish_behaviour: bool = True,
) -> APIRouter:
    """The router of the service: the context, the tenant routes, and the routes of each aggregate type.

    ``declined_moves`` are the served root classes under a workflow whose move ``POST`` is not
    mounted; a name that is none of them raises ``ValueError``. ``declined_routes`` are the families
    of ``FAMILIES`` the consumer serves itself (checked by ``checked_families``); each family is
    mounted unless declined. ``publish_behaviour`` mounts the shapes and workflows routes beside
    the context.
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
    if publish_behaviour:
        add_shapes_route(router, kit)
        add_workflows_route(router, kit, declined_moves)
    add_tenant_routes(router, kit, gate)
    if TENANT_DUMP not in declined_routes:
        add_tenant_dump_routes(router, kit, gate)
    add_prefix_routes(router, kit, gate)
    # before the aggregates; ``rp-events`` is under the reserved prefix (D-15)
    add_events_route(router, kit, sse=kit.toolkit.sse)
    add_lookup_route(router, kit, TenantOpenApi(kit.documents.tenant_root).lookup)
    stored_file = stored_file_class(kit.view)
    # a served class is a collection; the mixin itself, which the map also holds, never is
    collections = set(collection_classes(kit.view).values())
    has_collections = any(cls.name in collections for cls in kit.documents.aggregates.values())
    # the thread routes need the class ``Comment``, as ``Discussion`` does (split-the-api-kit D-7)
    discussed = kit.view.get_class(COMMENT) is not None and COMMENTS not in declined_routes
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
            declined_routes=declined_routes,
        )
        if discussed:
            api = DocumentApi(kit, cls, cascades=cls.name in collections)
            member = f"/{kit.settings.tenant_segment}/{{t}}/{rp_path}/{{aggregate_id}}"
            add_thread_routes(router, gate, api, member, rp_path)
    return router


# the last path segment of a route of each declinable family; a family's task adds its own
_FAMILY_SEGMENTS = {
    "comments": "comments",
    "assignees": "assignees",
    "assignments": "assignees",
    "content": "files",
    "dump": "tenant-dump",
    "restore": "tenant-dump",
}


def _route_keys(routes: Sequence[BaseRoute]) -> Iterator[tuple[tuple[str, str], str]]:
    """``((method, compiled path), full path)`` of each route of ``routes``, mounts and routes with no method left out."""
    for context in iter_route_contexts(routes):
        if context.path is None or context.methods is None:
            continue
        pattern = _GROUP_NAME.sub("(", compile_path(context.path)[0].pattern)
        for method in sorted(context.methods):
            yield (method, pattern), context.path


def _decline_hint(method: str, toolkit_path: str) -> str:
    """How to serve a route of one's own on a toolkit route's path: the keyword that declines it, if there is one."""
    if method == HTTPMethod.POST and toolkit_path.endswith("/transitions"):
        return "; decline it with declined_moves"
    if family := _FAMILY_SEGMENTS.get(toolkit_path.rsplit("/", 1)[-1]):
        return f"; decline it with declined_routes ({family!r})"
    return ""


def _is_param(segment: str) -> bool:
    return segment.startswith("{") and segment.endswith("}")


def _more_specific(path: str, toolkit_path: str) -> bool:
    """Whether ``path`` has a literal segment where ``toolkit_path`` has a parameter, and is otherwise the same."""
    mine, theirs = path.split("/"), toolkit_path.split("/")
    if len(mine) != len(theirs):
        return False
    narrower = False
    for a, b in zip(mine, theirs, strict=True):
        if _is_param(a) and _is_param(b):
            continue
        if _is_param(b):
            narrower = True
        elif a != b:
            return False
    return narrower


def lift_fixed_routes(routes: list[BaseRoute], ours: Sequence[BaseRoute]) -> None:
    """Move each route after the toolkit's that is more specific than a toolkit route ahead of the toolkit's, so its fixed segment wins over ``{id}`` (DD-23).

    More specific: the same method, the same number of segments, and a literal segment where the
    toolkit's route has a parameter. The lifted routes keep their relative order; ``routes`` is
    changed in place. Run it after ``refuse_shadowed``.
    """
    theirs = [(method, path) for (method, _), path in _route_keys(ours)]
    first, last = routes.index(ours[0]), routes.index(ours[-1])
    lifted: list[BaseRoute] = []
    kept: list[BaseRoute] = []
    for route in routes[last + 1 :]:
        (lifted if _lifts(route, theirs) else kept).append(route)
    routes[first:] = [*lifted, *routes[first : last + 1], *kept]


def _lifts(route: BaseRoute, theirs: Sequence[tuple[str, str]]) -> bool:
    """Whether ``route`` has a method and path more specific than one of the toolkit's ``(method, path)``."""
    return any(
        method == toolkit_method and _more_specific(path, toolkit_path)
        for (method, _), path in _route_keys([route])
        for toolkit_method, toolkit_path in theirs
    )


def refuse_shadowed(routes: Sequence[BaseRoute], ours: Sequence[BaseRoute]) -> None:
    """Refuse a route after the toolkit's whose method and path repeat one of the toolkit's: it is never reached (DEC-3, DEC-4)."""
    last = next(i for i, route in enumerate(routes) if route is ours[-1])
    mine = dict(_route_keys(ours))
    for key, path in _route_keys(routes[last + 1 :]):
        if key in mine:
            raise ValueError(
                f"{key[0]} {path} repeats {mine[key]}, which the toolkit serves; "
                f"a route added after install_service is never reached{_decline_hint(key[0], mine[key])}"
            )
