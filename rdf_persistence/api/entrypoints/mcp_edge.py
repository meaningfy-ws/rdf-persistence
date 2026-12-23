"""The edge of the MCP surface (mcp-surface D-4): the bearer check in front of the SDK's app.

``McpEdge`` answers 401 before any MCP message is read, verifies the token, stamps the agent and
hands the verified caller to the inner app in ``scope["state"]["rp_mcp_caller"]``. It imports no MCP
code, so the check stands whatever the SDK does.
"""

from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any
from urllib.parse import urlsplit

from fastapi.responses import JSONResponse
from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.auth import BEARER_SCHEME
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ProtectedResourceMetadata
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import McpSettings
from rdf_persistence.api.entrypoints.problem_kinds import INVALID_TOKEN, kind_of
from rdf_persistence.api.entrypoints.problems import BEARER, WWW_AUTHENTICATE, problem_for
from rdf_persistence.core.domain.exceptions import IdentityUnavailable, InvalidToken
from rdf_persistence.core.domain.media import PROBLEM_JSON

HTTP_SCOPE = "http"
WEBSOCKET_SCOPE = "websocket"
LIFESPAN_SCOPE = "lifespan"
LIFESPAN_STARTUP = "lifespan.startup"
LIFESPAN_SHUTDOWN = "lifespan.shutdown"
WS_POLICY_VIOLATION = 1008
CALLER_KEY = "rp_mcp_caller"
METADATA_PREFIX = "/.well-known/oauth-protected-resource"
NO_TOKEN = "a bearer token is required"


def metadata_url(settings: McpSettings) -> str:
    """The address of the endpoint's protected-resource metadata (RFC 9728 section 3.1)."""
    assert settings.resource, "the MCP surface needs its resource"
    parts = urlsplit(settings.resource)
    return f"{parts.scheme}://{parts.netloc}{METADATA_PREFIX}{parts.path}"


def metadata_endpoint(settings: McpSettings) -> Callable[[], Awaitable[JSONResponse]]:
    """The route function that answers the metadata document, without a token."""
    assert settings.resource, "the MCP surface needs its resource"
    document = ProtectedResourceMetadata(
        resource=settings.resource,
        authorization_servers=settings.authorization_servers or [],
        bearer_methods_supported=["header"],
    ).model_dump(by_alias=True, exclude_none=True)

    async def protected_resource_metadata() -> JSONResponse:
        return JSONResponse(document)

    return protected_resource_metadata


class McpEdge:
    """An ASGI app that lets only a verified caller reach ``inner``."""

    def __init__(
        self,
        inner: ASGIApp,
        *,
        verifier: TokenVerifier,
        settings: McpSettings,
        base: str,
        metadata_url: str,
    ) -> None:
        self._inner = inner
        self._verifier = verifier
        self._settings = settings
        self._base = base
        self._challenge = f'{BEARER} resource_metadata="{metadata_url}"'

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != HTTP_SCOPE:
            await self._refuse_other(scope, receive, send)
            return
        token = self._token(scope)
        if token is None:
            await self._refuse(scope, receive, send, NO_TOKEN, invalid=False)
            return
        try:
            caller = await self._verifier.verify(token)
        except InvalidToken as error:
            await self._refuse(scope, receive, send, str(error), invalid=True)
            return
        except IdentityUnavailable as error:
            kind = kind_of(error)
            assert kind is not None, "IdentityUnavailable is mapped"
            problem = problem_for(self._base, kind, str(error))
            response = JSONResponse(
                problem.model_dump(exclude_none=True),
                status_code=problem.status,
                media_type=PROBLEM_JSON,
            )
            await response(scope, receive, send)
            return
        caller = caller.model_copy(update={"agent": caller.agent or self._settings.agent})
        state: MutableMapping[str, Any] = scope.setdefault("state", {})
        state[CALLER_KEY] = caller
        path = scope["path"]
        inner_scope = {**scope, "path": "/", "root_path": scope.get("root_path", "") + path}
        await self._inner(inner_scope, receive, send)

    @staticmethod
    async def _refuse_other(scope: Scope, receive: Receive, send: Send) -> None:
        """Only ``http`` reaches the inner app: a websocket is closed, a lifespan is completed here.

        The service's own lifespan runs from the FastAPI app, not through the edge (DD-2).
        """
        if scope["type"] == WEBSOCKET_SCOPE:
            await WebSocketClose(code=WS_POLICY_VIOLATION)(scope, receive, send)
        elif scope["type"] == LIFESPAN_SCOPE:
            while True:
                message = await receive()
                if message["type"] == LIFESPAN_STARTUP:
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == LIFESPAN_SHUTDOWN:
                    await send({"type": "lifespan.shutdown.complete"})
                    return

    @staticmethod
    def _token(scope: Scope) -> str | None:
        header = Request(scope).headers.get("authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() != BEARER_SCHEME or not token.strip():
            return None
        return token.strip()

    async def _refuse(
        self, scope: Scope, receive: Receive, send: Send, detail: str, *, invalid: bool
    ) -> None:
        """401 with the metadata address, built here: ``problem_response`` writes a bare ``Bearer``."""
        problem = problem_for(self._base, INVALID_TOKEN, detail)
        challenge = f'{self._challenge}, error="invalid_token"' if invalid else self._challenge
        response = JSONResponse(
            problem.model_dump(exclude_none=True),
            status_code=problem.status,
            media_type=PROBLEM_JSON,
            headers={WWW_AUTHENTICATE: challenge},
        )
        await response(scope, receive, send)
