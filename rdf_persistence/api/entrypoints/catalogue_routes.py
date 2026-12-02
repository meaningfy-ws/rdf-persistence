"""The summary branch and the stream of an aggregate listing (catalogue-port D-8, D-13, D-16).

``DocumentApi.listing`` calls these when the query string holds ``fields`` (the listing is then read
through the Catalogue in ``summary`` projection and answered as plain JSON) or when ``Accept`` asks
for ``application/x-ndjson`` (every match, one summary per line).
"""

import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from fastapi import Request, Response
from fastapi.responses import StreamingResponse
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.services.generated.rp_access_services import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import VARY, accepted_among
from rdf_persistence.api.entrypoints.responses import page_response
from rdf_persistence.api.services.summaries import checked_fields, checked_sort
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.media import ACCEPT, JSON, JSON_LD, NDJSON
from rdf_persistence.core.services.generated.rp_core_services import LogContext
from rdf_persistence.core.services.telemetry import error_type, log_extra
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.cursor import next_cursor, position_after
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
    ListRequest,
    Page,
)
from rdf_persistence.persistence.services.list_parameters import CURSOR
from rdf_persistence.persistence.services.listing import LIMIT, OFFSET, PAGE

log = logging.getLogger(__name__)

# A page of a stream: its summaries and the position the next page starts after, ``None`` on the last.
Batch = tuple[list[dict[str, Any]], KeysetPosition | None]
_STREAM_REFUSES = (LIMIT, OFFSET, CURSOR)


def accepted_aggregate_listing_type(accept: str | None, *, summary: bool) -> str:
    """The representation of an aggregate listing: JSON, JSON-LD or NDJSON, JSON first on a tie (D-13).

    A summary listing (``fields``) is never JSON-LD.

    Raises:
        NotAcceptable: None of them is acceptable; or a summary listing is asked as JSON-LD only.
    """
    offered = (JSON, NDJSON) if summary else (JSON, JSON_LD, NDJSON)
    return accepted_among(accept, offered, f"a listing is served as {', '.join(offered)}")


class _SummaryRead:
    """What a summary read of a listing needs, checked once for the request (D-18, RISK-9)."""

    def __init__(  # noqa: PLR0913 - the kit, the class, the caller and its access, what was asked, the plan
        self,
        kit: ServiceKit,
        cls: ClassDefinition,
        caller: VerifiedCaller,
        access: CallerAccess,
        asked: ListRequest,
        plan: ListPlan,
    ) -> None:
        """
        Raises:
            BadQuery: A name of ``fields`` is not a slot the listing takes and the caller may read; or
                the sort is a slot the caller may not read.
        """
        self.kit, self.cls, self.caller, self.access = kit, cls, caller, access
        self.readable = kit.rules.readable_slots(caller, access, cls)
        checked_sort(kit.view, cls, asked.sort, self.readable)
        self.shown = checked_fields(kit.view, cls, asked.fields or [], self.readable) or None
        self.plan = plan.replaced(
            projection=ListProjection.SUMMARY,
            summary_predicates=kit.documents.summary_predicates(cls, self.shown, self.readable),
        )

    async def page(self, plan: ListPlan) -> tuple[CataloguePage, list[dict[str, Any]]]:
        """The page ``plan`` asks for, read in a session of its own, and its items as summaries."""
        async with self.kit.session(self.access.tenant, self.caller.principal) as session:
            answer = await session.catalogue.page(plan)
        items = await self.kit.documents.summaries(
            answer.items, self.cls, fields=self.shown, readable=self.readable
        )
        return answer, items


async def summary_listing(  # noqa: PLR0913 - the kit, the class, the caller and its access, what was asked, the plan
    kit: ServiceKit,
    cls: ClassDefinition,
    caller: VerifiedCaller,
    access: CallerAccess,
    asked: ListRequest,
    plan: ListPlan,
) -> Response:
    """The page ``plan`` asks for, each item as a summary: the slots named by ``asked.fields``, or the class's default when none is.

    A page that is not the last carries ``next_cursor``; given ``asked.cursor``, the page starts after
    its position (D-11).

    Raises:
        BadQuery: A name of ``fields`` is not a slot the listing takes and the caller may read; the
            sort is a slot the caller may not read; or the cursor is not one this listing gave.
    """
    read = _SummaryRead(kit, cls, caller, access, asked, plan)
    summary = read.plan
    after = None if asked.cursor is None else position_after(asked.cursor, summary)
    answer, items = await read.page(summary.replaced(after=after))
    assert answer.total is not None, "a summary page counts the whole listing"
    page = Page(
        items=items,
        total=answer.total,
        limit=plan.limit,
        offset=answer.offset,
        next_cursor=None if answer.next_after is None else next_cursor(summary, answer.next_after),
    )
    return page_response(kit.context_url, page, JSON)


async def ndjson_lines(
    first: Batch,
    more: Callable[[KeysetPosition], Awaitable[Batch]],
    disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[bytes]:
    """The lines of a stream: each summary of ``first``, then of each page ``more`` reads after the one before (D-13).

    Before each further page it asks ``disconnected`` and stops if the client has gone. A failure
    of ``more`` ends the stream with that error, after the lines already given and with no line
    that reports it, so that the connection is aborted and no client takes a cut stream for a whole
    one; it is logged first.
    """
    items, after = first
    try:
        while True:
            for item in items:
                yield (json.dumps(item, ensure_ascii=False) + "\n").encode()
            if after is None:
                return
            if await disconnected():
                log.debug(
                    "stream stopped: the client went away",
                    extra=log_extra(LogContext(step="stream-listing")),
                )
                return
            items, after = await more(after)
    except Exception as error:
        log.error(
            "stream aborted: the store failed after the first page",
            exc_info=True,
            extra=log_extra(LogContext(step="stream-listing", error_type=error_type(error))),
        )
        raise


async def stream_listing(  # noqa: PLR0913 - the request, the kit, the class, the caller and its access, what was asked, the plan
    request: Request,
    kit: ServiceKit,
    cls: ClassDefinition,
    caller: VerifiedCaller,
    access: CallerAccess,
    asked: ListRequest,
    plan: ListPlan,
) -> Response:
    """Every match of the listing, as summaries one to a line, by keyset pages of ``PAGE`` (D-13).

    The first page is read here, before the answer is built, so a refusal or a store failure there
    is the problem response of any listing; the rest is read as the lines are written, each page in
    a session of its own. The hidden graphs are those of ``plan``, taken once at the start (RISK-9).

    Raises:
        BadQuery: ``limit``, ``offset`` or ``cursor`` was sent; or as ``summary_listing``.
    """
    sent = [name for name in _STREAM_REFUSES if name in request.query_params]
    if sent:
        raise BadQuery(f"a stream gives every match: {', '.join(sent)} cannot go with it")
    read = _SummaryRead(kit, cls, caller, access, asked, plan)
    stream = read.plan.replaced(limit=PAGE, offset=0)

    async def batch(after: KeysetPosition | None) -> Batch:
        answer, items = await read.page(stream.replaced(after=after))
        return items, answer.next_after

    return StreamingResponse(
        ndjson_lines(await batch(None), batch, request.is_disconnected),
        media_type=NDJSON,
        headers={VARY: ACCEPT},
    )
