"""The search route under a tenant: the aggregates holding every word of a text, as JSON only (search D-6, DD-8).

It sits beside ``catalogue_routes``' lookup, which would pass the module-size limit with it.
"""

import re
from collections.abc import Callable
from http import HTTPMethod
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import Need, Scope
from rdf_persistence.api.entrypoints.negotiation import VARY, accepted_among
from rdf_persistence.api.services.lookup import DEFAULT_LIMIT
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.media import ACCEPT, JSON

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.route_docs import RouteDocs

# the gate is the token alone: ``ServiceKit.search`` checks read on the tenant, as a listing does
SEARCH = Need(Scope.TOKEN, extra=", and read on the tenant, which the search checks")

# The search route under a tenant, beside the other ``rp-`` routes, and its query parameters (D-6).
SEARCH_ROUTE = "rp-search"
SEARCH_TEXT, SEARCH_TYPE, SEARCH_LANG = "text", "type", "lang"
SEARCH_LIMIT, SEARCH_OFFSET = "limit", "offset"
# A whole number as the spec means it: ASCII digits, a minus kept so the service's range check answers.
_DIGITS = re.compile(r"-?[0-9]+", re.ASCII)


class _Asked:
    """The query string of a search request: each name at most once (``text`` exactly once), ``type`` as many times as given."""

    def __init__(self, request: Request) -> None:
        self._query = request.query_params

    def once(self, name: str, *, required: bool = False) -> str | None:
        values = self._query.getlist(name)
        if len(values) > 1 or (required and not values):
            raise BadQuery(f"{name} is {'required, ' if required else 'given '}once")
        return values[0] if values else None

    def whole(self, name: str, default: int) -> int:
        value = self.once(name)
        if value is None:
            return default
        if not _DIGITS.fullmatch(value):
            raise BadQuery(f"{name} is a whole number, not {value!r}")
        return int(value)


def _search_asked(request: Request) -> tuple[str, list[str] | None, str | None, int, int]:
    """The ``text``, the ``type`` values (``None`` when none), the ``lang``, the ``limit`` and the ``offset`` of a search request.

    Raises:
        BadQuery: ``text`` is missing or given more than once; ``lang``, ``limit`` or ``offset`` is
            given more than once; or ``limit`` or ``offset`` is not a whole number. The ranges are the
            kit's to check.
    """
    asked = _Asked(request)
    text = asked.once(SEARCH_TEXT, required=True)
    return (
        text or "",
        request.query_params.getlist(SEARCH_TYPE) or None,
        asked.once(SEARCH_LANG),
        asked.whole(SEARCH_LIMIT, DEFAULT_LIMIT),
        asked.whole(SEARCH_OFFSET, 0),
    )


def add_search_route(
    router: APIRouter, kit: ServiceKit, docs: Callable[[Need], "RouteDocs"]
) -> None:
    """``GET /{tenant_segment}/{t}/rp-search``: gated by ``SEARCH`` and documented by ``docs(SEARCH)`` (D-6)."""
    as_caller = Depends(kit.gate.need(SEARCH))

    async def search(t: str, request: Request, caller: VerifiedCaller = as_caller) -> Response:
        return await search_page(request, kit, caller, t)

    docs(SEARCH).add_to(
        router,
        f"/{kit.settings.tenant_segment}/{{t}}/{SEARCH_ROUTE}",
        HTTPMethod.GET,
        search,
        name=SEARCH_ROUTE,
    )


async def search_page(
    request: Request, kit: ServiceKit, caller: VerifiedCaller, tenant: str
) -> Response:
    """The search of ``tenant`` (its id in the path) across types, as JSON only (D-6).

    Access is the kit's: ``ServiceKit.search`` checks ``read`` on the tenant as a listing's gate
    does, so the refusals are those of a listing and nothing is checked twice.

    Raises:
        NotAcceptable: ``Accept`` does not allow JSON.
        BadQuery: As ``_search_asked`` and ``ServiceKit.search`` say.
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller may see the tenant but not read it.
    """
    accepted_among(request.headers.get(ACCEPT), (JSON,), f"a search is served as {JSON}")
    text, types, lang, limit, offset = _search_asked(request)
    page = await kit.search(tenant, caller, text, types, lang=lang, limit=limit, offset=offset)
    return Response(
        page.model_dump_json(exclude_none=True), media_type=JSON, headers={VARY: ACCEPT}
    )
