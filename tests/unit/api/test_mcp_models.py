"""The generated contracts and settings of the MCP surface (mcp-surface D-2, D-3)."""

import pytest
from pydantic import ValidationError

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    ReadArguments,
    ReplaceArguments,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    McpSettings,
    ToolkitSettings,
)

pytestmark = pytest.mark.spec(none="tooling: the generated models of the MCP surface")


def test_the_default_settings_serve_reads_only() -> None:
    mcp = ToolkitSettings().mcp
    assert mcp.max_page == 50, "the largest page defaults to 50"
    assert mcp.path == "/mcp", "the endpoint is mounted at /mcp"
    assert mcp.allow_writes is False, "writes are off by default"
    assert mcp.allow_deletes is False, "deletes are off by default"
    assert mcp.resource is None, "the resource has no default"
    assert mcp.authorization_servers is None, "the issuers have no default"
    assert mcp.agent is None, "the agent has no default"


@pytest.mark.parametrize("max_page", [0, 201])
def test_a_page_outside_one_to_two_hundred_is_refused(max_page: int) -> None:
    with pytest.raises(ValidationError):
        McpSettings(max_page=max_page)


def test_a_replace_requires_tenant_iri_version_and_document() -> None:
    required = ReplaceArguments.model_json_schema()["required"]
    assert {"tenant", "iri", "version", "document"} <= set(required), "the replace's required slots"


def test_a_read_without_its_iri_is_refused() -> None:
    with pytest.raises(ValidationError, match="iri"):
        ReadArguments(tenant="t1")
