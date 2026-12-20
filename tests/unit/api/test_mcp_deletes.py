"""The delete group of the MCP tools: ``delete_aggregate`` (mcp-surface D-5; TC-3.3-1 to TC-3.3-3, TC-3.3-5, TC-3.3-6).

Each test enters the service's lifespan itself and calls through the endpoint, as an assistant does.
"""

import pytest
from mcp import MCPError
from mcp.types import INVALID_PARAMS

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead, Deleted
from tests.scene import Scene, ban_reading
from tests.toy_mcp import (
    DELETES,
    ERASING,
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

CHECKED = "Every MCP call is checked as REST checks it"
pytestmark = pytest.mark.spec("rp-mcp-surface", CHECKED, confidence="medium")


def delete_arguments(scene: Scene, iri: str, version: str) -> dict[str, str]:
    return {"tenant": tenant_of(scene), "iri": iri, "version": version}


@pytest.mark.spec("rp-mcp-surface", "Read-only unless the service allows more", "the default")
async def test_the_delete_tool_is_unknown_unless_deletes_are_on() -> None:  # TC-3.3-1
    async with mcp_scene(ERASING, settings=WRITES) as scene:
        service = scene.service
        async with mcp_session(service, service.mcp_bearer("ada")) as session:
            listed = [tool.name for tool in (await session.list_tools()).tools]
            assert "delete_aggregate" not in listed, "writes on, deletes off: not listed"
            with pytest.raises(MCPError) as raised:
                await session.call_tool(
                    "delete_aggregate", {"tenant": "t", "iri": "i", "version": "v"}
                )
        assert raised.value.code == INVALID_PARAMS, "-32602: the tool is unknown"


async def test_an_editor_deletes_a_book_through_an_agent_that_may_delete() -> None:  # TC-3.3-2
    async with mcp_scene(ERASING, settings=DELETES) as scene:
        version = await version_of(scene, scene.book_iri)
        result = await call_tool(
            scene, "delete_aggregate", delete_arguments(scene, scene.book_iri, version)
        )
        assert not result.is_error, result
        assert Deleted.model_validate(result.structured_content).iri == scene.book_iri, "named"
        gone = await scene.http.get(scene.book, headers=scene.headers("ada"))
        assert gone.status_code == 404, "the book is gone"
        assert await agent_acted(scene), "the activity names the agent as its service agent"


async def test_a_class_that_refuses_while_referred_counts_the_hidden_referrer() -> None:  # TC-3.3-3
    async with mcp_scene(ERASING, settings=DELETES) as scene:
        headers = scene.headers("ada")
        author = await scene.http.post(
            f"{scene.tenant}/authors",
            json={"label": "Herbert", "description": "An author."},
            headers=headers,
        )
        assert author.status_code == 201, author.text
        author_iri = author.json()["id"]
        book = await scene.http.post(
            f"{scene.tenant}/books", json={**DUNE_BODY, "written_by": author_iri}, headers=headers
        )
        assert book.status_code == 201, book.text
        await ban_reading(scene, book.json()["id"])
        version = await version_of(scene, author_iri)
        problem = problem_of(
            await call_tool(scene, "delete_aggregate", delete_arguments(scene, author_iri, version))
        )
        assert problem["type"].endswith("problems/in-use"), problem
        assert problem["hidden_count"] == 1, "the referrer the caller cannot read is counted"
        assert book.json()["id"] not in str(problem), "and not named"


@pytest.mark.spec(
    "rp-mcp-surface",
    "Classes the service writes itself are not written through the tools",
    "a stored file cannot be deleted through the tools",
)
async def test_a_stored_file_is_refused_as_a_bad_query_and_stays() -> (
    None
):  # TC-3.3-5; TC-3.3-6 shares the guard
    async with mcp_scene(ERASING, settings=DELETES) as scene:
        scan = await store_scan(scene.service.kit, scene.tenant_iri, principal_of("ada"))
        problem = problem_of(
            await call_tool(scene, "delete_aggregate", delete_arguments(scene, scan.id, "x"))
        )
        assert problem["type"].endswith("problems/bad-query"), problem
        assert "written by the service" in problem["detail"], "REST mounts no such delete"
        still = await call_tool(
            scene, "read_aggregate", {"tenant": tenant_of(scene), "iri": scan.id}
        )
        assert AggregateRead.model_validate(still.structured_content).iri == scan.id, "it stays"
