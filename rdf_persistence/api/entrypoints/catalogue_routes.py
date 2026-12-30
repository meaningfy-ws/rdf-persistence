"""The summary branch and the stream of an aggregate listing (catalogue-port D-8, D-13, D-16).

``DocumentApi.listing`` calls these when the query string holds ``fields`` (the listing is then read
through the Catalogue in ``summary`` projection and answered as plain JSON) or when ``Accept`` asks
for ``application/x-ndjson`` (every match, one summary per line).
"""

import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from http import HTTPMethod
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import Need, Scope
from rdf_persistence.api.entrypoints.negotiation import VARY, accepted_among
from rdf_persistence.api.entrypoints.responses import page_response
from rdf_persistence.api.entrypoints.route_docs import RouteDocs
from rdf_persistence.api.services.lookup import DEFAULT_LIMIT
from rdf_persistence.api.services.summaries import (
    checked_fields,
    checked_sort,
    stamps_asked,
)
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import BadQuery, StoredDataInvalid
from rdf_persistence.core.domain.media import ACCEPT, JSON, JSON_LD, NDJSON
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.cursor import cursor_page
from rdf_persistence.persistence.services.decoding import quotes_a_value, traceable
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
    ListRequest,
)
from rdf_persistence.persistence.services.list_parameters import CURSOR
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.schema.services.schema_families import LIMIT, OFFSET

log = logging.getLogger(__name__)

# the gate is the token alone: ``ServiceKit.lookup`` checks read on the tenant, as a listing does
LOOKUP = Need(Scope.TOKEN, extra=", and read on the tenant, which the lookup checks")

# The lookup route under a tenant, beside the other ``rp-`` routes, and its query parameters (D-14, D-15).
LOOKUP_ROUTE = "rp-lookup"
LOOKUP_TEXT, LOOKUP_TYPE, LOOKUP_LIMIT = "text", "type", "limit"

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

    def __init__(  # noqa: PLR0913 -- the kit, the class, the caller and its access, what was asked, the plan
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
        self.readable = kit.policy.readable_slots(caller, access, cls)
        checked_sort(kit.view, cls, asked.sort, self.readable)
        self.shown = checked_fields(kit.view, cls, asked.fields or [], self.readable) or None
        stamps = stamps_asked(kit.view, cls, self.shown)
        self.plan = plan.replaced(
            projection=ListProjection.SUMMARY,
            summary_predicates=kit.documents.summary_predicates(cls, self.shown, self.readable),
            summary_stamps=sorted(str(p) for p in stamps.values()) or None,
        )

    async def page(self, plan: ListPlan) -> CataloguePage:
        """The page ``plan`` asks for, read in a session of its own."""
        async with self.kit.checked_session(self.caller, self.access) as session:
            return await session.catalogue.page(plan)

    async def items(self, answer: CataloguePage) -> list[dict[str, Any]]:
        """The items of ``answer`` as summaries."""
        return await self.kit.documents.summaries(
            answer.items, self.cls, fields=self.shown, readable=self.readable
        )


async def summary_listing(  # noqa: PLR0913 -- the kit, the class, the caller and its access, what was asked, the plan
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
    page = await cursor_page(read.plan, asked.cursor, read.page, read.items)
    return page_response(kit.context_url, page, JSON)


def _ndjson_line(item: Any) -> bytes:
    """One line of the stream: ``item`` as JSON, UTF-8, with U+0085, U+2028 and U+2029 escaped (D-2).

    Some readers split a text on those characters as on a newline (Python's ``str.splitlines`` does).
    They can occur only inside a JSON string, where the escape means the same character to any JSON parser.
    """
    text = json.dumps(item, ensure_ascii=False)
    for separator in ("\u0085", " ", " "):
        text = text.replace(separator, f"\\u{ord(separator):04x}")
    return (text + "\n").encode()


async def ndjson_lines(
    first: Batch,
    more: Callable[[KeysetPosition], Awaitable[Batch]],
    disconnected: Callable[[], Awaitable[bool]],
) -> AsyncIterator[bytes]:
    """The lines of a stream: each summary of ``first``, then of each page ``more`` reads after the one before (D-13).

    Before each further page it asks ``disconnected`` and stops if the client has gone. A failure
    of ``more`` ends the stream with that error, after the lines already given and with no line
    that reports it, so that the connection is aborted and no client takes a cut stream for a whole
    one; it is logged first. The web server prints what is raised here, so an error that quotes a
    value is replaced by a ``StoredDataInvalid`` that names none.
    """
    items, after = first
    try:
        while True:
            for item in items:
                yield _ndjson_line(item)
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
            exc_info=traceable(error),
            extra=log_extra(LogContext(step="stream-listing", error_type=error_type(error))),
        )
        if not quotes_a_value(error):
            raise
    # Outside the ``except``: raised in it, the error would keep the one it replaces as its context.
    raise StoredDataInvalid("the stream was aborted: a page of the listing could not be read")


async def stream_listing(  # noqa: PLR0913 -- the request, the kit, the class, the caller and its access, what was asked, the plan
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
        answer = await read.page(stream.replaced(after=after))
        return await read.items(answer), answer.next_after

    return StreamingResponse(
        ndjson_lines(await batch(None), batch, request.is_disconnected),
        media_type=NDJSON,
        headers={VARY: ACCEPT},
    )


def _lookup_asked(request: Request) -> tuple[str, list[str] | None, int]:
    """The ``text``, the ``type`` values (``None`` when none) and the ``limit`` of a lookup request.

    Raises:
        BadQuery: ``text`` is missing or given more than once, or ``limit`` is not a whole number or
            is given more than once. The ranges of ``text`` and ``limit`` are the kit's to check.
    """
    query = request.query_params
    texts, limits = query.getlist(LOOKUP_TEXT), query.getlist(LOOKUP_LIMIT)
    if len(texts) != 1:
        raise BadQuery(f"{LOOKUP_TEXT} is required, once")
    if len(limits) > 1:
        raise BadQuery(f"{LOOKUP_LIMIT} is given once")
    try:
        limit = int(limits[0]) if limits else DEFAULT_LIMIT
    except ValueError:
        raise BadQuery(f"{LOOKUP_LIMIT} is a whole number, not {limits[0]!r}") from None
    return texts[0], query.getlist(LOOKUP_TYPE) or None, limit


def add_lookup_route(router: APIRouter, kit: ServiceKit, docs: Callable[[Need], RouteDocs]) -> None:
    """``GET /{tenant_segment}/{t}/rp-lookup``: gated by ``LOOKUP`` and documented by ``docs(LOOKUP)`` (D-14, D-15)."""
    as_caller = Depends(kit.gate.need(LOOKUP))

    async def lookup(t: str, request: Request, caller: VerifiedCaller = as_caller) -> Response:
        return await lookup_page(request, kit, caller, t)

    docs(LOOKUP).add_to(
        router,
        f"/{kit.settings.tenant_segment}/{{t}}/{LOOKUP_ROUTE}",
        HTTPMethod.GET,
        lookup,
        name=LOOKUP_ROUTE,
    )


async def lookup_page(
    request: Request, kit: ServiceKit, caller: VerifiedCaller, tenant: str
) -> Response:
    """The lookup of ``tenant`` (its id in the path) across types, as JSON only (D-14, D-8).

    Access is the kit's: ``ServiceKit.lookup`` checks ``read`` on the tenant as a listing's gate
    does, so the refusals are those of a listing and nothing is checked twice.

    Raises:
        NotAcceptable: ``Accept`` does not allow JSON.
        BadQuery: As ``_lookup_asked`` and ``ServiceKit.lookup`` say.
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller may see the tenant but not read it.
    """
    accepted_among(request.headers.get(ACCEPT), (JSON,), f"a lookup is served as {JSON}")
    text, types, limit = _lookup_asked(request)
    page = await kit.lookup(tenant, caller, text, types, limit)
    return Response(
        page.model_dump_json(exclude_none=True), media_type=JSON, headers={VARY: ACCEPT}
    )
