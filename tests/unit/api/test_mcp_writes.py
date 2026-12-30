"""The write group of the MCP tools: create, replace and move (mcp-surface D-5, D-6; TC-3.2-1 to TC-3.2-11).

Each test enters the service's lifespan itself and calls through the endpoint, as an assistant does.
The moves under an agent's ceiling are ``tests/unit/workflow/test_move_ceiling.py``'s.
"""

import logging
from typing import Any

import pytest
from mcp import MCPError
from mcp.types import INVALID_PARAMS

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from rdf_persistence.core.domain.exceptions import (
    InvalidBody,
    StoredDataInvalid,
    StoreUnavailable,
)
from rdf_persistence.persistence.services.jsonld import INVALID_ID
from tests.logs import attributes, records_of
from tests.scene import Scene
from tests.toy_mcp import (
    EDITING,
    READ_ONLY,
    WRITES,
    agent_acted,
    call_tool,
    mcp_scene,
    mcp_session,
    problem_of,
    tenant_of,
    version_of,
)
from tests.toy_service import DUNE_BODY, principal_of, store_scan
from tests.unit.api.transition_scene import unread_after_write

CHECKED = "Every MCP call is checked as REST checks it"
pytestmark = pytest.mark.spec("rp-mcp-surface", CHECKED, confidence="medium")

SWITCHED = "Read-only unless the service allows more"
WRITE_TOOLS = ["create_aggregate", "replace_aggregate", "move_aggregate"]
NO_LABEL = {k: v for k, v in DUNE_BODY.items() if k != "label"}


def replace_arguments(scene: Scene, version: str, body: dict[str, Any] | None = None) -> dict:
    return {
        "tenant": tenant_of(scene),
        "iri": scene.book_iri,
        "version": version,
        "document": body or {**DUNE_BODY, "label": "Dune Messiah"},
    }


async def book_etag(scene: Scene) -> str:
    """The ETag REST answers for the book now: unchanged means nothing was written."""
    read = await scene.http.get(scene.book, headers=scene.headers("ada"))
    return read.headers["etag"]


@pytest.mark.spec("rp-mcp-surface", "A refused MCP call carries REST's problem")
async def test_a_null_id_is_refused_in_rest_s_words() -> None:
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        version = await version_of(scene, scene.book_iri)
        body = {**DUNE_BODY, "id": None}
        created = {"tenant": tenant_of(scene), "class_name": "Book", "document": body}
        for tool, arguments in (
            ("create_aggregate", created),
            ("replace_aggregate", replace_arguments(scene, version, body)),
        ):
            problem = problem_of(await call_tool(scene, tool, arguments))
            assert (problem["status"], problem["detail"]) == (422, INVALID_ID), tool


@pytest.mark.spec("rp-mcp-surface", SWITCHED, "the default")
async def test_no_write_tool_is_listed_or_served_unless_writes_are_on() -> None:  # TC-3.2-1
    async with mcp_scene(EDITING) as scene:
        service = scene.service
        async with mcp_session(service, service.mcp_bearer("ada")) as session:
            listed = [tool.name for tool in (await session.list_tools()).tools]
            assert not set(WRITE_TOOLS) & set(listed), "no write tool is listed"
            with pytest.raises(MCPError) as raised:
                await session.call_tool("create_aggregate", {"tenant": "t", "class_name": "Book"})
        assert raised.value.code == INVALID_PARAMS, "-32602: the tool is unknown"


async def test_the_write_tools_are_listed_when_writes_are_on() -> None:  # TC-3.2-1
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        service = scene.service
        async with mcp_session(service, service.mcp_bearer("ada")) as session:
            listed = [tool.name for tool in (await session.list_tools()).tools]
        assert [name for name in listed if name in WRITE_TOOLS] == WRITE_TOOLS, "all, in order"


async def test_an_editor_replaces_a_book_through_an_agent_that_may_modify() -> None:  # TC-3.2-2
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        version = await version_of(scene, scene.book_iri)
        result = await call_tool(scene, "replace_aggregate", replace_arguments(scene, version))
        assert not result.is_error, result
        read = AggregateRead.model_validate(result.structured_content)
        assert read.version != version, "a new version"
        assert read.document["label"] == "Dune Messiah", "the stored document"
        assert await book_etag(scene) != scene.book_etag, "REST sees the change"
        assert await agent_acted(scene), "the activity names the agent as its service agent"


@pytest.mark.spec("rp-mcp-surface", CHECKED, "allowed to the user, not to the agent")
async def test_a_replace_under_a_read_only_ceiling_is_forbidden_and_writes_nothing() -> (
    None
):  # TC-3.2-3
    async with mcp_scene(READ_ONLY, settings=WRITES) as scene:
        version = await version_of(scene, scene.book_iri)
        result = await call_tool(scene, "replace_aggregate", replace_arguments(scene, version))
        assert problem_of(result)["status"] == 403, "forbidden"
        assert await book_etag(scene) == scene.book_etag, "nothing was written"


@pytest.mark.spec("rp-mcp-surface", SWITCHED, "a stale version")
async def test_a_replace_naming_a_stale_version_is_a_conflict() -> None:  # TC-3.2-4
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        version = await version_of(scene, scene.book_iri)
        first = await call_tool(scene, "replace_aggregate", replace_arguments(scene, version))
        assert not first.is_error, first
        stale = await call_tool(scene, "replace_aggregate", replace_arguments(scene, version))
        assert problem_of(stale)["type"].endswith("problems/conflict"), "a conflict"


@pytest.mark.spec(
    "rp-mcp-surface", "A refused MCP call carries REST's problem", "a body that breaks the shapes"
)
@pytest.mark.parametrize("tool", ["create_aggregate", "replace_aggregate"])
async def test_a_body_that_breaks_the_shapes_is_an_invalid_body_naming_the_slot(
    tool: str,
) -> None:  # TC-3.2-5
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        version = await version_of(scene, scene.book_iri)
        arguments = (
            {"tenant": tenant_of(scene), "class_name": "Book", "document": NO_LABEL}
            if tool == "create_aggregate"
            else replace_arguments(scene, version, NO_LABEL)
        )
        problem = problem_of(await call_tool(scene, tool, arguments))
        assert problem["type"].endswith("problems/invalid-body"), problem
        assert "prefLabel" in problem["detail"], "the detail names the title the book lacks"
        assert await book_etag(scene) == scene.book_etag, "nothing was written"


@pytest.mark.parametrize("tool", ["create_aggregate", "replace_aggregate"])
async def test_a_class_the_service_writes_is_refused_as_a_bad_query(tool: str) -> None:  # TC-3.2-6
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        scan = await store_scan(scene.service.kit, scene.tenant_iri, principal_of("ada"))
        arguments: dict[str, Any] = {"tenant": tenant_of(scene), "document": DUNE_BODY}
        if tool == "create_aggregate":
            arguments["class_name"] = "Scan"
        else:
            arguments |= {"iri": scan.id, "version": "x"}
        problem = problem_of(await call_tool(scene, tool, arguments))
        assert problem["type"].endswith("problems/bad-query"), problem
        assert "written by the service" in problem["detail"], "REST mounts no such write"


async def test_an_editor_creates_a_book_under_its_tenant() -> None:  # TC-3.2-7
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        arguments = {"tenant": tenant_of(scene), "class_name": "Book", "document": DUNE_BODY}
        result = await call_tool(scene, "create_aggregate", arguments)
        assert not result.is_error, result
        read = AggregateRead.model_validate(result.structured_content)
        assert read.iri.startswith(scene.tenant_iri), "a new IRI under the tenant"
        assert read.iri != scene.book_iri, "a new aggregate"
        assert read.class_name == "Book"


@pytest.mark.parametrize(
    ("error", "slug", "own_detail"),
    [
        (StoreUnavailable("secret"), "unavailable", ""),
        (InvalidBody("what to fix"), "invalid-body", ": what to fix"),
        (RuntimeError("secret"), "internal-error", ""),
    ],
    ids=["a detail REST hides", "a detail REST gives", "no toolkit error"],
)
async def test_a_stored_move_whose_read_fails_is_a_tool_error_that_says_applied(
    error: Exception, slug: str, own_detail: str
) -> None:
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        before = await version_of(scene, scene.book_iri)
        arguments = {
            "tenant": tenant_of(scene),
            "iri": scene.book_iri,
            "version": before,
            "target_state": "in_review",
        }
        async with unread_after_write(scene, error):
            problem = problem_of(await call_tool(scene, "move_aggregate", arguments))
        now = await scene.http.get(scene.book, headers=scene.headers("ada"))
        assert now.json()["workflow_status"] == "review:in_review", "REST shows the new state"
        assert problem["type"].endswith(f"problems/{slug}"), "the problem of the read's error"
        stored = "the move is stored, but the read after it failed"
        assert problem.get("detail") == stored + own_detail, problem
        assert "secret" not in str(problem), "never the text of an error REST hides"
        version = now.headers["etag"].strip('"')
        assert version != before, "a new version"
        assert problem["applied"] == {"id": scene.book_iri, "version": version}


@pytest.mark.spec(
    "rp-observability", "Log records carry a constant message and conventional attributes"
)
@pytest.mark.parametrize(
    ("cause", "traced"),
    [
        pytest.param(StoredDataInvalid("holds stored-tenant-text"), False, id="can-quote-a-value"),
        pytest.param(None, True, id="quotes-no-value"),
    ],
)
async def test_the_failed_read_after_a_move_is_logged_without_a_stored_value(
    cause: Exception | None, traced: bool, caplog: pytest.LogCaptureFixture
) -> None:
    error = RuntimeError("a read failed")
    error.__cause__ = cause
    async with mcp_scene(EDITING, settings=WRITES) as scene:
        arguments = {
            "tenant": tenant_of(scene),
            "iri": scene.book_iri,
            "version": await version_of(scene, scene.book_iri),
            "target_state": "in_review",
        }
        with caplog.at_level(logging.DEBUG):
            async with unread_after_write(scene, error):
                problem_of(await call_tool(scene, "move_aggregate", arguments))
    [record] = records_of(caplog, "mcp-read-after-write")
    logged = caplog.text + "".join(str(vars(r)) for r in caplog.records)
    assert "stored-tenant-text" not in logged, "no message, attribute or traceback quotes it"
    assert attributes(record)["error.type"] == "builtins.RuntimeError", "the error's type"
    assert bool(record.exc_info) is traced, "a traceback only where no value can be in it"
    named = None if traced else "rdf_persistence.core.domain.exceptions.StoredDataInvalid"
    assert attributes(record).get("rp.error.detail") == named, "the cause the traceback would show"
