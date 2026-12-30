"""``install_mcp``: serves the kit's schema over MCP beside its HTTP API (mcp-surface D-7).

The MCP SDK is the optional extra ``rdf-persistence[mcp]``: it is imported when ``install_mcp`` runs,
never when the package is imported (D-1).
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from fastapi import FastAPI
from starlette.routing import Match, Route
from starlette.types import ASGIApp

from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.mcp_edge import McpEdge, metadata_endpoint, metadata_url
from rdf_persistence.api.entrypoints.service import require_same_principals
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.persistence.services.decoding import quoting_cause, traceable

if TYPE_CHECKING:  # the SDK is an extra: its names are read by the type checker only
    from mcp.server import Server

    from rdf_persistence.api.entrypoints.mcp_catalogue import Catalogue

MISSING_EXTRA = (
    "install_mcp needs the MCP SDK; install the extra: pip install 'rdf-persistence[mcp]'"
)
SERVER_NAME = "rdf-persistence"
INTERNAL = "internal error"
HTTP_METHODS = ("GET", "POST")

log = logging.getLogger(__name__)


def install_mcp(app: FastAPI, kit: ServiceKit, *, verifier: TokenVerifier) -> None:
    """Serve the kit's schema over MCP at ``kit.toolkit.mcp.path``, after ``install_service``.

    ``verifier`` verifies the endpoint's own tokens, those whose audience is
    ``settings.mcp.resource``; the HTTP API's verifier is refused. A call acts for its token's user
    through the agent the token names, else ``settings.mcp.agent``, whose ceiling the policy must
    hold. The endpoint is a route of ``app``; its protected-resource metadata is a public ``GET``.

    Raises:
        ImportError: The extra ``rdf-persistence[mcp]`` is not installed.
        ValueError: ``settings.mcp.resource``, ``authorization_servers`` or ``agent`` is unset;
            ``verifier`` is ``kit.verifier``, or states an audience that is not the resource; the
            path of the resource is not ``settings.mcp.path``; the policy holds no ceiling for the
            agent; or a route of ``app`` already answers the endpoint's path or its metadata's.
        InvalidIri: ``verifier`` mints principals by another template than the kit's.
    """
    try:
        import mcp  # noqa: F401 -- imported only to check the extra is installed
    except ImportError as error:
        raise ImportError(MISSING_EXTRA) from error
    _require_fit(app, kit, verifier)

    from rdf_persistence.api.entrypoints.mcp_calls import CALLS
    from rdf_persistence.api.entrypoints.mcp_catalogue import build_catalogue
    from rdf_persistence.api.entrypoints.mcp_writes import WRITE_CALLS

    settings = kit.toolkit.mcp
    server = _server_of(kit, build_catalogue(kit, settings, {**CALLS, **WRITE_CALLS}))
    edge = McpEdge(
        _sdk_app(kit, server),
        verifier=verifier,
        settings=settings,
        base=kit.settings.base,
        metadata_url=metadata_url(settings),
    )
    app.router.routes.append(Route(settings.path, endpoint=edge))
    app.add_api_route(
        urlsplit(metadata_url(settings)).path,
        metadata_endpoint(settings),
        methods=["GET"],
        include_in_schema=False,
    )
    _run_session_manager(app, server)


def _require_fit(app: FastAPI, kit: ServiceKit, verifier: TokenVerifier) -> None:
    """Refuse, before anything is mounted, a set-up the MCP surface cannot serve safely (D-7)."""
    settings = kit.toolkit.mcp
    unset = [
        f"settings.mcp.{slot}"
        for slot in ("resource", "authorization_servers", "agent")
        if not getattr(settings, slot)
    ]
    if unset:
        raise ValueError(
            f"the MCP surface needs {', '.join(unset)}, which {'is' if len(unset) == 1 else 'are'} not set"
        )
    assert settings.resource, "checked above"
    assert settings.agent, "checked above"
    _require_own_verifier(kit, verifier)
    if not kit.policy.names_agent(settings.agent):
        raise ValueError(f"the policy holds no ceiling for settings.mcp.agent {settings.agent}")
    for path in (settings.path, urlsplit(metadata_url(settings)).path):
        if _answered(app, path):
            raise ValueError(f"a route of the app already answers {path}")


def _require_own_verifier(kit: ServiceKit, verifier: TokenVerifier) -> None:
    """Refuse a verifier that is the HTTP API's, states another audience, or mints other principals."""
    settings = kit.toolkit.mcp
    assert settings.resource, "the resource is set"
    if verifier is kit.verifier:
        raise ValueError(
            "the MCP surface needs a verifier for its own audience, settings.mcp.resource"
        )
    audience = getattr(verifier, "audience", None)  # the port does not require it (RISK-4)
    if audience is not None and settings.resource not in (
        [audience] if isinstance(audience, str) else audience
    ):
        raise ValueError(
            f"the verifier's audience {audience!r} is not settings.mcp.resource {settings.resource!r}"
        )
    resource_path = urlsplit(settings.resource).path
    if resource_path != settings.path:
        raise ValueError(
            f"the path of settings.mcp.resource ({resource_path}) is not settings.mcp.path "
            f"({settings.path}): a token's audience would name another endpoint than the one served"
        )
    require_same_principals(kit, verifier)


def _answered(app: FastAPI, path: str) -> bool:
    """True when a route or mount of ``app`` answers ``path`` for some method."""
    scopes = ({"type": "http", "path": path, "method": method} for method in HTTP_METHODS)
    return any(route.matches(scope)[0] != Match.NONE for scope in scopes for route in app.routes)


def _sdk_app(kit: ServiceKit, server: "Server") -> ASGIApp:
    """The SDK's stateless JSON app, answering at ``/`` and only to the resource's own host and origin (DD-2)."""
    from mcp.server.transport_security import TransportSecuritySettings

    resource = urlsplit(kit.toolkit.mcp.resource or "")
    return server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        streamable_http_path="/",
        max_request_body_size=kit.max_body_bytes,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[resource.netloc],
            allowed_origins=[f"{resource.scheme}://{resource.netloc}"],
        ),
    )


def _server_of(kit: ServiceKit, catalogue: "Catalogue") -> "Server":
    """The SDK's ``Server`` that lists the catalogue's tools and answers their calls."""
    from mcp import MCPError
    from mcp.server import Server, ServerRequestContext
    from mcp.types import (
        INTERNAL_ERROR,
        CallToolRequestParams,
        CallToolResult,
        ListToolsResult,
        PaginatedRequestParams,
        TextContent,
    )
    from pydantic import ValidationError

    from rdf_persistence.api.entrypoints.mcp_calls import is_toolkit_error, tool_error
    from rdf_persistence.api.entrypoints.mcp_catalogue import TOOLS
    from rdf_persistence.api.entrypoints.mcp_edge import CALLER_KEY

    arguments_of = {row.name: row.arguments for row in TOOLS}

    async def on_list_tools(
        ctx: ServerRequestContext, params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(tools=catalogue.tools)

    async def answer(ctx: ServerRequestContext, params: CallToolRequestParams) -> CallToolResult:
        call = catalogue.call(params.name)
        try:
            arguments = arguments_of[params.name].model_validate(params.arguments or {})
        except ValidationError as error:
            return tool_error(kit, error)
        assert ctx.request is not None, "every call comes over HTTP, through the edge"
        caller = getattr(ctx.request.state, CALLER_KEY)
        try:
            result = await call(kit, caller, arguments)
        except Exception as error:
            if not is_toolkit_error(error):
                raise
            return tool_error(kit, error)
        return CallToolResult(
            content=[
                TextContent(
                    type="text", text=result.model_dump_json(by_alias=True, exclude_none=True)
                )
            ],
            structured_content=result.model_dump(mode="json", by_alias=True, exclude_none=True),
        )

    async def on_call_tool(
        ctx: ServerRequestContext, params: CallToolRequestParams
    ) -> CallToolResult:
        try:
            return await answer(ctx, params)
        except MCPError:
            raise
        except Exception as error:
            context = LogContext(
                step="mcp-call", error_type=error_type(error), error_detail=quoting_cause(error)
            )
            log.error(
                "unexpected failure in an MCP tool call",
                exc_info=traceable(error),
                extra=log_extra(context),
            )
            raise MCPError(INTERNAL_ERROR, INTERNAL) from None

    return Server(SERVER_NAME, on_list_tools=on_list_tools, on_call_tool=on_call_tool)


def _run_session_manager(app: FastAPI, server: "Server") -> None:
    """Make the app's lifespan run the server's session manager around the lifespan it has (D-7)."""
    inner = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(scope_app: FastAPI) -> AsyncIterator[Any]:
        async with server.session_manager.run(), inner(scope_app) as state:
            yield state

    app.router.lifespan_context = lifespan
