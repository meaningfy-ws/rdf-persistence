"""``POST {prefix}/{tenant_segment}/{t}/rp-graphql``: a client's GraphQL request over HTTP (gated-sparql-graphql D-9).

The route reads the request as REST reads a body, hands it to ``graphql_calls.execute``, which
decides the access, and writes the answer: an error of a resolver carries REST's problem, and no
exception's text leaves. ``graphql`` is an optional extra, imported only when the surface is on.
"""

import json
import logging
from collections.abc import Callable
from datetime import datetime
from functools import partial
from http import HTTPMethod
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import ValidationError

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import LAST_EVENT_ID
from rdf_persistence.api.entrypoints.problem_kinds import INTERNAL_ERROR, kind_of
from rdf_persistence.api.entrypoints.problems import problem_for, problem_of
from rdf_persistence.api.entrypoints.route_checks import NOTHING_DECLINED, Declined
from rdf_persistence.api.entrypoints.router import read_model
from rdf_persistence.collaboration.services.referrer_naming import located
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import (
    NotAcceptable,
    PayloadTooLarge,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.core.services.artifacts import CONTEXT_KEY
from rdf_persistence.persistence.services.jsonld import JsonLdError
from rdf_persistence.persistence.services.session_scope import utc_now

if TYPE_CHECKING:  # the library is an extra: its names are read by the type checker only
    from graphql import ExecutionResult, GraphQLError

GRAPHQL_ROUTE = "rp-graphql"  # under the toolkit's reserved prefix, as rp-sparql (D-15)
GRAPHQL_CONTEXT_FILE = "graphql-context.jsonld"  # graphql-rest-coverage D-15
MISSING_GRAPHQL = (
    "the GraphQL surface needs graphql-core; install the extra: "
    "pip install 'rdf-persistence[graphql]'"
)
INTERNAL_MESSAGE = "Internal error"

log = logging.getLogger(__name__)


def _quotes_a_value(error: BaseException) -> bool:
    """Whether ``error``, or one its traceback prints with it, is of a type whose text quotes a stored or sent value."""
    from graphql import GraphQLError

    quoting = (GraphQLError, ValidationError, JsonLdError, StoredDataInvalid)
    seen: set[int] = set()  # a chain of causes can be a circle
    link: BaseException | None = error
    while link is not None and id(link) not in seen:
        if isinstance(link, quoting):
            return True
        seen.add(id(link))
        link = link.__cause__ or link.__context__
    return False


def _answered(kit: ServiceKit, error: "GraphQLError") -> dict[str, Any]:
    """``error`` as the response carries it.

    One with no path, or raised by no code, is graphql-core's own word on the request and is kept.
    A resolver's is REST's problem for a toolkit error, and says nothing of any other.
    """
    original = error.original_error
    if original is None or error.path is None:
        return dict(error.formatted)
    if not isinstance(original, Exception) or kind_of(original) is None:
        context = LogContext(
            step="answer-graphql-internal-error",
            error_type=error_type(original),
            error_detail=".".join(map(str, error.path)),
        )
        log.error(
            "internal error answered",
            exc_info=None if _quotes_a_value(original) else original,
            extra=log_extra(context),
        )
        problem = problem_for(kit.settings.base, INTERNAL_ERROR)
        message = INTERNAL_MESSAGE
    else:
        problem = problem_of(
            original,
            base=kit.settings.base,
            locate=partial(located, kit.view, kit.iris),
            refusal_problems=kit.refusal_problems,
        )
        message = problem.title
    return {
        "message": message,
        "path": error.path,
        "extensions": {"problem": problem.model_dump(mode="json", exclude_none=True)},
    }


def _body(kit: ServiceKit, result: "ExecutionResult") -> dict[str, Any]:
    body: dict[str, Any] = {}
    if result.data is not None:  # every root field is nullable: no data means nothing ran
        body["data"] = result.data
    if result.errors:
        body["errors"] = [_answered(kit, error) for error in result.errors]
    return body


def add_graphql_route(
    router: APIRouter,
    kit: ServiceKit,
    *,
    clock: Callable[[], datetime] = utc_now,
    declined: Declined = NOTHING_DECLINED,
) -> None:
    """Add the GraphQL route of a tenant, and the public JSON-LD context of its names, to ``router`` when
    it is enabled; neither is in the OpenAPI document (D-5).

    A request whose ``Accept`` ranks server-sent events first is answered with them; a subscription
    only needs to name them. ``clock`` is where a subscription's "now" comes from, and its limits are
    ``kit.toolkit.sse``. ``declined`` is what REST does not mount (``build_schema``).

    Raises:
        ImportError: The surface is on and the extra ``rdf-persistence[graphql]`` is not installed.
        ValueError: The model holds a name GraphQL cannot carry (``build_schema``).
    """
    if not kit.toolkit.graphql.enabled:
        return  # build_router calls it unconditionally: its complexity is at Xenon's bound
    try:
        import graphql  # noqa: F401 -- imported only to check the extra is installed
    except ImportError as error:
        raise ImportError(MISSING_GRAPHQL) from error
    from rdf_persistence.api.entrypoints.graphql_answers import written
    from rdf_persistence.api.entrypoints.graphql_calls import Operation, execute
    from rdf_persistence.api.entrypoints.graphql_context import graphql_context
    from rdf_persistence.api.entrypoints.graphql_schema import build_schema
    from rdf_persistence.api.entrypoints.graphql_sse import (
        SSE,
        EventWriter,
        accepts_events,
        takes_events,
    )

    events = EventWriter(kit, clock, partial(_body, kit))
    schema = build_schema(kit, declined=declined)
    settings = kit.toolkit.graphql
    # D-11: a write's document travels in ``variables``, so the body is bounded as REST's is
    writes = settings.allow_writes or settings.allow_deletes
    body_limit = kit.max_body_bytes if writes else settings.max_query_bytes
    as_caller = Depends(kit.gate.caller)

    async def answer(t: str, request: Request, caller: VerifiedCaller = as_caller) -> Response:
        asked = await read_model(request, GraphqlRequest, body_limit)
        if len(asked.query.encode()) > settings.max_query_bytes:
            raise PayloadTooLarge(f"a query holds at most {settings.max_query_bytes} bytes")
        result = await execute(kit, schema, caller, t, asked)
        accept = request.headers.get("Accept")
        if isinstance(result, Operation):
            if not takes_events(accept):
                raise NotAcceptable(f"a subscription is answered as {SSE}")
            resumed = request.headers.get(LAST_EVENT_ID)
            return await events.subscription(caller, t, result, resumed)
        # before a stream starts, so that too large an answer is refused with the same status
        text = written(result, _body(kit, result), settings.max_result_bytes)
        if accepts_events(accept):
            return events.single(text)
        return Response(text, media_type=JSON, headers={"Cache-Control": "no-store"})

    router.add_api_route(
        f"/{kit.settings.tenant_segment}/{{t}}/{GRAPHQL_ROUTE}",
        answer,
        methods=[HTTPMethod.POST],
        name=GRAPHQL_ROUTE,
        include_in_schema=False,
    )

    document = json.dumps({CONTEXT_KEY: graphql_context(kit, schema)}, ensure_ascii=False)

    async def context() -> Response:
        return Response(document, media_type=JSON_LD)

    router.add_api_route(
        f"/{GRAPHQL_CONTEXT_FILE}",
        context,
        methods=[HTTPMethod.GET],
        name=GRAPHQL_CONTEXT_FILE,
        include_in_schema=False,
    )
