"""A move by an agent needs ``modify`` in its ceiling, and ``annotate`` for a comment, on MCP and REST alike (mcp-surface D-5; TC-3.2-8 to TC-3.2-14, TC-3.2-16).

The core decides (``Transitions.transition`` through ``AccessPolicy.within_ceiling``, DD-1): the tests
prove that over the ``move_aggregate`` tool and over ``POST …/transitions`` with the agent's token.
"""

from pathlib import Path
from typing import Any

import pytest
from mcp.types import CallToolResult

from rdf_persistence import UnitOfWork
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from tests.scene import Scene
from tests.toy import dune, toy_mapper
from tests.toy_mcp import (
    EDITING,
    READ_ONLY,
    WRITES,
    call_tool,
    mcp_scene,
    mcp_toy,
    problem_of,
)
from tests.toy_service import ADA, TENANT_BODY, principal_of
from tests.unit.api.transition_scene import BOOK_TAG, library_with
from tests.unit.collaboration.move_helpers import move_arguments, read_of, reviewing, state_of

CHECKED = "Every MCP call is checked as REST checks it"
pytestmark = pytest.mark.spec("rp-mcp-surface", CHECKED, confidence="medium")


async def move(scene: Scene, iri: str, who: str = "rita", **extra: Any) -> CallToolResult:
    version = (await read_of(scene, iri)).version
    return await call_tool(
        scene, "move_aggregate", move_arguments(scene, iri, version, **extra), who
    )


async def test_an_assignee_moves_a_book_as_rest_moves_it() -> None:  # TC-3.2-8
    async with reviewing(EDITING) as (scene, iri):
        result = await move(scene, iri)
        assert not result.is_error, result
        read = AggregateRead.model_validate(result.structured_content)
        assert read.document["workflow_status"] == "review:accepted", "moved"
        assert await state_of(scene, iri) == "review:accepted", "REST sees the move"


async def test_a_reviewer_who_is_not_the_assignee_cannot_move_it() -> None:  # TC-3.2-9
    async with reviewing(EDITING) as (scene, iri):
        result = await move(scene, iri, who="mia")
        assert problem_of(result)["status"] == 403, "forbidden"
        assert await state_of(scene, iri) == "review:in_review", "nothing moved"


@pytest.mark.spec("rp-mcp-surface", CHECKED, "a move under a read-only ceiling")
async def test_an_agent_that_may_only_read_cannot_move() -> None:  # TC-3.2-12
    async with reviewing(READ_ONLY) as (scene, iri):
        result = await move(scene, iri)
        assert problem_of(result)["status"] == 403, "forbidden"
        assert await state_of(scene, iri) == "review:in_review", "nothing moved"


async def test_a_comment_needs_annotate_in_the_ceiling() -> None:  # TC-3.2-13
    async with reviewing(EDITING) as (scene, iri):
        result = await move(scene, iri, comment="looks fine")
        assert problem_of(result)["status"] == 403, "forbidden: the ceiling lacks annotate"
        assert await state_of(scene, iri) == "review:in_review", "nothing moved"


async def test_rest_refuses_the_move_the_same_way() -> None:  # TC-3.2-14
    # REST turns an ``act`` subject into a principal IRI: the policy must know that IRI, with `[read]`,
    # or the 403 would come from an unknown agent and prove nothing about the ceiling.
    rest_agent = "rest-agent"
    async with reviewing({**READ_ONLY, principal_of(rest_agent): [Action.READ]}) as (scene, iri):
        url = f"{scene.tenant}/books/{iri.rsplit('/', 1)[-1]}"
        version = (await scene.http.get(url, headers=scene.headers("rita"))).headers["etag"]
        token = scene.service.signer.issue(sub="rita", extra={"act": {"sub": rest_agent}})
        response = await scene.http.post(
            f"{url}/transitions",
            json={"target_state": "accepted"},
            headers={"Authorization": f"Bearer {token}", "If-Match": version},
        )
        assert response.status_code == 403, response.text
        assert await state_of(scene, iri) == "review:in_review", "nothing moved"


async def test_a_class_the_consumer_declined_is_not_moved_over_mcp() -> None:  # TC-3.2-11
    async with mcp_scene(EDITING, settings=WRITES, declined_moves=["Book"]) as scene:
        iri = scene.book_iri
        problem = problem_of(await move(scene, iri, who="ada", target_state="in_review"))
        assert problem["type"].endswith("problems/bad-query"), problem
        assert "by its own route" in problem["detail"], "the consumer moves it"
        assert await state_of(scene, iri) == "review:draft", "nothing moved"


async def test_a_class_the_service_writes_moves_under_its_workflow(
    tmp_path: Path,
) -> None:  # TC-3.2-16
    schema = library_with(tmp_path, (BOOK_TAG, f"{BOOK_TAG}      rp_writes: service\n"))
    toy = mcp_toy(EDITING, settings=WRITES, schema=schema)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = Scene(toy, http)
        made = await http.post("/libraries", json=TENANT_BODY, headers=scene.headers(ADA))
        assert made.status_code == 201, made.text
        scene.tenant, scene.tenant_iri = made.headers["location"], made.json()["id"]
        iri = str(toy.kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
        async with toy.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
            work = UnitOfWork(session, toy_mapper())
            work.add(dune(iri))
            await work.commit()
        result = await move(scene, iri, who="ada", target_state="in_review")
        assert not result.is_error, result
        read = AggregateRead.model_validate(result.structured_content)
        assert read.document["workflow_status"] == "review:in_review", "moved, as REST mounts it"
