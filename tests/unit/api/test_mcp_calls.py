"""The ``read_aggregate`` call and the answers to its failures (mcp-surface D-5, D-8, DD-4).

TC-1.6-1, -7, -11, -12, -13. The other rows of the task's table (-2 to -6) are the feature's
scenarios: ``tests/feature/mcp_surface.feature`` runs them through the endpoint. Each test enters
the service's lifespan itself: the SDK's session manager holds a task group, which the task that
entered it must leave.
"""

import json
import logging
from typing import cast

import pytest
from mcp import MCPError
from mcp.types import INTERNAL_ERROR, INVALID_PARAMS

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ReadArguments
from rdf_persistence.api.entrypoints.mcp_calls import read_aggregate, tool_error
from rdf_persistence.api.entrypoints.negotiation import etag_of
from rdf_persistence.core.domain.exceptions import NotFound, PersistenceError, StoredDataInvalid
from tests.scene import Scene
from tests.toy_mcp import MCP_AGENT, READ_ONLY, mcp_scene, mcp_session
from tests.toy_service import principal_of

pytestmark = pytest.mark.spec(
    "rp-mcp-surface", "A refused MCP call carries REST's problem", confidence="medium"
)

A2 = principal_of("a2")
CEILINGS = {**READ_ONLY, A2: [Action.READ, Action.MODIFY]}
ERROR_LOGGER = "rdf_persistence.api.entrypoints.mcp_server"


def caller(who: str, agent: str = MCP_AGENT) -> VerifiedCaller:
    return VerifiedCaller(principal=principal_of(who), agent=agent, global_roles=None)


def arguments(scene: Scene, iri: str | None = None) -> ReadArguments:
    return ReadArguments(tenant=scene.tenant_iri.rsplit("/", 1)[-1], iri=iri or scene.book_iri)


async def test_a_reader_reads_the_document_and_its_version() -> None:  # TC-1.6-1
    async with mcp_scene(CEILINGS) as scene:
        read = await read_aggregate(scene.service.kit, caller("rita"), arguments(scene))
        assert read.iri == scene.book_iri
        assert read.class_name == "Book", "the served class"
        assert read.document["label"] == "Dune", "the JSON document REST answers"
        assert etag_of(read.version) == scene.book_etag, "the version REST wraps as the ETag"
        assert read.allowed_actions == [Action.READ], "a reader may only read"


async def test_the_agent_the_token_names_brings_its_own_ceiling() -> None:  # TC-1.6-11
    async with mcp_scene(CEILINGS) as scene:
        read = await read_aggregate(scene.service.kit, caller("ada", A2), arguments(scene))
        assert read.allowed_actions == [Action.READ, Action.MODIFY], (
            "a2's ceiling cuts ada's rights, not the MCP agent's"
        )


async def test_the_tenant_root_is_not_found_and_answered_as_such() -> None:  # TC-1.6-12
    async with mcp_scene(CEILINGS) as scene:
        kit = scene.service.kit
        with pytest.raises(NotFound, match="no served aggregate") as raised:
            await read_aggregate(kit, caller("ada"), arguments(scene, scene.tenant_iri))
        answer = tool_error(kit, raised.value)
        assert answer.is_error is True
        problem = answer.structured_content
        assert problem is not None, "the error carries the problem"
        assert problem["status"] == 404, "not a 500"
        assert problem["type"].endswith("problems/not-found")
        text = answer.content[0].text  # type: ignore[union-attr]
        assert json.loads(text) == problem, "the text is the problem as JSON"


async def test_an_unexpected_failure_is_a_protocol_error_logged_once(
    caplog: pytest.LogCaptureFixture,
) -> None:  # TC-1.6-7
    async with mcp_scene(CEILINGS) as scene:
        service = scene.service
        # a planted fault: the fake takes any exception, though its signature says PersistenceError
        service.store.on("query", cast(PersistenceError, RuntimeError("boom")), times=50)
        with caplog.at_level(logging.INFO):
            async with mcp_session(service, service.mcp_bearer("ada")) as session:
                with pytest.raises(MCPError) as raised:
                    await session.call_tool("read_aggregate", arguments(scene).model_dump())
        assert raised.value.code == INTERNAL_ERROR, "-32603"
        assert raised.value.message == "internal error"
        assert raised.value.data is None, "no detail"
        errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert [r.name for r in errors] == [ERROR_LOGGER], "one record, ours"
        trace = errors[0].exc_info
        assert trace is not None, "with its trace"
        assert trace[0] is RuntimeError


async def test_a_tool_that_is_off_is_a_protocol_error_through_the_client() -> None:
    """DD-5 F1-3: ``delete_aggregate`` with deletes off is the unknown-tool SHALL, -32602."""
    async with mcp_scene(CEILINGS) as scene:
        service = scene.service
        async with mcp_session(service, service.mcp_bearer("ada")) as session:
            with pytest.raises(MCPError) as raised:
                await session.call_tool("delete_aggregate", {"iri": scene.book_iri})
        assert raised.value.code == INVALID_PARAMS, "-32602, not a tool result and not -32603"


async def test_a_stored_data_fault_is_an_internal_error_logged_as_rest_logs_it(
    caplog: pytest.LogCaptureFixture,
) -> None:  # TC-1.6-13
    async with mcp_scene(CEILINGS) as scene:
        service = scene.service
        service.store.on("query", StoredDataInvalid("planted"), times=50)
        with caplog.at_level(logging.INFO):
            async with mcp_session(service, service.mcp_bearer("ada")) as session:
                result = await session.call_tool("read_aggregate", arguments(scene).model_dump())
        problem = result.structured_content
        assert result.is_error is True, "a tool error"
        assert problem is not None, "the error carries the problem"
        assert problem["type"].endswith("problems/internal-error")
        assert problem["status"] == 500
        errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert [r.getMessage() for r in errors] == ["internal error answered"], "REST's one record"
