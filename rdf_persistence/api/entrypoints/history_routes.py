"""The history route of an aggregate: the PROV-O activities that changed it, oldest first (model-extension D-6).

``GET …/{aggregate_id}/history`` lists what ``Collaboration.history`` returns for the caller, paged.
The gate is ``read``; the library decides the rest. The class is checked first, through the
``DocumentApi`` the module is given, which it names for that type only, under ``TYPE_CHECKING``
(D-4's ignored edge). Each item is dumped by its own class, so a slot a consumer's activity adds
survives. The route is not a family ``declined_routes`` can name.
"""

from http import HTTPMethod, HTTPStatus
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised, HistoryPage
from rdf_persistence.api.entrypoints.need import READ_IT
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_doc_constants import (
    AUTHENTICATED,
    HISTORY_DESCRIPTION,
    IN_A_TENANT,
)
from rdf_persistence.api.entrypoints.route_docs import (
    PAGING,
    RouteDocs,
    media,
    ref,
    route_options,
    success,
)
from rdf_persistence.api.services.paging import page_request
from rdf_persistence.core.domain.media import JSON

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi

HISTORY_REFUSAL = (
    "the history of an aggregate is listed oldest first; only limit and offset are taken"
)


def history_docs(tag: str) -> RouteDocs:
    """``GET …/{aggregate_id}/history``: a page of the activities that changed the aggregate."""
    page = success(media(ref(HistoryPage.__name__), JSON))
    return route_options(
        "The history of an aggregate",
        tag,
        (HTTPStatus.OK, page),
        (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY),
        need=READ_IT,
        parameters=PAGING,
        description=HISTORY_DESCRIPTION,
    )


def add_history_routes(
    router: APIRouter, gate: Gate, api: "DocumentApi", member: str, rp_path: str
) -> None:
    """``GET {member}/history`` of the class ``api`` serves at ``rp_path``."""
    kit = api._kit
    may_read = Depends(gate.need(READ_IT, rp_path))

    async def history(request: Request, checked: Authorised = may_read) -> Response:
        paging = page_request(request.query_params.multi_items(), HISTORY_REFUSAL)
        async with kit.collaboration(checked) as collaboration:
            await api._require_stored(collaboration.session, checked.checked_target)
            found = await collaboration.history(
                checked.checked_target, limit=paging.limit, offset=paging.offset
            )
        page = HistoryPage(
            items=[a.model_dump(mode="json", exclude_none=True) for a in found.history_activities],
            limit=paging.limit,
            offset=paging.offset,
            next_offset=found.history_next_offset,
        )
        return model_response(page)

    history_docs(rp_path).add_to(router, f"{member}/history", HTTPMethod.GET, history)
