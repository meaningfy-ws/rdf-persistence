"""The generic router: tenant routes, and aggregate routes for every type of the schema (PD-13, PD-14).

The routes are built when the service is installed, from the schema as it is then: a class added to the
model and a restart add its routes. Each route names the action it needs (PD-9); the access check runs
as a dependency, so a refused request never reaches the route's own code. Writes carry the version
of what they replace in ``If-Match`` (428 without, 409 when stale).

A listing (``GET /{tenant_segment}/{t}/{rp_path}``) needs ``read`` on the tenant: a permission on one
aggregate alone lists nothing. It leaves out the aggregates a Prohibition of ``read`` hides from the
caller, before it counts and pages. It is JSON or JSON-LD, never Turtle (PD-15).
"""

import json
import logging
from collections.abc import Awaitable, Callable, Iterable
from http import HTTPMethod, HTTPStatus

from fastapi import APIRouter, Depends, Request, Response
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.api.entrypoints.aggregate_openapi import AggregateOpenApi
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.catalogue_routes import (
    accepted_aggregate_listing_type,
    add_lookup_route,
    stream_listing,
    summary_listing,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    CollectionPage,
    CollectionRef,
    LabelUpdate,
    MemberPage,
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
    HELD_ROLES,
    IF_MATCH,
    RECORD_ETAG,
    accepted_listing_type,
    accepted_media_type,
    allowed_actions_value,
    etag_of,
    held_roles_value,
    matched_version,
    request_media_type,
)
from rdf_persistence.api.entrypoints.prefix_routes import add_prefix_routes
from rdf_persistence.api.entrypoints.responses import (
    document_response,
    model_response,
    page_response,
)
from rdf_persistence.api.entrypoints.route_doc_constants import DEEP
from rdf_persistence.api.entrypoints.sse import add_events_route
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import MemberList
from rdf_persistence.collaboration.services.reference_collections import collection_classes
from rdf_persistence.collaboration.services.referrer_naming import located
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    CommitTooLarge,
    InvalidBody,
    NotFound,
    PayloadTooLarge,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import (
    ACCEPT,
    CONTENT_LENGTH,
    CONTENT_TYPE,
    JSON,
    JSON_LD,
    NDJSON,
)
from rdf_persistence.core.services.artifacts import CONTEXT_FILE, CONTEXT_KEY
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.catalogue import members_plan
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    ListRequest,
    Page,
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.persistence.services.list_parameters import FIELDS, http_list_request
from rdf_persistence.persistence.services.listing import (
    items_of,
    page_request,
    total_of,
)
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema_structure import (
    LABEL,
    is_service_written,
    stored_file_class,
)
from rdf_persistence.schema.services.specificity import most_specific
from rdf_persistence.schema.services.vocabulary import predicate
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary

log = logging.getLogger(__name__)

CONTEXT_ROUTE = "context"
TRANSACTIONS_ROUTE = "rp-transactions"
CASCADE = "cascade"
CASCADE_MEMBERS = "members"
REFERRERS_REFUSAL = "the referrers of an aggregate are listed by IRI and slot; only with, limit and offset are taken"
WITH = "with"  # the query parameter that adds to a listed item what it names
WITH_LABEL = "label"
TRANSITIONS_REFUSAL = (
    "the moves of an aggregate are listed oldest first; only limit and offset are taken"
)
COLLECTIONS_REFUSAL = (
    "the collections of an aggregate are listed by IRI; only limit and offset are taken"
)


def collection_items(
    view: SchemaView, iris: Iris, listed: MemberList, heads: Iterable[AggregateHead]
) -> list[CollectionRef]:
    """One ``CollectionRef`` per head that is of a collection class, in head order (DEC-1, DEC-2).

    ``collection_class`` is the most specific of the collection classes among the head's types;
    ``by_rule`` is membership of ``listed.by_rule_iris``; the address is ``located``'s (that of the most
    specific served root that holds it), or neither part. An IRI of ``listed`` with no head (deleted
    since) gives no item.
    """
    classes = collection_classes(view)
    by_rule = set(listed.by_rule_iris or [])
    items: list[CollectionRef] = []
    for head in heads:
        chosen = most_specific(
            view, {classes[URIRef(t)] for t in head.head_types if URIRef(t) in classes}
        )
        if chosen is None:
            continue
        path, found = located(view, iris, chosen, head.head_iri) or (None, None)
        items.append(
            CollectionRef(
                collection=head.head_iri,
                collection_class=chosen,
                collection_rp_path=path,
                collection_id=found,
                by_rule=head.head_iri in by_rule,
            )
        )
    return items


def _last_segment(path_or_iri: str) -> str:
    return path_or_iri.rstrip("/").rsplit("/", 1)[-1]


def _media_type_of(operation: WriteOperation) -> str | None:
    """The media type string of an operation's body, as the model carries its enum values (D-7); none when absent."""
    return None if operation.content_type is None else str(operation.content_type)


async def limited_body(request: Request, limit: int) -> bytes:
    """The body of the request, if it is at most ``limit`` bytes.

    A ``Content-Length`` over the limit is refused before a byte is read, and a body without one
    (chunked) is refused as soon as it has outgrown the limit.

    Raises:
        PayloadTooLarge: The body is larger than ``limit``.
    """
    refusal = PayloadTooLarge(f"a body holds at most {limit} bytes")
    declared = request.headers.get(CONTENT_LENGTH, "")
    if declared.isdigit() and int(declared) > limit:
        raise refusal
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise refusal
        chunks.append(chunk)
    return b"".join(chunks)


def member_query(params: Iterable[tuple[str, str]]) -> tuple[bool, int, int]:
    """``(deep, limit, offset)`` of the query string of a collection's members (PD-4).

    ``deep`` is ``true`` or ``false`` in lower case, given once, and ``false`` when absent; paging is
    the listings' own. A filter, ``absent`` or ``sort`` is refused: the members are listed by IRI.

    Raises:
        BadQuery: ``deep`` is neither ``true`` nor ``false`` or is given twice, paging is out of
            range, or the query holds a filter, ``absent`` or ``sort``.
    """
    pairs = list(params)
    deep = [value for name, value in pairs if name == DEEP]
    if len(deep) > 1 or any(value not in ("true", "false") for value in deep):
        raise BadQuery("deep is true or false")
    request = page_request(
        ((name, value) for name, value in pairs if name != DEEP),
        "the members of a collection are listed by IRI; only deep, limit and offset are taken",
    )
    return deep == ["true"], request.limit, request.offset


def referrer_query(params: Iterable[tuple[str, str]]) -> tuple[bool, ListRequest]:
    """``(labelled, paging)`` of the query string of an aggregate's referrers (D-3).

    ``labelled`` is ``True`` for ``with=label`` given once, ``False`` when ``with`` is absent;
    paging is the listings' own. A filter, ``absent`` or ``sort`` is refused.

    Raises:
        BadQuery: ``with`` is not ``label`` or is given twice, paging is out of range, or the query
            holds a filter, ``absent`` or ``sort``.
    """
    pairs = list(params)
    asked = [value for name, value in pairs if name == WITH]
    if asked not in ([], [WITH_LABEL]):
        raise BadQuery("with is label, given once")
    request = page_request(((n, v) for n, v in pairs if n != WITH), REFERRERS_REFUSAL)
    return bool(asked), request


def cascade_of(params: Iterable[tuple[str, str]]) -> bool:
    """Whether the query string of a delete asks for the members to go too (PD-7).

    Absent is ``False``; ``cascade=members`` given once is ``True``.

    Raises:
        BadQuery: ``cascade`` is given twice or with another value.
    """
    values = [value for name, value in params if name == CASCADE]
    if not values:
        return False
    if values != [CASCADE_MEMBERS]:
        raise BadQuery("cascade is members")
    return True


async def read_model[M: BaseModel](request: Request, model: type[M], limit: int) -> M:
    """The JSON body of the request as a ``model``.

    Raises:
        UnsupportedMediaType: The body is not JSON.
        PayloadTooLarge: The body is larger than ``limit`` bytes.
        ValidationError: The body is not valid JSON, or does not fit the model (pydantic's).
    """
    request_media_type(request.headers.get(CONTENT_TYPE), (JSON,))
    return model.model_validate_json(await limited_body(request, limit))


async def _read(
    kit: ServiceKit, cls: ClassDefinition, caller: VerifiedCaller, access: CallerAccess, iri: str
) -> Stored:
    """The aggregate ``iri`` as stored, read in the caller's checked session."""
    principal, guard = Principal(id=caller.principal), kit.guard(caller, access)
    return await kit.aggregates.read(access.tenant, principal, iri, cls, guard=guard)


def _version_reader(
    kit: ServiceKit, cls: ClassDefinition, caller: VerifiedCaller, access: CallerAccess, iri: str
) -> Callable[[], Awaitable[str]]:
    """A read of the version ``iri`` has now, in the caller's checked session, for ``If-Match`` to match."""

    async def current() -> str:
        return (await _read(kit, cls, caller, access, iri))[2]

    return current


def _operation_marker(request: Request) -> Callable[[int | None], None]:
    """Sets ``request.state.operation_index`` to an index, or removes it for ``None`` (PD-13)."""

    def mark(index: int | None) -> None:
        if index is not None:
            request.state.operation_index = index
        elif hasattr(request.state, "operation_index"):
            del request.state.operation_index

    return mark


class DocumentApi:
    """Reads, creates, replaces and removes the documents of one class of the schema (PD-14)."""

    def __init__(self, kit: ServiceKit, cls: ClassDefinition, *, cascades: bool = False) -> None:
        self._kit = kit
        self._cls = cls
        self._cascades = cascades
        self._label = predicate(LABEL)  # skos:prefLabel, what ``with=label`` reads

    def _response(
        self,
        read: Stored,
        iri: str,
        media_type: str,
        *,
        status: HTTPStatus = HTTPStatus.OK,
        location: str | None = None,
    ) -> Awaitable[Response]:
        return document_response(
            self._kit.context_url,
            self._kit.documents,
            read,
            URIRef(iri),
            self._cls,
            media_type,
            status=status,
            location=location,
        )

    async def read(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess, iri: str
    ) -> Response:
        """The document at ``iri``, with what ``caller`` may do there in ``Allowed-Actions`` (PD-10)."""
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        read = await _read(self._kit, self._cls, caller, access, iri)
        response = await self._response(read, iri, media_type)
        actions, roles = await self._kit.guard(caller, access).held(iri)  # a relation role: D-9
        response.headers[ALLOWED_ACTIONS] = allowed_actions_value(actions)
        response.headers[HELD_ROLES] = held_roles_value(roles)
        return response

    async def listing(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """One page of the documents of the class, filtered and sorted as the query string says."""
        media_type = accepted_aggregate_listing_type(
            request.headers.get(ACCEPT), summary=FIELDS in request.query_params
        )
        hidden = self._kit.policy.visible_graphs(caller, access).hidden or []
        asked = http_list_request(
            request.query_params.multi_items(), self._kit.documents.expand_iri
        )
        plan = self._kit.listings.plan(
            self._cls, asked, hidden, expand_iri=self._kit.documents.expand_iri
        )
        if media_type == NDJSON:
            return await stream_listing(request, self._kit, self._cls, caller, access, asked, plan)
        if asked.fields is not None:
            return await summary_listing(self._kit, self._cls, caller, access, asked, plan)
        async with self._kit.checked_session(caller, access) as session:
            answer = await session.page(plan)
        items = [await self._item(*item, media_type) for item in items_of(answer, plan)]
        page = Page(items=items, total=total_of(answer, plan), limit=plan.limit, offset=plan.offset)
        return page_response(self._kit.context_url, page, media_type)

    async def members(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """One page of the members of the collection ``checked`` names, as documents (PD-3).

        The members, their order and ``hidden_count`` are ``Collaboration.members``'s own (DEC-5);
        ``total`` counts those with a stored aggregate, and both are taken before the page is cut.

        Raises:
            NotAcceptable: ``Accept`` is neither JSON nor JSON-LD.
            BadQuery: The query string is not ``deep``, ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
            StoredDataInvalid: A member is of no class the service serves.
        """
        media_type = accepted_listing_type(request.headers.get(ACCEPT))
        deep, limit, offset = member_query(request.query_params.multi_items())
        iri = checked.checked_target
        documents = self._kit.documents
        async with self._kit.checked_session(caller, checked.caller_access) as session:
            await self._require_stored(session, iri)
            async with self._kit.collaboration(checked) as collaboration:
                listed = await collaboration.members(iri, deep=deep)
            stored = await session.heads(listed.member_iris or [])
            wanted = stored[offset : offset + limit]
            graphs: dict[URIRef, Graph] = {}
            if wanted:  # one read for the page's graphs (D-21)
                seen = self._kit.policy.visible_graphs(caller, checked.caller_access)
                slice_page = await session.catalogue.page(members_plan(wanted, seen.hidden or []))
                graphs = dict(slice_page.items)
            items: list[object] = []
            for member in wanted:
                graph = graphs.get(URIRef(member.head_iri))
                if graph is None:  # deleted since the heads were read
                    continue
                item_cls = documents.rendered_class(member.head_types)
                items.append(
                    json.loads(
                        await documents.render(
                            graph, graph_iri(member.head_iri), item_cls, media_type
                        )
                    )
                )
        page = MemberPage(
            items=items,
            total=len(stored),
            limit=limit,
            offset=offset,
            hidden_count=listed.hidden_count or 0,
        )
        return page_response(self._kit.context_url, page, media_type)

    async def referrers(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """One page of the aggregates that refer to the one ``checked`` names (PD-6).

        The referrers, their order and ``hidden_count`` are ``Collaboration.referrers``'s own (DEC-5);
        ``total`` counts those listed, and both are taken before the page is cut. The answer is JSON.
        With ``with=label``, each item of the page that states a label carries it, read in one
        query for the page's items only (D-3).

        Raises:
            BadQuery: The query string is not ``with=label``, ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        labelled, paging = referrer_query(request.query_params.multi_items())
        iri = checked.checked_target
        async with self._kit.checked_session(caller, checked.caller_access) as session:
            await self._require_stored(session, iri)
        async with self._kit.collaboration(checked) as collaboration:
            listed = await collaboration.referrers(iri)
            items = listed.referrers or []
            shown = items[paging.offset : paging.offset + paging.limit]
            if labelled:
                labels = await collaboration.session.root_texts(
                    sorted({r.referrer for r in shown}), self._label
                )
                shown = [
                    r.model_copy(update={"referrer_label": labels.get(r.referrer)}) for r in shown
                ]
        page = ReferrerPage(
            referrers=shown,
            total=len(items),
            limit=paging.limit,
            offset=paging.offset,
            hidden_count=listed.hidden_count,
        )
        return model_response(page)

    async def collections(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """One page of the collections that hold the aggregate ``checked`` names, by name or by rule.

        The collections, ``by_rule`` and ``hidden_count`` are ``Collaboration.collections_of``'s own
        (DEC-4); ``total`` counts those listed, taken before the page is cut. The answer is JSON.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
            StoredDataInvalid: A stored collection holds a rule the schema no longer accepts.
        """
        paging = page_request(request.query_params.multi_items(), COLLECTIONS_REFUSAL)
        iri = checked.checked_target
        async with self._kit.checked_session(caller, checked.caller_access) as session:
            await self._require_stored(session, iri)
            async with self._kit.collaboration(checked) as collaboration:
                listed = await collaboration.collections_of(iri)
            heads = await session.heads(listed.member_iris or [])
        items = collection_items(self._kit.view, self._kit.iris, listed, heads)
        page = CollectionPage(
            collections=items[paging.offset : paging.offset + paging.limit],
            total=len(items),
            limit=paging.limit,
            offset=paging.offset,
            hidden_count=listed.hidden_count,
        )
        return model_response(page)

    async def transitions(self, request: Request, checked: Authorised) -> Response:
        """One page of the recorded moves of the aggregate ``checked`` names, oldest first (DEC-9).

        The records and their order are ``Collaboration.transitions``'s own; ``total`` counts all of
        them, taken before the page is cut. The answer is JSON, ``Accept`` is not negotiated.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        paging = page_request(request.query_params.multi_items(), TRANSITIONS_REFUSAL)
        iri = checked.checked_target
        async with self._kit.collaboration(checked) as collaboration:
            await self._require_stored(collaboration.session, iri)
            moves = await collaboration.transitions(iri)
        page = TransitionPage(
            transitions=moves[paging.offset : paging.offset + paging.limit],
            total=len(moves),
            limit=paging.limit,
            offset=paging.offset,
        )
        return model_response(page)

    async def _require_stored(self, session: Session, iri: str) -> None:
        """The aggregate ``iri`` is stored and of the route's class or one derived from it (PD-4).

        Raises:
            NotFound: Nothing is stored at the IRI, or it is of another class.
        """
        heads = await session.heads([iri])
        if not heads or not self._kit.documents.serves(self._cls, heads[0].head_types):
            raise NotFound(f"no {self._cls.name} {iri}")

    async def _item(self, root: URIRef, graph: Graph, media_type: str) -> object:
        documents = self._kit.documents
        served = documents.rendered_class(map(str, graph.objects(root, RDF.type)), self._cls)
        body = await documents.render(graph, graph_iri(root), served, media_type)
        return json.loads(body)

    async def _body(self, request: Request) -> tuple[bytes, str]:
        """The bytes of the request's body and its media type, once the route takes the type."""
        media_type = request_media_type(request.headers.get(CONTENT_TYPE), (JSON, JSON_LD))
        return await limited_body(request, self._kit.max_body_bytes), media_type

    async def create(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess, rp_path: str
    ) -> Response:
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        data, body_type = await self._body(request)
        iri, read = await self._kit.aggregates.create(
            access.tenant,
            Principal(id=caller.principal),
            self._cls,
            rp_path,
            data,
            body_type,
            represented_as=media_type,
            guard=self._kit.guard(caller, access),
        )
        location = f"{request.url.path.rstrip('/')}/{_last_segment(iri)}"
        return await self._response(
            read, iri, media_type, status=HTTPStatus.CREATED, location=location
        )

    def _version_of(
        self, caller: VerifiedCaller, access: CallerAccess, iri: str
    ) -> Callable[[], Awaitable[str]]:
        """A read of the version ``iri`` has now, in the caller's session, for ``If-Match`` to match."""
        return _version_reader(self._kit, self._cls, caller, access, iri)

    async def replace(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess, iri: str
    ) -> Response:
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._version_of(caller, access, iri)
        )
        data, body_type = await self._body(request)
        read = await self._kit.aggregates.replace(
            access.tenant,
            Principal(id=caller.principal),
            self._cls,
            iri,
            data,
            body_type,
            expected,
            represented_as=media_type,
            guard=self._kit.guard(caller, access),
        )
        return await self._response(read, iri, media_type)

    async def transition(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Move the aggregate ``checked`` names to the body's state, if ``If-Match`` is current.

        The edge, its roles and its comment are ``Collaboration.transition``'s own (DEC-2); the route
        asks only ``read`` and answers the document as a read renders it, with its new ``ETag``.

        Raises:
            NotAcceptable: ``Accept`` is neither JSON nor JSON-LD.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        access, iri = checked.caller_access, checked.checked_target
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._version_of(caller, access, iri)
        )
        body = await read_model(request, TransitionRequest, self._kit.max_body_bytes)
        async with self._kit.collaboration(checked) as collaboration:
            await self._require_stored(collaboration.session, iri)
            await collaboration.transition(
                iri, body.target_state, if_version=expected, comment=body.comment
            )
        read = await _read(self._kit, self._cls, caller, access, iri)
        return await self._response(read, iri, media_type)

    async def remove(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Delete the aggregate ``checked`` names, if the ``If-Match`` version is current.

        Raises:
            InUse: (a ``Conflict``, answered 409 ``in-use``) The class refuses deletion while referred
                to and another aggregate refers to it; the referrers the caller may read are named.
            BadQuery: ``cascade`` is not ``members`` given once, the class is no collection, or a
                member is of a class the service writes (PD-7, DEC-13).
        """
        access, iri = checked.caller_access, checked.checked_target
        principal = Principal(id=caller.principal)

        cascade = cascade_of(request.query_params.multi_items())
        if cascade and not self._cascades:
            raise BadQuery("only a collection deletes its members")
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._version_of(caller, access, iri)
        )
        if cascade:
            await self._remove_with_members(checked, iri, expected)
            return Response(status_code=HTTPStatus.NO_CONTENT)
        async with self._kit.collaboration(checked) as collaboration:
            await self._kit.aggregates.remove(
                access.tenant,
                principal,
                iri,
                expected,
                self._cls,
                readable=collaboration.readable_referrers,
                guard=self._kit.guard(caller, access),
            )
        return Response(status_code=HTTPStatus.NO_CONTENT)

    async def _remove_with_members(self, checked: Authorised, iri: str, expected: str) -> None:
        """Delete the collection ``iri`` and its members, unless one is written by the service (DEC-13).

        Raises:
            NotFound: Nothing of the route's class is stored at ``iri`` (D-10).
            BadQuery: Raised by ``delete_cascade`` when a member is of a class the service writes;
                nothing is deleted.
        """
        async with self._kit.collaboration(checked) as collaboration:
            await self._require_stored(collaboration.session, iri)
            await collaboration.delete_cascade(iri, expected)


class TenantApi:
    """The tenant routes: create, list, the root object, delete, the grants and the label."""

    def __init__(self, kit: ServiceKit) -> None:
        self._kit = kit
        self._root = DocumentApi(kit, kit.documents.tenant_root)

    async def create(self, request: Request, caller: VerifiedCaller) -> Response:
        body = await read_model(request, TenantCreate, self._kit.max_body_bytes)
        if not isinstance(body.root, dict):
            raise InvalidBody("root must be an object holding the slots of the tenant's root")
        summary = await self._kit.tenancy.create(
            body.label, body.root, Principal(id=caller.principal)
        )
        location = f"{request.url.path.rstrip('/')}/{_last_segment(summary.id)}"
        return model_response(summary, status=HTTPStatus.CREATED, location=location)

    async def read_root(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """The tenant's root object, with the access record's version in ``Record-ETag`` (PD-6)."""
        response = await self._root.read(request, caller, access, access.tenant)
        _, version = await self._kit.tenancy.get(access.tenant)
        response.headers[RECORD_ETAG] = etag_of(version)
        return response

    async def replace_root(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        return await self._root.replace(request, caller, access, access.tenant)

    async def transactions(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """Write the operations of a batch in one transaction, all or none (PD-11).

        Every operation is checked as its own route checks it, in order, before anything is opened for
        writing: ``request.state.operation_index`` names the operation being checked, so a refusal
        carries its ``Operation-Index`` (PD-13).

        Raises:
            CommitTooLarge: The batch holds more operations than the mapper's ``max_roots``.
            InvalidBody: An operation is of a class not written through the generic routes, has the
                wrong shape for its method, or names an aggregate an earlier one named.
            NotFound: A replaced or deleted aggregate is not stored, is of another class, or has an
                id the IRI policy does not mint; or a permission is refused as not visible.
            PreconditionRequired: A replace or a delete has no usable ``if_match``.
            Conflict: A version is stale, or changed before the commit.
        """
        kit = self._kit
        batch = await read_model(request, WriteBatch, kit.max_body_bytes)
        limit = kit.mapper.max_roots
        if len(batch.operations) > limit:
            raise CommitTooLarge(f"a transaction holds at most {limit} operations")
        planned: list[PlannedWrite] = []
        mark = _operation_marker(request)
        for index, operation in enumerate(batch.operations):
            mark(index)
            planned.append(await self._plan(operation, caller, access, planned))
        mark(None)

        async with kit.collaboration(kit.gate.authorised(caller, access, access.tenant)) as c:
            done = await kit.aggregates.write_all(
                access.tenant,
                Principal(id=caller.principal),
                planned,
                at=mark,
                guard=kit.guard(caller, access),
                readable=c.readable_referrers,
            )
        return model_response(WriteBatchResult(results=[self._result(write) for write in done]))

    async def _plan(
        self,
        operation: WriteOperation,
        caller: VerifiedCaller,
        access: CallerAccess,
        planned: list[PlannedWrite],
    ) -> PlannedWrite:
        """The checked write one operation asks for: its class, shape, IRI, permission and version (PD-11 step 3)."""
        kit = self._kit
        rp_path, method, tenant = operation.rp_path, operation.method, access.tenant
        cls = self._written_class(operation)
        creating, deleting = method == WriteMethod.POST, method == WriteMethod.DELETE
        if creating:
            kit.policy.decide(caller, access, tenant, Action.MODIFY)
            return PlannedWrite(
                planned_method=method,
                planned_rp_path=rp_path,
                planned_media_type=_media_type_of(operation),
                planned_body=json.dumps(operation.body),
            )
        if operation.id is None:
            raise InvalidBody("a POST names no id, a PUT and a DELETE name one")
        iri = kit.aggregates.iri_of(tenant, rp_path, operation.id)
        if any(iri == write.planned_iri for write in planned):
            raise InvalidBody("an aggregate is written once per transaction")
        kit.policy.decide(caller, access, iri, Action.DELETE if deleting else Action.MODIFY)
        current = _version_reader(kit, cls, caller, access, iri)
        expected = await matched_version(operation.if_match, current)
        return PlannedWrite(
            planned_method=method,
            planned_rp_path=rp_path,
            planned_iri=iri,
            planned_version=expected,
            planned_media_type=None if deleting else _media_type_of(operation),
            planned_body=None if deleting else json.dumps(operation.body),
        )

    def _written_class(self, operation: WriteOperation) -> ClassDefinition:
        """The class an operation writes, if clients write it and the operation has the shape of its method.

        Raises:
            InvalidBody: The path is not served or is written by the service, a POST names an id, a PUT
                or a DELETE names none, a POST or a PUT has no body, or a DELETE has one.
        """
        kit = self._kit
        cls = kit.documents.aggregates.get(operation.rp_path)
        if cls is None or is_service_written(
            kit.view, cls, stored_file=stored_file_class(kit.view)
        ):
            raise InvalidBody(f"{operation.rp_path} is not written through the generic routes")
        creating, deleting = (
            operation.method == WriteMethod.POST,
            operation.method == WriteMethod.DELETE,
        )
        if creating == (operation.id is not None):
            raise InvalidBody("a POST names no id, a PUT and a DELETE name one")
        if deleting == (operation.body is not None):
            raise InvalidBody("a POST and a PUT carry a body, a DELETE none")
        if deleting and operation.content_type is not None:
            raise InvalidBody("a DELETE carries no body")
        return cls

    @staticmethod
    def _result(write: PlannedWrite) -> WriteResult:
        """What a written operation answers: its route's success status, its IRI and its new version."""
        status = {
            WriteMethod.POST: HTTPStatus.CREATED,
            WriteMethod.PUT: HTTPStatus.OK,
            WriteMethod.DELETE: HTTPStatus.NO_CONTENT,
        }[write.planned_method]
        iri = write.planned_iri or ""
        return WriteResult(
            status=status,
            iri=iri,
            rp_path=write.planned_rp_path,
            id=_last_segment(iri),
            version=write.planned_version,
        )

    async def listing(self, request: Request, caller: VerifiedCaller) -> Response:
        """One page of the tenants the caller may read, ordered by IRI.

        Raises:
            NotAcceptable: ``Accept`` is neither JSON nor JSON-LD (NDJSON is an aggregate listing's, D-13).
            BadQuery: The query has a filter or a sort key (tenants are paged only), or a bad
                ``limit`` or ``offset``.
        """
        accepted_listing_type(request.headers.get(ACCEPT))
        paging = page_request(
            request.query_params.multi_items(),
            "tenants are listed by IRI; only limit and offset are taken",
        )
        page = await self._kit.tenancy.visible_tenants(
            caller, self._kit.policy, limit=paging.limit, offset=paging.offset
        )
        return model_response(page)

    def _access_version(self, access: CallerAccess) -> Callable[[], Awaitable[str]]:
        """A read of the access record's version, which the tenant routes compare."""

        async def current() -> str:
            return (await self._kit.tenancy.get(access.tenant))[1]

        return current

    async def delete(self, request: Request, access: CallerAccess) -> Response:
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._access_version(access)
        )
        await self._kit.tenancy.delete(access.tenant, expected)
        return Response(status_code=HTTPStatus.NO_CONTENT)

    async def grants(self, access: CallerAccess) -> Response:
        record, version = await self._kit.tenancy.get(access.tenant)
        grants = GrantSet(grants=record.grants, prohibitions=record.prohibitions)
        return model_response(grants, version=version)

    async def set_grants(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._access_version(access)
        )
        grants = await read_model(request, GrantSet, self._kit.max_body_bytes)
        version = await self._kit.set_grants(
            access.tenant, grants, expected, Principal(id=caller.principal)
        )
        return model_response(grants, version=version)

    async def set_label(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._access_version(access)
        )
        update = await read_model(request, LabelUpdate, self._kit.max_body_bytes)
        version = await self._kit.tenancy.rename(
            access.tenant,
            update.label,
            expected,
            Principal(id=caller.principal),
            guard=self._kit.guard(caller, access),
        )
        summary = TenantSummary(id=access.tenant, label=update.label, state=TenantState.ACTIVE)
        return model_response(summary, version=version)


def add_tenant_routes(router: APIRouter, kit: ServiceKit, gate: Gate) -> None:
    """``/{tenant_segment}`` and below: the tenants, their root object, grants and label (PD-13)."""
    api = TenantApi(kit)
    segment = kit.settings.tenant_segment
    collection, member = f"/{segment}", f"/{segment}/{{t}}"
    as_caller = Depends(gate.caller)
    may_create = Depends(gate.tenant_creation())
    may_read = Depends(gate.tenant(Action.READ))
    may_modify = Depends(gate.tenant(Action.MODIFY))
    may_administer = Depends(gate.tenant(Action.ADMINISTER))

    async def create(request: Request, caller: VerifiedCaller = may_create) -> Response:
        return await api.create(request, caller)

    async def listing(request: Request, caller: VerifiedCaller = as_caller) -> Response:
        return await api.listing(request, caller)

    async def read_root(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_read
    ) -> Response:
        return await api.read_root(request, caller, access)

    async def replace_root(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_modify
    ) -> Response:
        return await api.replace_root(request, caller, access)

    async def delete(request: Request, access: CallerAccess = may_administer) -> Response:
        return await api.delete(request, access)

    async def grants(access: CallerAccess = may_administer) -> Response:
        return await api.grants(access)

    async def set_grants(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_administer
    ) -> Response:
        return await api.set_grants(request, caller, access)

    async def set_label(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_modify
    ) -> Response:
        return await api.set_label(request, caller, access)

    docs = TenantOpenApi(kit.documents.tenant_root, kit.view)
    routes = (
        (collection, HTTPMethod.GET, listing, docs.listing()),
        (collection, HTTPMethod.POST, create, docs.create()),
        (member, HTTPMethod.GET, read_root, docs.read_root()),
        (member, HTTPMethod.PUT, replace_root, docs.replace_root()),
        (member, HTTPMethod.DELETE, delete, docs.delete()),
        (f"{member}/grants", HTTPMethod.GET, grants, docs.grants()),
        (f"{member}/grants", HTTPMethod.PUT, set_grants, docs.set_grants()),
        (f"{member}/label", HTTPMethod.PUT, set_label, docs.set_label()),
    )
    for path, method, endpoint, doc in routes:
        doc.add_to(router, path, method, endpoint)
    add_transactions_route(router, kit, gate, api, docs)


def add_transactions_route(
    router: APIRouter, kit: ServiceKit, gate: Gate, api: TenantApi, docs: TenantOpenApi
) -> None:
    """``POST /{tenant_segment}/{t}/rp-transactions``, under the toolkit's reserved prefix so no aggregate shadows it (D-15)."""
    as_caller = Depends(gate.caller)
    may_read = Depends(gate.tenant(Action.READ))

    async def transactions(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_read
    ) -> Response:
        return await api.transactions(request, caller, access)

    path = f"/{kit.settings.tenant_segment}/{{t}}/{TRANSACTIONS_ROUTE}"
    docs.transactions().add_to(router, path, HTTPMethod.POST, transactions)


def add_workflow_routes(  # noqa: PLR0913 - the router, the kit, the gate, the class's api and documents, its member path and rp_path
    router: APIRouter,
    kit: ServiceKit,
    gate: Gate,
    cls: ClassDefinition,
    api: DocumentApi,
    docs: AggregateOpenApi,
    member: str,
    rp_path: str,
    *,
    declined: bool = False,
) -> None:
    """``POST`` and ``GET …/{aggregate_id}/transitions`` for a class that follows a workflow, its own or inherited (DEC-5).

    The gate is ``read``: the edge's roles decide inside ``Collaboration.transition`` (DEC-2).
    ``declined`` leaves the ``POST`` to the consumer's own route; the ``GET`` history stays.
    """
    if kit.workflows.for_class(cls.name) is None:
        return
    as_caller = Depends(gate.caller)
    may_read = Depends(gate.aggregate(rp_path, Action.READ))

    async def transition(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_read,
    ) -> Response:
        return await api.transition(request, caller, checked)

    async def transitions(request: Request, checked: Authorised = may_read) -> Response:
        return await api.transitions(request, checked)

    if not declined:
        docs.transition().add_to(router, f"{member}/transitions", HTTPMethod.POST, transition)
    docs.transitions().add_to(router, f"{member}/transitions", HTTPMethod.GET, transitions)


def add_collections_route(  # noqa: PLR0913 - the router, the gate, the class's api and documents, its member path and rp_path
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
    may_read = Depends(gate.aggregate(rp_path, Action.READ))

    async def collections(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_read,
    ) -> Response:
        return await api.collections(request, caller, checked)

    docs.collections().add_to(router, f"{member}/collections", HTTPMethod.GET, collections)


def add_aggregate_routes(  # noqa: PLR0913 - the router, the kit, the gate, the aggregate's path and class, and its stored-file class
    router: APIRouter,
    kit: ServiceKit,
    gate: Gate,
    rp_path: str,
    cls: ClassDefinition,
    *,
    stored_file: str | None,
    has_collections: bool,
    declined_moves: frozenset[str] = frozenset(),
) -> None:
    """``/{tenant_segment}/{t}/{rp_path}`` and ``…/{aggregate_id}`` for one aggregate type (PD-13).

    ``stored_file`` is the schema's stored-file class, found once for all the aggregates (PD-6).
    ``declined_moves`` names the classes whose move ``POST`` is left to the consumer.
    ``has_collections`` is true when some served class is a collection, found once too: every
    aggregate type then has ``…/{aggregate_id}/collections``.
    """
    is_collection = cls.name in collection_classes(kit.view).values()
    api = DocumentApi(kit, cls, cascades=is_collection)
    collection = f"/{kit.settings.tenant_segment}/{{t}}/{rp_path}"
    member = f"{collection}/{{aggregate_id}}"
    as_caller = Depends(gate.caller)
    may_create = Depends(gate.tenant(Action.MODIFY))
    may_list = Depends(gate.tenant(Action.READ))
    may_read = Depends(gate.aggregate(rp_path, Action.READ))
    may_modify = Depends(gate.aggregate(rp_path, Action.MODIFY))
    may_delete = Depends(gate.aggregate(rp_path, Action.DELETE))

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
        checked: Authorised = may_read,
    ) -> Response:
        return await api.members(request, caller, checked)

    async def referrers(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_read,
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
        cascades=is_collection,
        wholes=kit.wholes,
        write_set=kit.write_set,
    )
    docs.listing().add_to(router, collection, HTTPMethod.GET, listing)
    docs.read().add_to(router, member, HTTPMethod.GET, read)
    # a collection class lists its members, also one the consumer writes (PD-2, DEC-4)
    if is_collection:
        docs.members().add_to(router, f"{member}/members", HTTPMethod.GET, members)
    docs.referrers().add_to(router, f"{member}/referrers", HTTPMethod.GET, referrers)
    # what holds the aggregate, by name or by rule, when some served class is a collection (DEC-1)
    add_collections_route(router, gate, api, docs, member, rp_path, has_collections=has_collections)
    # a move is by the edge's roles, so a service-written root under a workflow has it too (DEC-5)
    add_workflow_routes(
        router, kit, gate, cls, api, docs, member, rp_path, declined=cls.name in declined_moves
    )
    # the consumer writes it through a session (PD-3)
    if is_service_written(kit.view, cls, stored_file=stored_file):
        return
    docs.create().add_to(router, collection, HTTPMethod.POST, create)
    docs.replace().add_to(router, member, HTTPMethod.PUT, replace)
    docs.remove().add_to(router, member, HTTPMethod.DELETE, remove)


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
    add_tenant_routes(router, kit, gate)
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
