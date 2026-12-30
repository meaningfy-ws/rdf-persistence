"""GraphQL over server-sent events: ``next`` messages and ``complete`` (graphql-read-write D-14).

The route chooses this writer by ``Accept`` and gives it how a result is written as a body. Imports
``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import AsyncGenerator, Callable
from contextlib import aclosing
from datetime import datetime
from typing import Any, cast

from fastapi.sse import EventSourceResponse, format_sse_event
from graphql import ExecutionResult, GraphQLError
from starlette.types import Receive, Scope, Send

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.activity_feed import activity_feed
from rdf_persistence.api.entrypoints.graphql_answers import encoded
from rdf_persistence.api.entrypoints.graphql_bounds import dry_run
from rdf_persistence.api.entrypoints.graphql_calls import Operation
from rdf_persistence.api.entrypoints.graphql_messages import activity_messages
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import LINK, accepted_among
from rdf_persistence.api.entrypoints.responses import CONTEXT_REL
from rdf_persistence.core.domain.exceptions import (
    Forbidden,
    NotAcceptable,
    NotFound,
    QueryRefused,
)
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.events.services.event_stream import KEEP_ALIVE, RESET, Signal

SSE = EventSourceResponse.media_type
_SUBSCRIPTION_FIELD = "activities"  # the path of an error when the answer has no root field

Body = Callable[[ExecutionResult], dict[str, Any]]


def accepts_events(accept: str | None) -> bool:
    """Whether ``accept`` ranks server-sent events above JSON, which wins a tie and ``*/*``."""
    try:
        return accepted_among(accept, (JSON, SSE), "") == SSE
    except NotAcceptable:
        return False  # as without server-sent events: the JSON answer never refused an Accept


def takes_events(accept: str | None) -> bool:
    """Whether ``accept`` names server-sent events and does not refuse them: what a subscription needs.

    ``*/*`` and no header do not name them; what else the header ranks higher does not matter.
    """
    if accept is None or SSE not in accept.lower():
        return False
    try:
        accepted_among(accept, (SSE,), "")
    except NotAcceptable:
        return False
    return True


def _next(text: str, activity: str | None = None) -> bytes:
    return format_sse_event(event="next", data_str=text, id=activity)


# an empty data line: an EventSource dispatches no event that has no data field at all
_COMPLETE = format_sse_event(event="complete", data_str="")


def _root_key(operation: Operation) -> str:
    """The key the client gave the root field, its alias if it has one."""
    # graphql-core itself resolves the operation, the fragments and the alias
    found = dry_run(*operation, lambda *_, **__: None).data
    return next(iter(found or ()), _SUBSCRIPTION_FIELD)


class _Stream(EventSourceResponse):
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Starlette leaves the body open when the client leaves between two messages
        async with aclosing(cast("AsyncGenerator[bytes]", self.body_iterator)):
            await super().__call__(scope, receive, send)


class EventWriter:
    """The server-sent answers of one service's GraphQL route; ``clock`` says when a stream is over."""

    def __init__(self, kit: ServiceKit, clock: Callable[[], datetime], body: Body) -> None:
        self._kit, self._body, self._most = kit, body, kit.toolkit.graphql.max_result_bytes
        self._feed = activity_feed(kit, kit.toolkit.sse, clock)

    def _response(self, events: AsyncGenerator[bytes]) -> EventSourceResponse:
        headers = {
            # as rp-events is answered
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            LINK: f'<{self._kit.context_url}>; rel="{CONTEXT_REL}"',
        }
        return _Stream(events, headers=headers)

    def single(self, text: str) -> EventSourceResponse:
        """``text``, the answer to a query, a mutation or a refused document: one ``next``, then ``complete``."""

        async def events() -> AsyncGenerator[bytes]:
            yield _next(text)
            yield _COMPLETE

        return self._response(events())

    async def subscription(
        self, caller: VerifiedCaller, t: str, operation: Operation, last_event_id: str | None
    ) -> EventSourceResponse:
        """The stream of ``operation`` for ``caller``, resumed after ``last_event_id`` if given.

        Raises:
            NotFound: The tenant is not visible to the caller.
            Forbidden: The caller, or its agent, may not read the tenant.
        """
        access = await self._kit.gate.tenant_access(caller, t, Action.READ)
        feed = self._feed(caller, access, last_event_id)
        messages = activity_messages(self._kit, caller, t, operation, feed)
        return self._response(self._events(caller, t, messages, _root_key(operation)))

    async def _events(
        self,
        caller: VerifiedCaller,
        t: str,
        messages: AsyncGenerator[tuple[str, ExecutionResult] | Signal],
        root: str,
    ) -> AsyncGenerator[bytes]:
        """The wire of ``messages``. They end the same way at the lifetime, on a full queue and on
        lost access, so access is asked once more: only a lost one completes the subscription.
        """
        try:
            async with aclosing(messages):
                async for message in messages:
                    yield self._sent(message)
            await self._kit.gate.tenant_access(caller, t, Action.READ)
        except (Forbidden, NotFound) as lost:
            yield self._failed(lost, root)
            yield _COMPLETE
        except Exception as error:  # noqa: BLE001 -- answered and logged, never its text
            yield self._failed(error, root)  # no ``complete``: the client comes back and resumes

    def _sent(self, message: tuple[str, ExecutionResult] | Signal) -> bytes:
        if message == KEEP_ALIVE:
            return format_sse_event(comment=KEEP_ALIVE)
        if message == RESET:
            return _next(encoded({"data": None, "extensions": {"reset": True}}))
        activity, result = message
        try:
            return _next(encoded(self._body(result), self._most), activity)
        except QueryRefused as refused:
            # the stream goes on: a client that came back would only meet this message again
            (root,) = result.data or (_SUBSCRIPTION_FIELD,)
            return self._failed(refused, root, {root: None}, activity)

    def _failed(
        self,
        error: Exception,
        root: str,
        data: dict[str, Any] | None = None,
        activity: str | None = None,
    ) -> bytes:
        raised = GraphQLError(str(error), path=[root], original_error=error)
        return _next(encoded(self._body(ExecutionResult(data, [raised]))), activity)
