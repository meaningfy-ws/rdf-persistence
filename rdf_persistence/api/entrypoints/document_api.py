"""``DocumentApi``: reads, creates, replaces and removes the documents of one class of the schema (PD-14).

The reach routes (``members``, ``referrers``, ``collections``) and the workflow routes
(``transitions``, ``transition``) are served by ``ReachApi`` and ``WorkflowApi``, which take the
``DocumentApi`` they serve; it keeps one-line delegates so a caller has one object per class
(split-the-api-kit D-3). The parts name this module for a type only, under ``TYPE_CHECKING``, so
they form no cycle at import time (D-4).
"""

import json
from collections.abc import Awaitable, Callable
from http import HTTPStatus

from fastapi import Request, Response
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.catalogue_routes import (
    accepted_aggregate_listing_type,
    stream_listing,
    summary_listing,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.listing_membership import held_plan
from rdf_persistence.api.entrypoints.negotiation import (
    ALLOWED_ACTIONS,
    HELD_ROLES,
    IF_MATCH,
    accepted_media_type,
    allowed_actions_value,
    held_roles_value,
    matched_version,
    request_media_type,
)
from rdf_persistence.api.entrypoints.reach_api import ReachApi
from rdf_persistence.api.entrypoints.reach_queries import cascade_of
from rdf_persistence.api.entrypoints.responses import document_response, page_response
from rdf_persistence.api.entrypoints.router import (
    _last_segment,
    _read,
    _version_reader,
    limited_body,
)
from rdf_persistence.api.entrypoints.workflow_routes import WorkflowApi
from rdf_persistence.core.domain.exceptions import BadQuery, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import ACCEPT, CONTENT_TYPE, JSON, JSON_LD, NDJSON
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.cursor import cursor_page
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
    Page,
)
from rdf_persistence.persistence.services.list_parameters import FIELDS, http_list_request
from rdf_persistence.persistence.services.session import Session


class DocumentApi:
    """Reads, creates, replaces and removes the documents of one class of the schema (PD-14)."""

    def __init__(self, kit: ServiceKit, cls: ClassDefinition, *, cascades: bool = False) -> None:
        self._kit = kit
        self._cls = cls
        self._cascades = cascades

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
        """One page of the documents of the class, filtered and sorted as the query string says.

        A page that is not the last carries ``next_cursor``; given ``cursor``, the page starts after
        its position (typed-ts-client DD-11), as ``summary_listing``'s.

        Raises:
            BadQuery: The query string is not one the listing takes, or the cursor is not one this
                listing gave.
        """
        media_type = accepted_aggregate_listing_type(
            request.headers.get(ACCEPT), summary=FIELDS in request.query_params
        )
        hidden = self._kit.policy.visible_graphs(caller, access).hidden or []
        expand = self._kit.documents.expand_iri
        most = self._kit.toolkit.limits.max_contains
        asked = http_list_request(request.query_params.multi_items(), expand, most)
        plan = self._kit.listings.plan(self._cls, asked, hidden, expand_iri=expand)
        plan = await held_plan(self._kit, caller, access, plan)
        if media_type == NDJSON:
            return await stream_listing(request, self._kit, self._cls, caller, access, asked, plan)
        if asked.fields is not None:
            return await summary_listing(self._kit, self._cls, caller, access, asked, plan)

        page = await self.json_page(caller, access, plan, asked.cursor, media_type)
        return page_response(self._kit.context_url, page, media_type)

    async def json_page(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        plan: ListPlan,
        cursor: str | None,
        media_type: str,
    ) -> Page:
        """One page of ``plan`` after ``cursor``, read as ``caller``, its documents rendered as ``media_type`` and parsed.

        Raises:
            BadQuery: ``cursor`` is not one a listing gave.
        """

        async def read(body: ListPlan) -> CataloguePage:
            async with self._kit.checked_session(caller, access) as session:
                return await session.catalogue.page(body)

        async def items(answer: CataloguePage) -> list[object]:
            return [await self._item(*item, media_type) for item in answer.items]

        body = plan.replaced(projection=ListProjection.BODY)
        return await cursor_page(body, cursor, read, items)

    async def members(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """One page of the members of the collection ``checked`` names, as documents (PD-3); ``ReachApi.members``'s."""
        return await ReachApi(self).members(request, caller, checked)

    async def referrers(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """One page of the aggregates that refer to the one ``checked`` names (PD-6); ``ReachApi.referrers``'s."""
        return await ReachApi(self).referrers(request, caller, checked)

    async def collections(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """One page of the collections that hold the aggregate ``checked`` names; ``ReachApi.collections``'s."""
        return await ReachApi(self).collections(request, caller, checked)

    async def transitions(self, request: Request, checked: Authorised) -> Response:
        """One page of the recorded moves of the aggregate ``checked`` names; ``WorkflowApi.transitions``'s."""
        return await WorkflowApi(self).transitions(request, checked)

    async def transition(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Move the aggregate ``checked`` names to the body's state; ``WorkflowApi.transition``'s."""
        return await WorkflowApi(self).transition(request, caller, checked)

    async def _require_stored(self, session: Session, iri: str) -> None:
        """The aggregate ``iri`` is stored and of the route's class or one derived from it (PD-4).

        Raises:
            NotFound: Nothing is stored at the IRI, or it is of another class.
        """
        heads = await session.heads([iri])
        if not heads or not self._kit.documents.serves(self._cls, heads[0].head_types):
            raise NotFound(f"no {self._cls.name} {iri}")

    async def _item(self, root: URIRef, graph: Graph, media_type: str) -> object:
        docs = self._kit.documents
        served = docs.rendered_class(map(str, graph.objects(root, RDF.type)), self._cls)
        return json.loads(await docs.render(graph, graph_iri(root), served, media_type))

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
