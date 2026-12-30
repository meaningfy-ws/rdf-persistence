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
from mcp.types import INTERNAL_ERROR, INVALID_PARAMS, CallToolResult

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    ClassArguments,
    LookupArguments,
    LookupPage,
    ReadArguments,
    TenantPageArguments,
)
from rdf_persistence.api.entrypoints.mcp_calls import (
    describe_class,
    list_tenants,
    lookup,
    read_aggregate,
    tool_error,
)
from rdf_persistence.api.entrypoints.negotiation import etag_of
from rdf_persistence.core.domain.exceptions import (
    Forbidden,
    NotFound,
    PersistenceError,
    StoredDataInvalid,
)
from tests.scene import Scene
from tests.toy_mcp import MCP_AGENT, READ_ONLY, mcp_scene, mcp_session
from tests.toy_service import ADA, DUNE_BODY, RITA, TENANT_BODY, principal_of

pytestmark = pytest.mark.spec(
    "rp-mcp-surface", "A refused MCP call carries REST's problem", confidence="medium"
)

A2 = principal_of("a2")
CEILINGS = {**READ_ONLY, A2: [Action.READ, Action.MODIFY]}
ERROR_LOGGER = "rdf_persistence.api.entrypoints.mcp_server"


def caller(who: str, agent: str = MCP_AGENT) -> VerifiedCaller:
    return VerifiedCaller(principal=principal_of(who), agent=agent, global_roles=None)


async def call_tool(scene: Scene, name: str, arguments: dict[str, object]) -> CallToolResult:
    """One tool call through the endpoint, as ada's assistant."""
    service = scene.service
    async with mcp_session(service, service.mcp_bearer("ada")) as session:
        return await session.call_tool(name, arguments)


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


@pytest.mark.spec(
    "rp-observability", "Log records carry a constant message and conventional attributes"
)
async def test_an_unexpected_failure_over_stored_data_is_logged_without_the_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    error = RuntimeError("a read failed")
    error.__cause__ = StoredDataInvalid("the slot holds stored-tenant-text")
    async with mcp_scene(CEILINGS) as scene:
        # injected: stored data the toolkit refuses is a mapped error, which never comes here
        scene.service.store.on("query", cast(PersistenceError, error), times=50)
        with caplog.at_level(logging.DEBUG), pytest.raises(ExceptionGroup):
            await call_tool(scene, "read_aggregate", arguments(scene).model_dump())
    [record] = [r for r in caplog.records if r.name == ERROR_LOGGER]
    logged = caplog.text + "".join(str(vars(r)) for r in caplog.records)
    assert "stored-tenant-text" not in logged, "no message, attribute or traceback quotes it"
    assert vars(record)["error.type"] == "builtins.RuntimeError", "the error's type"
    assert vars(record)["rp.error.detail"].endswith(".StoredDataInvalid"), "its cause's type"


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


# --- stage 2.1: list_tenants and describe_class ---------------------------------------------------

READ_TOOLS = pytest.mark.spec("rp-mcp-surface", "Every MCP call is checked as REST checks it")
STRANGER = f"{MCP_AGENT}/stranger"  # an agent the policy holds no ceiling for


async def a_second_tenant(scene: Scene) -> str:
    """A tenant made by ada, whom rita has no grant in."""
    made = await scene.http.post("/libraries", json=TENANT_BODY, headers=scene.headers(ADA))
    assert made.status_code == 201, made.text
    return made.json()["id"]


@READ_TOOLS
async def test_a_caller_lists_only_the_tenants_it_is_granted_in() -> None:  # TC-2.1-1
    async with mcp_scene(CEILINGS) as scene:
        await a_second_tenant(scene)
        page = await list_tenants(scene.service.kit, caller(RITA), TenantPageArguments())
        assert [item.id for item in page.items] == [scene.tenant_iri], "t1 only, not ada's t2"
        assert page.total == 1, "counted after the filter"


@READ_TOOLS
async def test_the_agent_ceiling_cuts_the_actions_listed_and_rest_keeps_its_own() -> None:
    """TC-2.1-4 and TC-2.1-5: ada (read, modify, delete, administer) under a ``[read]`` agent."""
    async with mcp_scene(CEILINGS) as scene:
        page = await list_tenants(scene.service.kit, caller(ADA), TenantPageArguments())
        assert page.items[0].allowed_actions == [Action.READ], "the policy's ceiling, not kit.rules"
        rest = await scene.http.get("/libraries", headers=scene.headers(ADA))
        assert Action.MODIFY in rest.json()["items"][0]["allowed_actions"], "REST is unchanged"


@READ_TOOLS
@pytest.mark.parametrize("limit", [51, 500], ids=["over max_page", "over the generated bound"])
async def test_a_limit_over_the_page_is_a_bad_query_tool_error(limit: int) -> None:  # TC-2.1-2
    async with mcp_scene(CEILINGS) as scene:
        result = await call_tool(scene, "list_tenants", {"limit": limit})
        assert result.is_error is True, "a tool error, not a protocol error"
        assert result.structured_content is not None
        assert result.structured_content["type"].endswith("problems/bad-query")


@READ_TOOLS
async def test_describing_an_unknown_class_is_a_bad_query_tool_error() -> None:  # TC-2.1-3
    async with mcp_scene(CEILINGS) as scene:
        result = await call_tool(scene, "describe_class", {"class_name": "Nope"})
        assert result.is_error is True, "a tool error"
        assert result.structured_content is not None
        assert result.structured_content["type"].endswith("problems/bad-query")


@READ_TOOLS
async def test_an_agent_the_policy_does_not_name_lists_nothing_and_still_describes() -> None:
    """TC-2.1-6 and TC-2.1-7: the unnamed agent has no actions, and the schema is public."""
    async with mcp_scene(CEILINGS) as scene:
        kit = scene.service.kit
        stranger = caller(ADA, STRANGER)
        page = await list_tenants(kit, stranger, TenantPageArguments())
        assert (page.items, page.total) == ([], 0), "an empty page, not an error"
        described = await describe_class(kit, stranger, ClassArguments(class_name="Book"))
        assert described.class_name == "Book", "the class description"
        assert described.writable is True, "a writable class"


# --- stage 2.2: list_aggregates -------------------------------------------------------------------


def pair(name: str, value: str) -> dict[str, str]:
    return {"name": name, "value": value}


@READ_TOOLS
@pytest.mark.parametrize(
    "extra",
    [
        {"query": [pair("fields", "label")]},
        {"query": [pair("cursor", "abc")]},
        {"query": [pair("limit", "5")]},
        {"query": [pair("offset", "5")]},
        {"query": [pair("nope", "x")]},
        {"limit": 51},
        {"class_name": "Nope"},
        {"query": [pair("label~", "u")] * 51},
    ],
    ids=[
        "fields",
        "cursor",
        "limit in query",
        "offset in query",
        "unknown slot",
        "over max_page",
        "unserved class",
        "over max_contains",
    ],
)
async def test_a_listing_the_tool_does_not_take_is_a_bad_query_tool_error(
    extra: dict[str, object],
) -> None:  # TC-2.2-2, -3, -4
    async with mcp_scene(CEILINGS) as scene:
        arguments = {"tenant": scene.tenant_iri.rsplit("/", 1)[-1], "class_name": "Book", **extra}
        result = await call_tool(scene, "list_aggregates", arguments)
        assert result.is_error is True, "a tool error, not a protocol error"
        assert result.structured_content is not None, "the error carries the problem"
        assert result.structured_content["type"].endswith("problems/bad-query")


# --- stage 2.3: lookup ----------------------------------------------------------------------------


def lookup_arguments(scene: Scene, **extra: object) -> dict[str, object]:
    return {"tenant": scene.tenant_iri.rsplit("/", 1)[-1], "text": "Dune", **extra}


@READ_TOOLS
async def test_a_lookup_finds_the_book_in_the_class_named() -> None:  # TC-2.3-1
    async with mcp_scene(CEILINGS) as scene:
        extra = {"class_names": ["Book"]}
        result = await call_tool(scene, "lookup", lookup_arguments(scene, **extra))
        assert result.is_error is False, "an answer, not a tool error"
        page = LookupPage.model_validate(result.structured_content)
        assert [item.iri for item in page.items] == [scene.book_iri], "b1, found by its label"


@READ_TOOLS
@pytest.mark.parametrize(
    "extra", [{}, {"limit": 100}], ids=["limit absent", "over max_page, capped"]
)
async def test_a_lookup_page_holds_at_most_max_page(extra: dict[str, object]) -> None:  # TC-2.3-1
    """``limit`` absent is ``max_page``, over it is ``max_page``, never a refusal (D-5)."""
    async with mcp_scene(CEILINGS) as scene:
        kit = scene.service.kit
        kit.toolkit.mcp.max_page = 2
        for label in ("Dune II", "Dune III"):  # with the scene's "Dune": three matches, two fit
            made = await scene.http.post(
                f"{scene.tenant}/books",
                json={**DUNE_BODY, "label": label},
                headers=scene.headers(ADA),
            )
            assert made.status_code == 201, made.text
        arguments = LookupArguments.model_validate(lookup_arguments(scene, **extra))
        page = await lookup(kit, caller(ADA), arguments)
        assert len(page.items) == 2, "max_page items of the three that match"


@READ_TOOLS
@pytest.mark.parametrize(
    "extra",
    [{"text": "x" * 201}, {"text": "x" * 200, "class_names": ["Nope"]}],
    ids=["text of 201 characters", "unserved class"],
)
async def test_a_lookup_the_service_refuses_is_a_bad_query_tool_error(
    extra: dict[str, object],
) -> None:  # TC-2.3-2
    async with mcp_scene(CEILINGS) as scene:
        result = await call_tool(scene, "lookup", lookup_arguments(scene, **extra))
        assert result.is_error is True, "a tool error, not a protocol error"
        assert result.structured_content is not None, "the error carries the problem"
        assert result.structured_content["type"].endswith("problems/bad-query")


@READ_TOOLS
async def test_an_agent_the_policy_does_not_name_may_not_look_up() -> None:  # TC-2.3-3
    async with mcp_scene(CEILINGS) as scene:
        kit = scene.service.kit
        arguments = LookupArguments.model_validate(lookup_arguments(scene))
        with pytest.raises(Forbidden) as raised:
            await lookup(kit, caller(ADA, STRANGER), arguments)
        answer = tool_error(kit, raised.value)
        assert answer.is_error is True, "a tool error"
        assert answer.structured_content is not None, "the error carries the problem"
        assert answer.structured_content["type"].endswith("problems/forbidden")
