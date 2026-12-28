"""The assembly of the service's router: the context route, then the tenant, prefix, events, lookup and aggregate routes.

Only ``service.py``, ``service_startup.py`` and ``graphql_dump.py`` import this module, so ``router.py`` imports no route
module and the old cycle between the router and the routes cannot return (split-the-api-kit D-3).
"""

import json
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from http import HTTPMethod, HTTPStatus

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from starlette.routing import BaseRoute

from rdf_persistence.api.entrypoints.aggregate_routes import add_aggregate_routes
from rdf_persistence.api.entrypoints.assignable_routes import add_assignable_route
from rdf_persistence.api.entrypoints.catalogue_assembly import add_catalogue_routes
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    ServedWorkflowClass,
    ServedWorkflows,
)
from rdf_persistence.api.entrypoints.graphql_routes import add_graphql_route
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import NOTHING
from rdf_persistence.api.entrypoints.prefix_routes import add_prefix_routes
from rdf_persistence.api.entrypoints.route_checks import (
    FILES,
    TENANT_DUMP,
    checked_file_classes,
    route_keys,
)
from rdf_persistence.api.entrypoints.route_doc_constants import PUBLIC_FILES
from rdf_persistence.api.entrypoints.sparql_routes import add_sparql_route
from rdf_persistence.api.entrypoints.sse import add_events_route
from rdf_persistence.api.entrypoints.tenant_dump_routes import add_tenant_dump_routes
from rdf_persistence.api.entrypoints.tenant_routes import add_tenant_routes
from rdf_persistence.api.entrypoints.thread_routes import (
    ThreadApi,
    add_target_thread_routes,
    add_thread_routes,
)
from rdf_persistence.core.domain.media import JSON, JSON_LD, TURTLE
from rdf_persistence.core.services.artifacts import (
    COMPONENT_REFERENCES,
    CONTEXT_FILE,
    CONTEXT_KEY,
    SHAPES_FILE,
)
from rdf_persistence.discussion.services.discussion import COMMENT
from rdf_persistence.reference_collections.services.collection_shape import collection_classes
from rdf_persistence.schema.services.schema_roots import stored_file_class

# Not in ``core.services.artifacts``: that file is an input of the generation manifests, and the workflows file is no generator output (the route builds it at start-up).
WORKFLOWS_FILE = "workflows.json"
CONTEXT_ROUTE = "context"
SHAPES_ROUTE = "shapes"
WORKFLOWS_ROUTE = "workflows"

COMMENTS = "comments"
FAMILIES = frozenset({COMMENTS, "assignees", FILES, TENANT_DUMP})
"""The families of toolkit routes a consumer may decline with ``declined_routes`` (D-11)."""


def checked_families(declined_routes: Iterable[str]) -> frozenset[str]:
    """The declined families as a set; a name outside ``FAMILIES`` raises ``ValueError`` naming it."""
    if isinstance(declined_routes, str) and declined_routes:
        raise ValueError(f"declined_routes is the string {declined_routes!r}, not names")
    declined = frozenset(declined_routes)
    if unknown := sorted(declined - FAMILIES):
        raise ValueError(
            f"declined_routes names {unknown[0]}, which is none of {', '.join(sorted(FAMILIES))}"
        )
    return declined


class JsonLdResponse(Response):
    """A response of media type ``application/ld+json``: the class the document names for the route."""

    media_type = JSON_LD


def add_public_route(  # noqa: PLR0913 -- the router, the file, its endpoint and name, its response class, its media and their schema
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


class Assembly:
    """The router of the service, and the ``(method, path)`` of the file routes it mounts, relative to it.

    A plain class, not a ``NamedTuple``: the model guard refuses a hand-written record in ``entrypoints``.
    """

    __slots__ = ("file_routes", "router")

    def __init__(self, router: APIRouter, file_routes: frozenset[tuple[str, str]]) -> None:
        self.router, self.file_routes = router, file_routes


def build_router(
    kit: ServiceKit,
    declined_moves: frozenset[str] = frozenset(),
    declined_routes: frozenset[str] = frozenset(),
    declined_file_classes: frozenset[str] = frozenset(),
    publish_behaviour: bool = True,
) -> Assembly:
    """The router of the service: the context, the tenant routes, and the routes of each aggregate type.

    ``declined_moves`` are the served root classes under a workflow whose move ``POST`` is not
    mounted; a name that is none of them raises ``ValueError``. ``declined_routes`` are the families
    of ``FAMILIES`` the consumer serves itself (checked by ``checked_families``); each family is
    mounted unless declined. ``declined_file_classes`` are the served file classes whose file routes
    are not mounted (checked by ``checked_file_classes``). ``publish_behaviour`` mounts the shapes
    and workflows routes beside the context.
    """
    declined_files = checked_file_classes(kit, declined_file_classes, declined_routes)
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
    add_sparql_route(router, kit)  # mounts nothing unless enabled
    add_graphql_route(router, kit, declined=(declined_routes, declined_files))  # likewise
    add_assignable_route(router, kit, gate, declined=declined_routes)
    add_catalogue_routes(router, kit)
    stored_file = stored_file_class(kit.view)
    # a served class is a collection; the mixin the map also holds never is
    collections = set(collection_classes(kit.view).values())
    has_collections = any(cls.name in collections for cls in kit.documents.aggregates.values())
    # the thread routes need the class ``Comment``, as ``Discussion`` does (split-the-api-kit D-7)
    discussed = kit.view.get_class(COMMENT) is not None and COMMENTS not in declined_routes
    threads = thread_apis(kit, collections) if discussed else {}
    # before the aggregates, beside ``rp-events``
    add_target_thread_routes(router, kit, gate, threads)
    file_routes: set[tuple[str, str]] = set()
    for rp_path, cls in kit.documents.aggregates.items():
        file_routes.update(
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
                declined_file_classes=declined_files,
            )
        )
        add_member_thread_routes(router, kit, threads, rp_path)
    return Assembly(router, frozenset(file_routes))


def add_member_thread_routes(
    router: APIRouter, kit: ServiceKit, threads: dict[str, ThreadApi], rp_path: str
) -> None:
    """The thread routes under one aggregate's member path, when its class has a thread."""
    if rp_path in threads:
        member = f"/{kit.settings.tenant_segment}/{{t}}/{rp_path}/{{aggregate_id}}"
        add_thread_routes(router, kit.gate, threads[rp_path], member, rp_path)


def thread_apis(kit: ServiceKit, collections: set[str]) -> dict[str, ThreadApi]:
    """One ``ThreadApi`` per served class, by its path."""
    return {
        rp_path: ThreadApi(DocumentApi(kit, cls, cascades=cls.name in collections))
        for rp_path, cls in kit.documents.aggregates.items()
    }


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
    theirs = [(method, path) for (method, _), path in route_keys(ours)]
    first, last = (next(i for i, route in enumerate(routes) if route is ours[k]) for k in (0, -1))
    lifted: list[BaseRoute] = []
    kept: list[BaseRoute] = []
    for route in routes[last + 1 :]:
        (lifted if _lifts(route, theirs) else kept).append(route)
    routes[first:] = [*lifted, *routes[first : last + 1], *kept]


def _lifts(route: BaseRoute, theirs: Sequence[tuple[str, str]]) -> bool:
    """Whether ``route`` has a method and path more specific than one of the toolkit's ``(method, path)``."""
    return any(
        method == toolkit_method and _more_specific(path, toolkit_path)
        for (method, _), path in route_keys([route])
        for toolkit_method, toolkit_path in theirs
    )
