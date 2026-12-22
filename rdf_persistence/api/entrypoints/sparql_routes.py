"""``GET`` and ``POST {prefix}/{tenant_segment}/{t}/rp-sparql``: a client's SPARQL query, run on what the caller may read (gated-sparql-graphql D-5).

The route reads the query text (SPARQL 1.1 Protocol: ``query`` in the query string, a
``application/sparql-query`` body or a form), asks the gate for the caller's access, and hands the
text to ``kit.sparql``, which decides the dataset (D-4). It decides no access and opens no session.
"""

from http import HTTPMethod
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import request_media_type
from rdf_persistence.api.entrypoints.router import limited_body
from rdf_persistence.core.domain.exceptions import PayloadTooLarge, QueryRefused
from rdf_persistence.core.domain.media import ACCEPT, CONTENT_TYPE

SPARQL_ROUTE = (
    "rp-sparql"  # under the toolkit's reserved prefix, so no aggregate can shadow it (D-15)
)
QUERY_MEDIA = "application/sparql-query"
FORM_MEDIA = "application/x-www-form-urlencoded"
DATASET_PARAMETERS = ("default-graph-uri", "named-graph-uri")
NAMES_DATASET = "the service names the dataset"


def _refuse_dataset(fields: dict[str, list[str]]) -> None:
    if any(name in fields for name in DATASET_PARAMETERS):
        raise QueryRefused(NAMES_DATASET)


def _the_query(fields: dict[str, list[str]]) -> str:
    texts = fields.get("query", [])
    if len(texts) != 1:
        raise QueryRefused("a request carries one query")
    return texts[0]


async def query_text(request: Request, limit: int) -> str:
    """The query text of ``request``, at most ``limit`` bytes.

    Raises:
        UnsupportedMediaType: A ``POST`` body that is neither a query nor a form.
        PayloadTooLarge: The text is longer than ``limit`` bytes.
        QueryRefused: The request names the dataset, carries no or several queries, or is not text.
    """
    _refuse_dataset(parse_qs(request.url.query))
    if request.method == HTTPMethod.GET:
        text = _the_query(parse_qs(request.url.query))
        if len(text.encode()) > limit:
            raise PayloadTooLarge(f"a query holds at most {limit} bytes")
        return text
    media = request_media_type(request.headers.get(CONTENT_TYPE), (QUERY_MEDIA, FORM_MEDIA))
    body = await limited_body(request, limit)
    try:
        text = body.decode()
    except UnicodeDecodeError:
        raise QueryRefused("the query is not UTF-8 text") from None
    if media == QUERY_MEDIA:
        return text
    form = parse_qs(text)
    _refuse_dataset(form)
    return _the_query(form)


def add_sparql_route(router: APIRouter, kit: ServiceKit) -> None:
    """Add the gated SPARQL route of a tenant to ``router`` when it is enabled; not in the OpenAPI document (D-5)."""
    if not kit.toolkit.sparql.enabled:
        return  # build_router calls it unconditionally: its complexity is at Xenon's bound
    gate, limit = kit.gate, kit.toolkit.sparql.max_query_bytes
    as_caller = Depends(gate.caller)

    async def sparql(t: str, request: Request, caller: VerifiedCaller = as_caller) -> Response:
        access = await gate.tenant_access(caller, t, Action.READ)
        visibility = kit.sparql.admit(kit.policy, caller, access, kit.documents.aggregates.values())
        text = await query_text(request, limit)
        content, media_type = await kit.sparql.answer(
            access, visibility, text, request.headers.get(ACCEPT)
        )
        return Response(content, media_type=media_type, headers={"Cache-Control": "no-store"})

    router.add_api_route(
        f"/{kit.settings.tenant_segment}/{{t}}/{SPARQL_ROUTE}",
        sparql,
        methods=[HTTPMethod.GET, HTTPMethod.POST],
        name=SPARQL_ROUTE,
        include_in_schema=False,
    )
