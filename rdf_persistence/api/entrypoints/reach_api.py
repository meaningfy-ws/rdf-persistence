"""``ReachApi``: the routes that reach from an aggregate to the ones related to it (split-the-api-kit D-3).

``members`` of a collection, the ``referrers`` of an aggregate and the ``collections`` that hold it. The
queries are in ``reach_queries``. A ``ReachApi`` serves the ``DocumentApi`` it is given, and reaches its
kit, its class and its ``_require_stored`` through it; this module names ``document_api`` for that type
only, under ``TYPE_CHECKING`` (D-4's ignored edge).
"""

import json
from typing import TYPE_CHECKING

from fastapi import Request, Response
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    MemberPage,
)
from rdf_persistence.api.entrypoints.negotiation import accepted_listing_type
from rdf_persistence.api.entrypoints.reach_queries import member_query
from rdf_persistence.api.entrypoints.responses import model_response, page_response
from rdf_persistence.api.entrypoints.surface_around import collections_of, referrers_of
from rdf_persistence.core.domain.media import ACCEPT
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.catalogue import members_plan

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi


class ReachApi:
    """The members, referrers and collections routes of one class of the schema (PD-3, PD-6)."""

    def __init__(self, documents: "DocumentApi") -> None:
        self._documents = documents
        self._kit = documents._kit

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
            await self._documents._require_stored(session, iri)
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

        The page is ``referrers_of``'s. The answer is JSON.

        Raises:
            BadQuery: The query string is not ``with=label``, ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        page = await referrers_of(
            self._kit,
            caller,
            checked.caller_access.tenant,
            checked.checked_target,
            request.query_params.multi_items(),
            access=checked.caller_access,
            cls=self._documents._cls,
        )
        return model_response(page)

    async def collections(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """One page of the collections that hold the aggregate ``checked`` names, by name or by rule.

        The page is ``collections_of``'s. The answer is JSON.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
            StoredDataInvalid: A stored collection holds a rule the schema no longer accepts.
        """
        page = await collections_of(
            self._kit,
            caller,
            checked.caller_access.tenant,
            checked.checked_target,
            request.query_params.multi_items(),
            access=checked.caller_access,
            cls=self._documents._cls,
        )
        return model_response(page)
