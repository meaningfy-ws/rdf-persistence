"""The pieces of the OpenAPI document that every route's documentation is built from (PD-13, PD-24).

``RouteDocs`` is what the document says about one route; the builders below make its fragments: a
reference to a component schema, the media of an answer, a problem, a success, a parameter, a
request body and a page. ``route_options`` joins them into the operation of a route. The constants
they read are in ``route_doc_constants``, beneath this module.

The pieces are ``fastapi.openapi.models`` objects, the typed model of the OpenAPI specification;
only the last step, which hands a route to the router, turns them into the mappings FastAPI's
``add_api_route`` takes.
"""

from collections.abc import Callable, Iterable
from enum import Enum
from http import HTTPMethod, HTTPStatus
from typing import Any

from fastapi import APIRouter
from fastapi.openapi.models import (
    Header,
    MediaType,
    Operation,
    Parameter,
    ParameterInType,
    Reference,
    RequestBody,
    Response,
    Schema,
)
from pydantic import BaseModel, Field

from rdf_persistence.access.services.access import ACTIONS
from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    InUseProblem,
    MemberPage,
    Problem,
    ProblemKind,
)
from rdf_persistence.api.entrypoints.need import Need, described
from rdf_persistence.api.entrypoints.negotiation import (
    ALLOWED_ACTIONS,
    ETAG,
    HELD_ROLES,
    IF_MATCH,
    LOCATION,
    OPERATION_INDEX,
    allowed_actions_value,
)
from rdf_persistence.api.entrypoints.problems import WWW_AUTHENTICATE
from rdf_persistence.api.entrypoints.route_doc_constants import (
    BEARER_AUTH,
    DEFAULT,
    OPERATION_PARTS,
)
from rdf_persistence.core.domain.media import JSON, JSON_LD, PROBLEM_JSON, REPRESENTATIONS
from rdf_persistence.core.services.artifacts import COMPONENT_REFERENCES, PROPERTIES, REF
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListRequest,
    PagePosition,
)
from rdf_persistence.schema.services.schema_families import LIMIT, OFFSET
from rdf_persistence.schema.services.served_structure import DESCRIPTION


class RouteDocs(Operation):
    """What the document says about one route: its OpenAPI operation, and the status of its success answer."""

    status_code: HTTPStatus = Field(exclude=True)

    def add_to(
        self,
        router: APIRouter,
        path: str,
        method: HTTPMethod,
        endpoint: Callable[..., object],
        **route: Any,
    ) -> None:
        """Register ``endpoint`` on ``router`` at ``path``, documented as this says.

        The answers are declared whole, with a ``default``, which keeps FastAPI from adding its own
        422; the parameters, the request body and the security go in as the operation's extras.
        ``route`` holds any more of ``add_api_route``'s arguments (a ``response_class``).
        """
        documented = self.model_dump(by_alias=True, exclude_none=True, mode="json")
        router.add_api_route(
            path,
            endpoint,
            methods=[method],
            response_model=None,
            status_code=self.status_code,
            summary=self.summary,
            description=self.description,
            tags=list[str | Enum](self.tags or []),
            responses=documented["responses"],
            openapi_extra={k: v for k, v in documented.items() if k in OPERATION_PARTS},
            **route,
        )


def ref(name: str, pointer: str = "") -> Schema:
    return Schema.model_validate({REF: f"{COMPONENT_REFERENCES}{name}{pointer}"})


def media(schema: Schema, *types: str) -> dict[str, MediaType]:
    return {media_type: MediaType(schema=schema) for media_type in types}


def server_sent_event() -> Schema:
    """One event of the stream as a client decodes it: ``event`` and ``data`` always, ``id`` on an activity (#153)."""
    text = Schema(type="string")
    return Schema(
        type="object",
        properties={"event": text, "data": text, "id": text, "retry": Schema(type="integer")},
        required=["event", "data"],
    )


def document_media(schema: Schema, *, rdf: bool = True) -> dict[str, MediaType]:
    """The representations of a document: JSON by the schema, JSON-LD as an object, the RDF serialisations as text."""
    shown = {**media(schema, JSON), **media(Schema(type="object"), JSON_LD)}
    return {**shown, **media(Schema(type="string"), *REPRESENTATIONS[2:])} if rdf else shown


def problem(
    kind: ProblemKind,
    description: str,
    schema: type[BaseModel] = Problem,
    *,
    indexed: bool = False,
) -> Response:
    """The answer for ``kind``; ``description`` names every title of the route that shares its status.

    ``indexed``: the answer of a batch names the failing operation in ``Operation-Index`` when the
    refusal belongs to one.
    """
    headers: dict[str, Header | Reference] = {}
    if kind == problem_kinds.INVALID_TOKEN:
        headers[WWW_AUTHENTICATE] = Header(schema=Schema(type="string"))
    if indexed:
        headers[OPERATION_INDEX] = Header(
            description="The 0-based position of the operation the refusal belongs to, if one",
            schema=Schema(type="integer"),
        )
    return Response(
        description=description,
        content=media(ref(schema.__name__), PROBLEM_JSON),
        headers=headers or None,
    )


def success(
    content: dict[str, MediaType] | None = None,
    *,
    versioned: bool = False,
    located: bool = False,
    description: str = "Success",
) -> Response:
    headers: dict[str, Header | Reference] = {
        **({ETAG: Header(schema=Schema(type="string"))} if versioned else {}),
        **({LOCATION: Header(schema=Schema(type="string", format="uri"))} if located else {}),
    }
    return Response(description=description, headers=headers or None, content=content)


def with_caller_headers(read: Response) -> Response:
    """``read`` with the ``Allowed-Actions`` (PD-10) and ``Held-Roles`` (DEC-6) headers documented."""
    read.headers = {
        **(read.headers or {}),
        ALLOWED_ACTIONS: Header(
            description=f"what the caller may do here, comma separated, in the order {allowed_actions_value(ACTIONS)}",
            schema=Schema(type="string"),
        ),
        HELD_ROLES: Header(
            description="the names of the roles the caller holds here, sorted and comma separated; empty when it holds none",
            schema=Schema(type="string"),
        ),
    }
    return read


def parameter(
    name: str, where: ParameterInType, schema: Schema, *, required: bool, description: str | None
) -> Parameter:
    # the field is called ``in``, a keyword, so the model takes it by its alias
    return Parameter.model_validate(
        {
            "name": name,
            "in": where,
            "required": required,
            DESCRIPTION: description,
            "schema": schema,
        }
    )


def header(name: str, description: str) -> Parameter:
    return parameter(
        name, ParameterInType.header, Schema(type="string"), required=True, description=description
    )


def query(name: str, schema: Schema, description: str | None = None) -> Parameter:
    return parameter(name, ParameterInType.query, schema, required=False, description=description)


EXPECTED_VERSION = header(
    IF_MATCH, "The version of the object being replaced or removed, its ETag."
)
PAGING = (
    query(LIMIT, ref(ListRequest.__name__, f"{PROPERTIES}{LIMIT}"), "The most items on the page."),
    query(
        OFFSET,
        ref(ListRequest.__name__, f"{PROPERTIES}{OFFSET}"),
        "The position of the first item.",
    ),
)
TARGET_QUERY = parameter(
    "target",
    ParameterInType.query,
    Schema(type="string", format="uri"),
    required=True,
    description="The IRI of the aggregate the route is about.",
)


def route_options(
    summary: str,
    tag: str,
    success: tuple[HTTPStatus, Response],
    kinds: Iterable[ProblemKind],
    *,
    need: Need,
    parameters: Iterable[Parameter | Reference] = (),
    request: RequestBody | None = None,
    description: str | None = None,
    indexed: bool = False,
) -> RouteDocs:
    """The documentation of one operation, to register its route with.

    ``success`` is the status of the answer and what it says; ``kinds`` are the problems the route
    can answer with (the error matrix), each with its fixed title and status; ``need`` is what the
    route's gate asks, and its sentence opens the description; ``description`` is the operation's
    longer text, which follows it; ``indexed`` declares the ``Operation-Index`` header on its
    problems.
    """
    status, response = success
    responses: dict[str, Response | object] = {str(status.value): response}
    for kind in sorted(kinds, key=lambda k: k.status):
        sharing = [k for k in kinds if k.status == kind.status]
        # a status shared with the in-use kind is answered by its problem: the extras are optional
        schema = InUseProblem if problem_kinds.IN_USE in sharing else Problem
        title = " or ".join(k.title for k in sharing)
        responses[str(kind.status)] = problem(kind, title, schema, indexed=indexed)
    # Any other failure is a problem as well; declaring it keeps FastAPI from adding its own 422.
    responses[DEFAULT] = Response(
        description="Any other problem", content=media(ref(Problem.__name__), PROBLEM_JSON)
    )
    return RouteDocs(
        status_code=status,
        summary=summary,
        description=described(need, description),
        tags=[tag],
        responses=responses,
        parameters=list(parameters) or None,
        requestBody=request,
        security=[{BEARER_AUTH: []}],
    )


def body(schema: Schema, *, documents: bool = False) -> RequestBody:
    """A required request body: plain JSON by the schema, and JSON-LD too for a document."""
    content = document_media(schema, rdf=False) if documents else media(schema, JSON)
    return RequestBody(required=True, content=content)


def page_of(items: Schema) -> Schema:
    """A page whose items are of the given schema."""
    return Schema(
        allOf=[ref(PagePosition.__name__)],
        properties={"items": Schema(type="array", items=items)},
    )


def member_page_of(items: Schema) -> Schema:
    """A page of members whose items are of the given schema."""
    return Schema(
        allOf=[ref(MemberPage.__name__)],
        properties={"items": Schema(type="array", items=items)},
    )
