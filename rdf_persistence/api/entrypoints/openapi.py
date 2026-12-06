"""The OpenAPI document of the service: what each route takes and answers, over the schema (PD-13, PD-24).

The router builds its routes from the schema, and so does this module build what the document says
about them: for each aggregate type the listing with a query parameter per filterable slot, the
request and response bodies, the version headers, and the problem responses the error matrix gives
the route. The bodies refer to component schemas that ``rp-generate`` wrote at generation time, over
the application's schema and the toolkit's own (``generation.components``); ``install_openapi`` reads
those files when the service is installed and adds the schemas to the document when it is first
built, so a running service needs no generator. The tenant routes read their bodies by hand, so
their bodies are declared here too.

The pieces are ``fastapi.openapi.models`` objects, the typed model of the OpenAPI specification;
only the last step, which hands a route to the router, turns them into the mappings FastAPI's
``add_api_route`` takes.
"""

import copy
from collections.abc import Callable, Iterable
from enum import Enum
from http import HTTPMethod, HTTPStatus
from typing import Any, cast

from fastapi import APIRouter, FastAPI
from fastapi.openapi.models import (
    Components,
    Header,
    HTTPBearer,
    MediaType,
    OpenAPI,
    Operation,
    Parameter,
    ParameterInType,
    Reference,
    RequestBody,
    Response,
    Schema,
)
from fastapi.sse import EventSourceResponse
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel, Field

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.access.services.access import ACTIONS
from rdf_persistence.api.entrypoints import problems
from rdf_persistence.api.entrypoints.auth import BEARER_SCHEME
from rdf_persistence.api.entrypoints.catalogue_openapi import (
    LISTING_ANSWER,
    lookup_media,
    lookup_parameters,
    parameter_ref,
    shared_parameters,
    stream_media,
    summary_page_name,
    summary_schemas,
)
from rdf_persistence.api.entrypoints.create_body import create_body
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    CollectionPage,
    InUseProblem,
    LabelUpdate,
    LookupItem,
    LookupPage,
    MemberPage,
    PrefixDeclarationBody,
    PrefixProblem,
    Problem,
    ProblemKind,
    ReferrerPage,
    TenantCreate,
    TransitionPage,
    TransitionRequest,
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
    WriteResult,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import (
    ALLOWED_ACTIONS,
    ETAG,
    HELD_ROLES,
    IF_MATCH,
    LAST_EVENT_ID,
    LINK,
    LOCATION,
    OPERATION_INDEX,
    RECORD_ETAG,
    allowed_actions_value,
)
from rdf_persistence.api.entrypoints.problems import WWW_AUTHENTICATE
from rdf_persistence.api.services.components import JsonSchema, component_schemas, served_folders
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    PrefixEntry,
    PrefixList,
)
from rdf_persistence.collaboration.services.prefixes import DECLARATION
from rdf_persistence.collaboration.services.reference_collections import collection_classes
from rdf_persistence.core.domain.media import JSON, JSON_LD, PROBLEM_JSON, REPRESENTATIONS
from rdf_persistence.core.services.artifacts import COMPONENT_REFERENCES, PROPERTIES, REF
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListRequest,
    Page,
    PagePosition,
)
from rdf_persistence.persistence.services.list_parameters import CURSOR, FIELDS, ID
from rdf_persistence.persistence.services.listing import (
    CONTAINS,
    DESCENDING,
    MAX_HOPS,
    PATH,
    sort_keys,
)
from rdf_persistence.schema.services.schema_structure import (
    ABSENT,
    LIMIT,
    OFFSET,
    SORT,
    family_kinds,
    family_listable_slots,
    holds_text,
    listable_slots,
    refuses_deletion,
    write_form,
)
from rdf_persistence.schema.services.served_structure import (
    DESCRIPTION,
    holds_iri_value,
    refusing_classes,
)
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary

BEARER_AUTH = "bearerAuth"
DEEP = "deep"  # the query parameter that reads a collection's members through its nested ones
# the query parameter that deletes a collection's members too, and its one value
CASCADE, MEMBERS = "cascade", "members"
_CASCADE_NOTE = (
    "Also delete the members it names or its rule selects, all or nothing; "
    "the members of the collections among them stay."
)
# The toolkit's own bodies, by the class of rp_api_entrypoints.yaml; every route that has one names it here.
TOOLKIT_BODIES = tuple(
    cls.__name__
    for cls in (
        Page,
        PagePosition,
        Problem,
        TenantCreate,
        TenantSummary,
        LabelUpdate,
        LookupItem,
        LookupPage,
        GrantSet,
        ListRequest,
        WriteBatch,
        WriteOperation,
        WriteResult,
        WriteBatchResult,
    )
)
# The bodies of the prefix routes, which only a schema that imports ``rp_prefixes`` mounts (D-5).
PREFIX_BODIES = tuple(
    cls.__name__ for cls in (PrefixDeclarationBody, PrefixEntry, PrefixList, PrefixProblem)
)
DEFAULT = "default"
CURIE_NOTE = "A compact IRI with one of the schema's prefixes is read as the full IRI."
# What FastAPI is given beside the answers and the status of a route: the rest of its operation.
_OPERATION_PARTS = ("parameters", "requestBody", "security")

# What an aggregate listing says of its filters beyond the one parameter per slot (no parameter is added).
PATH_FILTER_DESCRIPTION = (
    f"A filter may go through up to {MAX_HOPS} references: "
    f"`<reference>{PATH}<slot>=<value>` or `<reference>{PATH}<slot>{CONTAINS}=<text>`."
)

# The problems of each kind of route, in the order of the status codes (the error matrix).
_AUTHENTICATED = (problems.INVALID_TOKEN, problems.UNAVAILABLE)
_IN_A_TENANT = (problems.FORBIDDEN, problems.NOT_FOUND)
_READS = (*_AUTHENTICATED, *_IN_A_TENANT, problems.NOT_ACCEPTABLE)
_WRITES = (*_AUTHENTICATED, *_IN_A_TENANT, problems.CONFLICT)
_BODY = (problems.PAYLOAD_TOO_LARGE, problems.UNSUPPORTED_MEDIA_TYPE, problems.INVALID_BODY)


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
            openapi_extra={k: v for k, v in documented.items() if k in _OPERATION_PARTS},
            **route,
        )


def _ref(name: str, pointer: str = "") -> Schema:
    return Schema.model_validate({REF: f"{COMPONENT_REFERENCES}{name}{pointer}"})


def _media(schema: Schema, *types: str) -> dict[str, MediaType]:
    return {media_type: MediaType(schema=schema) for media_type in types}


def _server_sent_event() -> Schema:
    """One event of the stream as a client decodes it: ``event`` and ``data`` always, ``id`` on an activity (#153)."""
    text = Schema(type="string")
    return Schema(
        type="object",
        properties={"event": text, "data": text, "id": text, "retry": Schema(type="integer")},
        required=["event", "data"],
    )


def _document_media(schema: Schema, *, rdf: bool = True) -> dict[str, MediaType]:
    """The representations of a document: JSON by the schema, JSON-LD as an object, the RDF serialisations as text."""
    media = {**_media(schema, JSON), **_media(Schema(type="object"), JSON_LD)}
    return {**media, **_media(Schema(type="string"), *REPRESENTATIONS[2:])} if rdf else media


def _problem(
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
    if kind == problems.INVALID_TOKEN:
        headers[WWW_AUTHENTICATE] = Header(schema=Schema(type="string"))
    if indexed:
        headers[OPERATION_INDEX] = Header(
            description="The 0-based position of the operation the refusal belongs to, if one",
            schema=Schema(type="integer"),
        )
    return Response(
        description=description,
        content=_media(_ref(schema.__name__), PROBLEM_JSON),
        headers=headers or None,
    )


def _success(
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


def _with_caller_headers(read: Response) -> Response:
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


def _parameter(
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


def _header(name: str, description: str) -> Parameter:
    return _parameter(
        name, ParameterInType.header, Schema(type="string"), required=True, description=description
    )


def _query(name: str, schema: Schema, description: str | None = None) -> Parameter:
    return _parameter(name, ParameterInType.query, schema, required=False, description=description)


EXPECTED_VERSION = _header(
    IF_MATCH, "The version of the object being replaced or removed, its ETag."
)
_PAGING = (
    _query(
        LIMIT, _ref(ListRequest.__name__, f"{PROPERTIES}{LIMIT}"), "The most items on the page."
    ),
    _query(
        OFFSET,
        _ref(ListRequest.__name__, f"{PROPERTIES}{OFFSET}"),
        "The position of the first item.",
    ),
)


def route_options(
    summary: str,
    tag: str,
    success: tuple[HTTPStatus, Response],
    kinds: Iterable[ProblemKind],
    *,
    parameters: Iterable[Parameter | Reference] = (),
    request: RequestBody | None = None,
    description: str | None = None,
    indexed: bool = False,
) -> RouteDocs:
    """The documentation of one operation, to register its route with.

    ``success`` is the status of the answer and what it says; ``kinds`` are the problems the route
    can answer with (the error matrix), each with its fixed title and status; ``description`` is
    the operation's longer text, left out when ``None``; ``indexed`` declares the ``Operation-Index``
    header on its problems.
    """
    status, response = success
    responses: dict[str, Response | object] = {str(status.value): response}
    for kind in sorted(kinds, key=lambda k: k.status):
        sharing = [k for k in kinds if k.status == kind.status]
        # a status shared with the in-use kind is answered by its problem: the extras are optional
        schema = InUseProblem if problems.IN_USE in sharing else Problem
        title = " or ".join(k.title for k in sharing)
        responses[str(kind.status)] = _problem(kind, title, schema, indexed=indexed)
    # Any other failure is a problem as well; declaring it keeps FastAPI from adding its own 422.
    responses[DEFAULT] = Response(
        description="Any other problem", content=_media(_ref(Problem.__name__), PROBLEM_JSON)
    )
    return RouteDocs(
        status_code=status,
        summary=summary,
        description=description,
        tags=[tag],
        responses=responses,
        parameters=list(parameters) or None,
        requestBody=request,
        security=[{BEARER_AUTH: []}],
    )


def _body(schema: Schema, *, documents: bool = False) -> RequestBody:
    """A required request body: plain JSON by the schema, and JSON-LD too for a document."""
    media = _document_media(schema, rdf=False) if documents else _media(schema, JSON)
    return RequestBody(required=True, content=media)


def _page_of(items: Schema) -> Schema:
    """A page whose items are of the given schema."""
    return Schema(
        allOf=[_ref(PagePosition.__name__)],
        properties={"items": Schema(type="array", items=items)},
    )


def _member_page_of(items: Schema) -> Schema:
    """A page of members whose items are of the given schema."""
    return Schema(
        allOf=[_ref(MemberPage.__name__)],
        properties={"items": Schema(type="array", items=items)},
    )


class TenantOpenApi:
    """What the document says about each tenant route (PD-13); ``root`` is the tenant root's class."""

    TAG = "tenants"

    def __init__(self, root: ClassDefinition, view: SchemaView | None = None) -> None:
        self._root = _ref(root.name)
        self._view = view

    def listing(self) -> RouteDocs:
        page = _success(_media(_page_of(_ref(TenantSummary.__name__)), JSON))
        kinds = (*_AUTHENTICATED, problems.BAD_QUERY, problems.NOT_ACCEPTABLE)
        return route_options(
            "List the tenants the caller may read",
            self.TAG,
            (HTTPStatus.OK, page),
            kinds,
            parameters=_PAGING,
        )

    def create(self) -> RouteDocs:
        created = _success(_media(_ref(TenantSummary.__name__), JSON), located=True)
        return route_options(
            "Create a tenant",
            self.TAG,
            (HTTPStatus.CREATED, created),
            (*_AUTHENTICATED, *_BODY),
            request=_body(_ref(TenantCreate.__name__)),
        )

    def read_root(self) -> RouteDocs:
        read = _with_caller_headers(_success(_document_media(self._root), versioned=True))
        read.headers = {
            **(read.headers or {}),
            RECORD_ETAG: Header(
                description="the access record's version; send it as `If-Match` to rename the tenant",
                schema=Schema(type="string"),
            ),
        }
        return route_options(
            "Read the root object of a tenant", self.TAG, (HTTPStatus.OK, read), _READS
        )

    def replace_root(self) -> RouteDocs:
        replaced = _success(_document_media(self._root), versioned=True)
        kinds = (*_WRITES, problems.NOT_ACCEPTABLE, *_BODY, problems.PRECONDITION_REQUIRED)
        return route_options(
            "Replace the root object of a tenant",
            self.TAG,
            (HTTPStatus.OK, replaced),
            kinds,
            parameters=[EXPECTED_VERSION],
            request=_body(self._root, documents=True),
        )

    def delete(self) -> RouteDocs:
        deleted = (HTTPStatus.NO_CONTENT, _success(description="Deleted"))
        kinds = (*_WRITES, problems.PRECONDITION_REQUIRED)
        return route_options(
            "Delete a tenant and everything in it",
            self.TAG,
            deleted,
            kinds,
            parameters=[EXPECTED_VERSION],
        )

    def grants(self) -> RouteDocs:
        read = _success(_media(_ref(GrantSet.__name__), JSON), versioned=True)
        return route_options(
            "Read the grants and prohibitions of a tenant",
            self.TAG,
            (HTTPStatus.OK, read),
            (*_AUTHENTICATED, *_IN_A_TENANT),
        )

    def events(self) -> RouteDocs:
        """The stream of a tenant's activities: server-sent events, resumed with ``Last-Event-ID``."""
        stream = Response(
            description="The activities of the tenant, as server-sent events, until the client leaves",
            headers={LINK: Header(description="The JSON-LD context", schema=Schema(type="string"))},
            content=_media(_server_sent_event(), EventSourceResponse.media_type),
        )
        resume = _parameter(
            LAST_EVENT_ID,
            ParameterInType.header,
            Schema(type="string"),
            required=False,
            description="The IRI of the last activity received: the stream continues after it.",
        )
        return route_options(
            "Follow the activities of a tenant",
            self.TAG,
            (HTTPStatus.OK, stream),
            (*_AUTHENTICATED, *_IN_A_TENANT),
            parameters=[resume],
        )

    def lookup(self) -> RouteDocs:
        """The aggregates of any served type that a text finds, as JSON only (catalogue-port D-14)."""
        found = _success(lookup_media())
        return route_options(
            "Look up aggregates across types by text",
            self.TAG,
            (HTTPStatus.OK, found),
            (*_AUTHENTICATED, *_IN_A_TENANT, problems.BAD_QUERY, problems.NOT_ACCEPTABLE),
            parameters=lookup_parameters(),
        )

    def transactions(self) -> RouteDocs:
        """Several aggregates written in one transaction, all or none (PD-14)."""
        written = _success(_media(_ref(WriteBatchResult.__name__), JSON))
        kinds = [
            *_AUTHENTICATED,
            *_IN_A_TENANT,
            problems.CONFLICT,
            problems.KEY_CONFLICT,
            problems.REFUSED,
            problems.PRECONDITION_REQUIRED,
            *_BODY,
        ]
        if self._view is not None and refusing_classes(self._view):
            kinds.append(problems.IN_USE)
        return route_options(
            "Write several aggregates in one transaction",
            self.TAG,
            (HTTPStatus.OK, written),
            kinds,
            request=_body(_ref(WriteBatch.__name__)),
            indexed=True,
        )

    def set_grants(self) -> RouteDocs:
        replaced = _success(_media(_ref(GrantSet.__name__), JSON), versioned=True)
        return route_options(
            "Replace the grants and prohibitions of a tenant",
            self.TAG,
            (HTTPStatus.OK, replaced),
            (*_WRITES, *_BODY, problems.PRECONDITION_REQUIRED),
            parameters=[EXPECTED_VERSION],
            request=_body(_ref(GrantSet.__name__)),
        )

    def set_label(self) -> RouteDocs:
        renamed = _success(_media(_ref(TenantSummary.__name__), JSON), versioned=True)
        return route_options(
            "Rename a tenant",
            self.TAG,
            (HTTPStatus.OK, renamed),
            (*_WRITES, *_BODY, problems.PRECONDITION_REQUIRED),
            parameters=[EXPECTED_VERSION],
            request=_body(_ref(LabelUpdate.__name__)),
        )


def _filter(
    view: SchemaView, cls: ClassDefinition, rp_path: str, name: str, slot: SlotDefinition
) -> Parameter:
    """A query parameter for a slot, typed by the slot's property in the component schema.

    The description of a filter on an IRI says a compact IRI is read as the full one (PD-4).
    """
    pointer = f"{PROPERTIES}{name}" + ("/items" if slot.multivalued else "")
    note = " May be repeated: all the values must be present." if slot.multivalued else ""
    if holds_iri_value(view, slot):
        note += f" {CURIE_NOTE}"
    return _query(
        name, _ref(cls.name, pointer), f"Only the {rp_path} whose {name} is this value.{note}"
    )


def _contains(rp_path: str, name: str) -> Parameter:
    """The ``<name>~`` query parameter of a text slot: a case-insensitive contains filter (PD-8)."""
    return _query(
        f"{name}~",
        Schema(type="string", minLength=1),
        f"Only the {rp_path} whose {name} contains this text, ignoring case. "
        "May be repeated: each must hold.",
    )


class AggregateOpenApi:
    """What the document says about the routes of one aggregate type, served at ``rp_path`` (PD-13)."""

    def __init__(
        self,
        view: SchemaView,
        cls: ClassDefinition,
        rp_path: str,
        *,
        cascades: bool,
        wholes: frozenset[str],
        write_set: Iterable[str],
    ) -> None:
        """``cascades`` is true for a collection class: its delete takes ``cascade`` (PD-8).

        ``wholes`` holds the IRIs of the classes another class depends on (PD-4); ``write_set``
        the classes that have a write form, the body of a create or replace (D-8).
        """
        self._view, self._cls, self._tag = view, cls, rp_path
        self._cascades = cascades
        self._wholes = wholes
        self._kinds = family_kinds(view, cls)
        self._schema = (
            _ref(cls.name)
            if len(self._kinds) == 1
            else Schema(anyOf=[_ref(kind.name) for kind in self._kinds])
        )
        written = set(write_set)
        forms = [_ref(write_form(k.name) if k.name in written else k.name) for k in self._kinds]
        self._write = forms[0] if len(forms) == 1 else Schema(anyOf=forms)
        self._create = create_body(view, cls, self._kinds, written)

    def _filters(self, name: str, slot: SlotDefinition) -> list[Parameter]:
        """The equality parameter of a slot, then its ``<name>~`` contains one when it holds text.

        The equality parameter is typed by the slot of the first class of the family that has it.
        """
        kind = next((k for k in self._kinds if name in listable_slots(self._view, k)), self._cls)
        filters = [_filter(self._view, kind, self._tag, name, slot)]
        if holds_text(self._view, slot):
            filters.append(_contains(self._tag, name))
        return filters

    def _query_parameters(self) -> list[Parameter | Reference]:
        slots = family_listable_slots(self._view, self._cls)
        order = (
            f"The key to order by; a {DESCENDING} sign before it orders descending. "
            "By IRI if absent."
        )
        return [
            *(p for name, slot in sorted(slots.items()) for p in self._filters(name, slot)),
            *_PAGING,
            parameter_ref(ID),
            parameter_ref(FIELDS),
            parameter_ref(CURSOR),
            _query(SORT, Schema(type="string", enum=sort_keys(self._view, self._cls)), order),
            _query(
                ABSENT,
                Schema(type="array", items=Schema(type="string", enum=sorted(slots))),
                "Only the aggregates with no value for this slot. May be repeated: each must hold.",
            ),
        ]

    def listing(self) -> RouteDocs:
        # the page of full bodies as it was, or the summary page when ``fields`` is given (D-8)
        body_page = _page_of(self._schema)
        summary_page = _ref(summary_page_name(self._cls))
        pages = _document_media(Schema(anyOf=[body_page, summary_page]), rdf=False)
        page = _success({**pages, **stream_media(self._cls)}, description=LISTING_ANSWER)
        return route_options(
            f"List the {self._tag}",
            self._tag,
            (HTTPStatus.OK, page),
            (*_READS, problems.BAD_QUERY),
            parameters=self._query_parameters(),
            description=PATH_FILTER_DESCRIPTION,
        )

    def create(self) -> RouteDocs:
        created = _success(_document_media(self._schema), versioned=True, located=True)
        return route_options(
            f"Create a {self._cls.name}",
            self._tag,
            (HTTPStatus.CREATED, created),
            (
                *_AUTHENTICATED,
                *_IN_A_TENANT,
                problems.KEY_CONFLICT,
                problems.NOT_ACCEPTABLE,
                *_BODY,
            ),
            request=_body(self._create, documents=True),
        )

    def read(self) -> RouteDocs:
        read = _with_caller_headers(_success(_document_media(self._schema), versioned=True))
        return route_options(f"Read a {self._cls.name}", self._tag, (HTTPStatus.OK, read), _READS)

    def members(self) -> RouteDocs:
        """``GET …/{aggregate_id}/members``: a page of the members of a collection (PD-7)."""
        item = Schema(type="object", properties={"id": Schema(type="string")}, required=["id"])
        page = _success(_document_media(_member_page_of(item), rdf=False))
        deep = _query(
            DEEP,
            Schema(type="boolean"),
            "Also the members of the collections it holds, each collection once; "
            "for a collection that nests, its sub-collections are entered and not listed.",
        )
        return route_options(
            f"List the members of a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*_READS, problems.BAD_QUERY),
            parameters=[deep, *_PAGING],
        )

    def referrers(self) -> RouteDocs:
        """``GET …/{aggregate_id}/referrers``: a page of what refers to the aggregate (PD-8)."""
        page = _success(_media(_ref(ReferrerPage.__name__), JSON))
        return route_options(
            f"List what refers to a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*_READS, problems.BAD_QUERY),
            parameters=[
                _query(
                    "with",
                    Schema(type="string", enum=["label"]),
                    "Also each referrer's label, read for this page.",
                ),
                *_PAGING,
            ],
        )

    def collections(self) -> RouteDocs:
        """``GET …/{aggregate_id}/collections``: a page of the collections that hold the aggregate."""
        page = _success(_media(_ref(CollectionPage.__name__), JSON))
        return route_options(
            f"List the collections that hold a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*_READS, problems.BAD_QUERY),
            parameters=_PAGING,
        )

    def transitions(self) -> RouteDocs:
        """``GET …/{aggregate_id}/transitions``: a page of the moves of the aggregate, oldest first."""
        page = _success(_media(_ref(TransitionPage.__name__), JSON))
        return route_options(
            f"The moves of a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*_READS, problems.BAD_QUERY),
            parameters=_PAGING,
        )

    def replace(self) -> RouteDocs:
        replaced = _success(_document_media(self._schema), versioned=True)
        kinds = (
            *_WRITES,
            problems.KEY_CONFLICT,
            problems.NOT_ACCEPTABLE,
            *_BODY,
            problems.PRECONDITION_REQUIRED,
        )
        return route_options(
            f"Replace a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, replaced),
            kinds,
            parameters=[EXPECTED_VERSION],
            request=_body(self._write, documents=True),
        )

    def transition(self) -> RouteDocs:
        """``POST …/{aggregate_id}/transitions``: move the aggregate along its workflow."""
        moved = _success(_document_media(self._schema), versioned=True)
        kinds = (
            *_WRITES,
            problems.NOT_ACCEPTABLE,
            *_BODY,
            problems.PRECONDITION_REQUIRED,
        )
        return route_options(
            f"Move a {self._cls.name} along its workflow",
            self._tag,
            (HTTPStatus.OK, moved),
            kinds,
            parameters=[EXPECTED_VERSION],
            request=_body(_ref(TransitionRequest.__name__)),
        )

    def remove(self) -> RouteDocs:
        deleted = (HTTPStatus.NO_CONTENT, _success(description="Deleted"))
        kinds = [*_WRITES]
        if refuses_deletion(self._view, self._cls.name):
            kinds.append(problems.IN_USE)
        # a whole's delete removes its dependent parts, and a cascade above max_roots is refused
        if self._view.get_uri(self._cls.name, expand=True) in self._wholes:
            kinds.append(problems.PAYLOAD_TOO_LARGE)
        parameters = [EXPECTED_VERSION]
        if self._cascades:
            parameters.append(_query(CASCADE, Schema(type="string", enum=[MEMBERS]), _CASCADE_NOTE))
            # the cascade may be refused for a member too, or name too many roots (PD-8)
            wanted = [problems.BAD_QUERY, problems.PAYLOAD_TOO_LARGE]
            if refusing_classes(self._view):
                wanted.append(problems.IN_USE)
            kinds.extend(kind for kind in wanted if kind not in kinds)
        return route_options(
            f"Delete a {self._cls.name}",
            self._tag,
            deleted,
            (*kinds, problems.PRECONDITION_REQUIRED),
            parameters=parameters,
        )


def component_roots(kit: ServiceKit) -> list[str]:
    """The classes the routes mention: the aggregate types, the tenant root and the toolkit's bodies."""
    classes = [
        *(
            kind
            for cls in kit.documents.aggregates.values()
            for kind in family_kinds(kit.view, cls)
        ),
        kit.documents.tenant_root,
    ]
    refusing = [InUseProblem.__name__] if refusing_classes(kit.view) else []
    collecting = (
        [MemberPage.__name__, CollectionPage.__name__] if collection_classes(kit.view) else []
    )
    moving = (
        [TransitionRequest.__name__, TransitionPage.__name__]
        if any(
            kit.workflows.for_class(cls.name) is not None
            for cls in kit.documents.aggregates.values()
        )
        else []
    )
    prefixes = PREFIX_BODIES if kit.view.get_class(DECLARATION) is not None else ()
    return [
        *(cls.name for cls in classes),
        *(write_form(name) for name in kit.write_set),
        *TOOLKIT_BODIES,
        *prefixes,
        *refusing,
        *collecting,
        *moving,
        ReferrerPage.__name__,
    ]


def _target_in(raw: dict[str, JsonSchema], pointer: str) -> JsonSchema:
    """A copy of what ``#/components/schemas/<C>/properties/<p>[/items]`` points at, without its description."""
    name, *path = pointer.removeprefix(COMPONENT_REFERENCES).split("/")
    target = raw[name]
    for step in path:
        target = target[step]
    return {k: copy.deepcopy(v) for k, v in target.items() if k != DESCRIPTION}


def _inline_property_refs(document: OpenAPI, raw: dict[str, JsonSchema]) -> None:
    """Replace each parameter schema that points into a property by a copy of its target in ``raw`` (PD-4).

    openapi-typescript renders such a pointer as an indexed access on an optional property, which
    ``tsc --strict`` rejects. FastAPI's model keeps the path items of the routes as plain mappings
    (``paths`` is typed ``PathItem | Any``); a path item it did validate has no such parameters.
    """
    paths: list[object] = list((document.paths or {}).values())
    for path in (p for p in paths if isinstance(p, dict)):
        for method in HTTPMethod:
            for parameter in path.get(method.lower(), {}).get("parameters", []):
                pointer = parameter.get("schema", {}).get(
                    REF, ""
                )  # a shared parameter has no schema here
                if PROPERTIES in pointer:
                    parameter["schema"] = _target_in(raw, pointer)


def _without_item_schemas(document: dict[str, object]) -> dict[str, object]:
    """``document`` less the ``itemSchema`` FastAPI puts on a stream: it is OpenAPI 3.2's, this document is 3.1.

    The routes declare their stream as a ``schema`` of their own, which stays.
    """
    for operations in cast(dict[str, dict[str, dict]], document.get("paths", {})).values():
        for operation in operations.values():
            for response in operation.get("responses", {}).values():
                for media in response.get("content", {}).values():
                    media.pop("itemSchema", None)
    return document


def _listed(registered: Iterable[type[BaseModel]]) -> list[type[BaseModel]]:
    """The registered refusal problems the document lists: each class once, ``Problem`` itself left out."""
    return list(dict.fromkeys(c for c in registered if c is not Problem))


# The two component names FastAPI writes itself.
FASTAPI_COMPONENTS = ("HTTPValidationError", "ValidationError")


def _refusal_components(
    listed: list[type[BaseModel]], taken: dict[str, JsonSchema]
) -> dict[str, JsonSchema]:
    """The component schema of each listed class, its ``$defs`` beside it.

    A definition several classes bring is listed once when its bodies are equal.

    Raises:
        ValueError: A class has the name of a component already there, of another listed class
            or of one FastAPI names; or a definition it brings is one FastAPI names, or has
            the name of a component already there with another body.
    """
    found: dict[str, JsonSchema] = {}
    for cls in listed:
        schema = cls.model_json_schema(ref_template=f"{COMPONENT_REFERENCES}{{model}}")
        defs = schema.pop("$defs", {})
        name = cls.__name__
        if name in taken or name in found or name in FASTAPI_COMPONENTS:
            raise ValueError(f"refusal problem {name} is already a component schema")
        found[name] = schema
        for entry, body in defs.items():
            if entry in FASTAPI_COMPONENTS:
                raise ValueError(
                    f"refusal problem {name} brings {entry}, a component FastAPI names"
                )
            held = taken.get(entry, found.get(entry))
            if held is None:
                found[entry] = body
            elif held != body:
                raise ValueError(
                    f"refusal problem {name} brings {entry}, already a component schema with another body"
                )
    return found


def _accepting_refusals(
    document: dict[str, object], tags: set[str], refs: list[dict[str, str]]
) -> None:
    """Widen, in the dumped ``document``, the answers a rule's refusal can take, to also accept ``refs``.

    That is the ``409`` and ``422`` of a create or replace under an aggregate tag, and the
    ``default`` of every operation: each problem schema becomes ``{"anyOf": [former, *refs]}``.
    An answer with no problem schema (a consumer's own route) stays as it is.
    """

    def widen(responses: dict, status: str) -> None:
        media = responses.get(status, {}).get("content", {}).get(PROBLEM_JSON)
        if media is not None and media.get("schema") is not None:
            media["schema"] = {"anyOf": [media["schema"], *refs]}

    for item in cast(dict[str, dict[str, Any]], document.get("paths", {})).values():
        for method, operation in item.items():
            responses = operation.get("responses") if isinstance(operation, dict) else None
            if responses is None:
                continue
            operation_tags = operation.get("tags") or [None]
            if method in ("post", "put") and operation_tags[0] in tags:
                widen(responses, "409")
                widen(responses, "422")
            widen(responses, "default")


def install_openapi(app: FastAPI, kit: ServiceKit) -> None:
    """Make ``app`` publish the component schemas of the routes and the bearer scheme in its document.

    The schemas are those the generator wrote next to the application's context and in the toolkit's
    own package, read now so that a generated folder without them stops the service at start-up.
    The classes of ``kit.refusal_problems`` are listed too, as components and in the answers a rule's
    refusal can take (create and replace ``409``/``422``, every ``default``).

    Raises:
        OSError: The generated folder has no components file (it was generated by an older toolkit).
        ValueError: A registered refusal problem is named like a component schema already there,
            like another listed class or like one FastAPI names (``HTTPValidationError``,
            ``ValidationError``); or a definition it brings has one of FastAPI's two names (any
            body) or the name of a component already there with another body. An equal shared
            definition is listed once.
    """
    raw = component_schemas(served_folders(), kit.generated_folder, component_roots(kit))
    listed = _listed(kit.refusal_problems)
    refusals = _refusal_components(listed, taken=raw)
    refs = [{REF: f"{COMPONENT_REFERENCES}{cls.__name__}"} for cls in listed]
    summaries = summary_schemas(kit.view, kit.documents.aggregates.values(), raw)
    schemas = {
        name: Schema.model_validate(s) for name, s in {**raw, **refusals, **summaries}.items()
    }
    build = app.openapi

    def openapi() -> dict[str, object]:
        if app.openapi_schema is None:
            document = OpenAPI.model_validate(_without_item_schemas(build()))
            components = document.components or Components()
            components.schemas = dict(sorted({**(components.schemas or {}), **schemas}.items()))
            components.parameters = shared_parameters()
            components.securitySchemes = {BEARER_AUTH: HTTPBearer(scheme=BEARER_SCHEME)}
            document.components = components
            _inline_property_refs(document, raw)
            app.openapi_schema = document.model_dump(by_alias=True, exclude_none=True, mode="json")
            if refs:
                _accepting_refusals(app.openapi_schema, set(kit.documents.aggregates), refs)
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]
