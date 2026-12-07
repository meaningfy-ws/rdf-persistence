"""The MCP SDK names the toolkit relies on exist in the pinned release (mcp-surface D-1)."""

import importlib
import inspect

import pytest

pytestmark = pytest.mark.spec(none="tooling: pins the SDK names of mcp-surface D-1")

IMPORTS = [
    ("mcp.server", "Server"),
    ("mcp.types", "Tool"),
    ("mcp.types", "ToolAnnotations"),
    ("mcp.types", "ListToolsResult"),
    ("mcp.types", "CallToolResult"),
    ("mcp.types", "TextContent"),
    ("mcp", "MCPError"),
    ("mcp.types", "INVALID_PARAMS"),
    ("mcp.types", "INTERNAL_ERROR"),
    ("mcp.types", "CallToolRequestParams"),
    ("mcp.types", "PaginatedRequestParams"),
    ("mcp.server", "ServerRequestContext"),
    ("mcp.server.transport_security", "TransportSecuritySettings"),
]


@pytest.mark.parametrize(("module", "name"), IMPORTS)
def test_sdk_name_imports(module: str, name: str) -> None:
    found = importlib.import_module(module)
    assert hasattr(found, name), f"{module}.{name} is gone from the MCP SDK"


@pytest.mark.parametrize(
    ("callable_name", "keyword"),
    [
        ("__init__", "on_list_tools"),
        ("__init__", "on_call_tool"),
        ("streamable_http_app", "stateless_http"),
        ("streamable_http_app", "json_response"),
        ("streamable_http_app", "streamable_http_path"),
        ("streamable_http_app", "max_request_body_size"),
        ("streamable_http_app", "transport_security"),
    ],
)
def test_server_keyword(callable_name: str, keyword: str) -> None:
    from mcp.server import Server

    parameters = inspect.signature(getattr(Server, callable_name)).parameters
    assert keyword in parameters, f"Server.{callable_name} no longer accepts {keyword}"


def test_server_has_session_manager() -> None:
    from mcp.server import Server

    assert hasattr(Server, "session_manager"), "Server.session_manager is gone from the MCP SDK"
