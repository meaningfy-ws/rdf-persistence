"""Attacks on the MCP write, move and delete tools: the agent's ceiling and the caller's access (mcp-surface D-5, D-6, D-9; stage 3).

Each attack asks for what must stay refused and checks that nothing was written. Where REST mounts the
same verb, the same caller and ceiling are sent over both and must get the same answer (TC-3.2-14).
"""

import asyncio
import contextlib
import itertools
from typing import Any

import pytest
from mcp import MCPError
from rdflib import Dataset

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from tests.scene import Scene, ban_reading
from tests.toy_mcp import (
    DELETES,
    MCP_AGENT,
    MCP_SETTINGS,
    WRITES,
    add_book,
    call_tool,
    mcp_scene,
    mcp_session,
    problem_of,
    tenant_of,
    version_of,
)
from tests.toy_service import DUNE_BODY, RITA, TENANT_BODY, principal_of, store_scan
from tests.unit.collaboration.test_move_ceiling import (
    grant_reviewers,
    move_arguments,
    read_of,
    reviewing,
    state_of,
)

CHECKED = "Every MCP call is checked as REST checks it"
pytestmark = pytest.mark.spec("rp-mcp-surface", CHECKED, confidence="medium")

ALL = [Action.READ, Action.MODIFY, Action.ANNOTATE, Action.DELETE]
OTHER_AGENT = "https://example.org/agents/other"
RETITLED = {**DUNE_BODY, "label": "Retitled"}


async def stored_text(scene: Scene) -> str:
    """Every quad stored, as N-Quads: what a refused attack must not have added to."""
    store, text = scene.service.store, ""
    for database in await store.list_datasets():
        exported = await store.export_quads(database)
        text += exported if isinstance(exported, str) else exported.decode()
    return "\n".join(sorted(text.splitlines()))  # the export's order is not stable


async def etag_of(scene: Scene, url: str, who: str = "ada") -> str:
    return (await scene.http.get(url, headers=scene.headers(who))).headers["etag"]


REST_AGENT = (
    "mcp-agent"  # REST turns an ``act`` subject into a principal IRI, so it names the agent by that
)


def ceilings_of(actions: list[Action]) -> dict[str, list[Action]]:
    """The same ceiling for the MCP agent and for the agent a REST token's ``act`` names."""
    return {MCP_AGENT: actions, principal_of(REST_AGENT): actions}


def agent_headers(scene: Scene, who: str, etag: str | None = None) -> dict[str, str]:
    """REST's headers for ``who`` acting through the agent ``REST_AGENT``."""
    token = scene.service.signer.issue(sub=who, extra={"act": {"sub": REST_AGENT}})
    return {"Authorization": f"Bearer {token}", **({"If-Match": etag} if etag else {})}


async def other_tenant(scene: Scene, who: str = "omar") -> tuple[str, str, str]:
    """A tenant made by ``who`` with a book in it: its URL, id and the book's URL."""
    headers = scene.headers(who)
    made = await scene.http.post("/libraries", json=TENANT_BODY, headers=headers)
    assert made.status_code == 201, made.text
    url = made.headers["location"]
    book = await scene.http.post(f"{url}/books", json=DUNE_BODY, headers=headers)
    assert book.status_code == 201, book.text
    return url, made.json()["id"], book.headers["location"]


def arguments_of(tool: str, scene: Scene, iri: str, version: str) -> dict[str, Any]:
    base = {"tenant": tenant_of(scene), "iri": iri, "version": version}
    return {
        "replace_aggregate": {**base, "document": RETITLED},
        "delete_aggregate": base,
        "move_aggregate": {**base, "target_state": "in_review"},
    }[tool]


# -- the agent's ceiling ---------------------------------------------------------------------------


@pytest.mark.spec("rp-mcp-surface", CHECKED, "allowed to the user, not to the agent")
@pytest.mark.parametrize(
    "ceiling",
    [
        [Action.ANNOTATE],  # no read, no modify
        [Action.READ, Action.ANNOTATE, Action.DELETE],  # all but modify
        [],  # an agent listed with nothing
    ],
    ids=["annotate-only", "no-modify", "empty"],
)
@pytest.mark.parametrize("tool", ["create_aggregate", "replace_aggregate", "move_aggregate"])
async def test_a_ceiling_without_modify_writes_nothing_over_any_write_tool(
    tool: str, ceiling: list[Action]
) -> None:
    ceilings = {MCP_AGENT: ceiling, OTHER_AGENT: ALL}  # a rich neighbour must not lend its ceiling
    async with mcp_scene(ceilings, settings=WRITES) as scene:
        before = await stored_text(scene)
        if tool == "create_aggregate":
            args = {"tenant": tenant_of(scene), "class_name": "Book", "document": DUNE_BODY}
        else:
            args = arguments_of(tool, scene, scene.book_iri, "any")
        result = await call_tool(scene, tool, args)
        assert problem_of(result)["status"] in (403, 404), "refused, never written"
        assert await stored_text(scene) == before, "nothing stored, no activity either"


@pytest.mark.parametrize(
    ("ceiling", "refused"),
    [([Action.READ, Action.MODIFY], True), ([Action.READ, Action.DELETE], False)],
    ids=["modify-only", "delete"],
)
async def test_the_delete_tool_needs_delete_in_the_ceiling(
    ceiling: list[Action], refused: bool
) -> None:
    async with mcp_scene({MCP_AGENT: ceiling}, settings=DELETES) as scene:
        version = await version_of(scene, scene.book_iri)
        result = await call_tool(
            scene,
            "delete_aggregate",
            arguments_of("delete_aggregate", scene, scene.book_iri, version),
        )
        assert result.is_error == refused, result
        gone = (await scene.http.get(scene.book, headers=scene.headers("ada"))).status_code == 404
        assert gone != refused, "the book is gone only when the ceiling allows"


def subsets() -> list[tuple[Action, ...]]:
    actions = (Action.READ, Action.MODIFY, Action.DELETE)
    return [c for n in range(len(actions) + 1) for c in itertools.combinations(actions, n)]


@pytest.mark.parametrize("who", ["ada", RITA])
@pytest.mark.parametrize("ceiling", subsets(), ids=lambda c: "+".join(a.value for a in c) or "none")
async def test_rest_and_mcp_decide_the_same_for_the_same_caller(
    ceiling: tuple[Action, ...], who: str
) -> None:  # TC-3.2-14, over every ceiling of read, modify, delete
    async with mcp_scene(ceilings_of(list(ceiling)), settings=DELETES) as scene:
        second = await add_book(scene, "second", "rita", in_review=False)
        second_url = f"{scene.tenant}/books/{second.rsplit('/', 1)[-1]}"
        mcp_version = await version_of_or(scene, who)
        mcp_replace = await call_tool(
            scene,
            "replace_aggregate",
            arguments_of("replace_aggregate", scene, scene.book_iri, mcp_version),
            who,
        )
        rest_replace = await scene.http.put(
            second_url,
            json=RETITLED,
            headers=agent_headers(scene, who, await etag_of(scene, second_url)),
        )
        assert (not mcp_replace.is_error) == (rest_replace.status_code == 200), (
            f"replace: MCP {mcp_replace.is_error}, REST {rest_replace.status_code} {rest_replace.text}"
        )
        mcp_delete = await call_tool(
            scene,
            "delete_aggregate",
            arguments_of(
                "delete_aggregate", scene, scene.book_iri, await version_of_or(scene, who)
            ),
            who,
        )
        rest_delete = await scene.http.delete(
            second_url, headers=agent_headers(scene, who, await etag_of(scene, second_url))
        )
        assert (not mcp_delete.is_error) == (rest_delete.status_code in (200, 204)), (
            f"delete: MCP {mcp_delete.is_error}, REST {rest_delete.status_code}"
        )


async def version_of_or(scene: Scene, who: str) -> str:
    """The book's version as ``who`` reads it, or a stale one when ``who`` may not read."""
    read = await call_tool(
        scene, "read_aggregate", {"tenant": tenant_of(scene), "iri": scene.book_iri}, who
    )
    if read.is_error:
        return "stale"
    return AggregateRead.model_validate(read.structured_content).version


async def test_deletes_on_with_writes_off_list_the_delete_tool_alone_and_still_check_it() -> None:
    settings = MCP_SETTINGS.model_copy(update={"allow_deletes": True})  # allow_writes stays off
    async with mcp_scene({MCP_AGENT: [Action.READ, Action.MODIFY]}, settings=settings) as scene:
        service = scene.service
        async with mcp_session(service, service.mcp_bearer("ada")) as session:
            listed = {tool.name for tool in (await session.list_tools()).tools}
            assert "delete_aggregate" in listed, "the two switches are independent (how-to)"
            assert not listed & {"create_aggregate", "replace_aggregate", "move_aggregate"}
        version = await version_of(scene, scene.book_iri)
        args = arguments_of("delete_aggregate", scene, scene.book_iri, version)
        assert problem_of(await call_tool(scene, "delete_aggregate", args))["status"] == 403
        assert (await scene.http.get(scene.book, headers=scene.headers("ada"))).status_code == 200


@pytest.mark.parametrize("act", [OTHER_AGENT, None], ids=["token-names-unknown-agent", "no-act"])
async def test_a_token_naming_an_agent_the_policy_lacks_may_not_write(act: str | None) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=WRITES) as scene:
        service = scene.service
        version = await version_of(scene, scene.book_iri)
        args = arguments_of("replace_aggregate", scene, scene.book_iri, version)
        async with mcp_session(service, service.mcp_bearer("ada", act)) as session:
            result = await session.call_tool("replace_aggregate", args)
        assert result.is_error == (act is not None), (
            "an unnamed agent writes nothing; none: the default's"
        )


async def test_the_service_refuses_to_start_when_its_mcp_agent_has_no_ceiling() -> None:
    with pytest.raises(ValueError, match="no ceiling"):
        async with mcp_scene({OTHER_AGENT: ALL}, settings=WRITES):
            pass  # pragma: no cover


# -- the caller's access ---------------------------------------------------------------------------


@pytest.mark.parametrize("tool", ["replace_aggregate", "delete_aggregate", "move_aggregate"])
async def test_a_generous_ceiling_does_not_lift_a_readers_own_access(tool: str) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=DELETES) as scene:
        version = await version_of(scene, scene.book_iri)
        before = await stored_text(scene)
        result = await call_tool(
            scene, tool, arguments_of(tool, scene, scene.book_iri, version), RITA
        )
        assert problem_of(result)["status"] == 403, "rita reads, the agent cannot give her more"
        assert await stored_text(scene) == before, "nothing written"


@pytest.mark.parametrize("tool", ["replace_aggregate", "delete_aggregate", "move_aggregate"])
@pytest.mark.parametrize("through", ["own-tenant-argument", "their-tenant-argument"])
async def test_an_iri_of_another_tenant_is_neither_written_nor_deleted_nor_moved(
    tool: str, through: str
) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=DELETES) as scene:
        url, tenant_iri, book_url = await other_tenant(scene)
        theirs = (await scene.http.get(book_url, headers=scene.headers("omar"))).json()["id"]
        version = await etag_of(scene, book_url, "omar")
        arguments = arguments_of(tool, scene, theirs, version)
        if through == "their-tenant-argument":
            arguments["tenant"] = tenant_iri.rsplit("/", 1)[-1]
        before = await stored_text(scene)
        result = await call_tool(scene, tool, arguments)  # ada has no grant in their tenant
        assert problem_of(result)["status"] in (403, 404), "refused"
        assert await stored_text(scene) == before, "their data and ours untouched"
        assert await etag_of(scene, book_url, "omar") == version, "their book is at its version"


@pytest.mark.parametrize("tenant_is", ["theirs", "unknown"])
async def test_create_in_a_tenant_the_caller_has_no_access_to_writes_nothing(
    tenant_is: str,
) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=WRITES) as scene:
        _, tenant_iri, _ = await other_tenant(scene)
        tenant = tenant_iri.rsplit("/", 1)[-1] if tenant_is == "theirs" else "no-such-tenant"
        before = await stored_text(scene)
        args = {"tenant": tenant, "class_name": "Book", "document": DUNE_BODY}
        assert problem_of(await call_tool(scene, "create_aggregate", args))["status"] in (403, 404)
        assert await stored_text(scene) == before, "nothing created in their tenant"


async def test_a_move_of_a_book_the_caller_cannot_read_is_refused_and_moves_nothing() -> None:
    async with reviewing({MCP_AGENT: ALL}) as (scene, iri):
        await ban_reading(scene, iri)
        version = (await read_of_as(scene, iri, "rita")).version
        result = await call_tool(
            scene, "move_aggregate", move_arguments(scene, iri, version), "ada"
        )
        assert problem_of(result)["status"] in (403, 404), "ada may not read it, so not move it"
        assert await state_of_as(scene, iri, "rita") == "review:in_review", "nothing moved"


async def read_of_as(scene: Scene, iri: str, who: str) -> AggregateRead:
    read = await call_tool(scene, "read_aggregate", {"tenant": tenant_of(scene), "iri": iri}, who)
    return AggregateRead.model_validate(read.structured_content)


async def state_of_as(scene: Scene, iri: str, who: str) -> str:
    return (await read_of_as(scene, iri, who)).document["workflow_status"]


# -- the assignee check ----------------------------------------------------------------------------


@pytest.mark.parametrize("target", ["nonsense", "review:accepted", "in_review", "draft"], ids=str)
async def test_a_move_to_a_state_no_edge_leads_to_matches_rest_and_moves_nothing_extra(
    target: str,
) -> None:
    async with reviewing(ceilings_of(ALL)) as (scene, iri):
        version = (await read_of(scene, iri)).version
        arguments = {**move_arguments(scene, iri, version), "target_state": target}
        mcp = await call_tool(scene, "move_aggregate", arguments, "mia")  # not the assignee
        url = f"{scene.tenant}/books/{iri.rsplit('/', 1)[-1]}"
        rest = await scene.http.post(
            f"{url}/transitions",
            json={"target_state": target},
            headers=agent_headers(scene, "mia", await etag_of(scene, url)),
        )
        assert mcp.is_error, "mia is not the assignee: no move over MCP"
        assert rest.status_code >= 400, "nor over REST"
        assert await state_of(scene, iri) == "review:in_review", "the book did not move"


async def test_a_replace_cannot_move_a_book_past_its_workflow_edge() -> None:
    async with reviewing({MCP_AGENT: ALL}) as (scene, iri):
        version = (await read_of(scene, iri)).version
        forged = {**RETITLED, "workflow_status": "review:accepted"}
        arguments = {**arguments_of("replace_aggregate", scene, iri, version), "document": forged}
        await call_tool(
            scene, "replace_aggregate", arguments, "ada"
        )  # refused or the field ignored
        assert await state_of(scene, iri) == "review:in_review", "state moves by an edge only"


async def test_a_replace_cannot_hand_the_assignment_to_its_caller() -> None:
    async with reviewing({MCP_AGENT: ALL}) as (scene, iri):
        version = (await read_of(scene, iri)).version
        body = {**RETITLED, "assigned_to": [principal_of("mia")]}
        await call_tool(
            scene,
            "replace_aggregate",
            {**arguments_of("replace_aggregate", scene, iri, version), "document": body},
            "ada",
        )
        moved = await call_tool(
            scene,
            "move_aggregate",
            move_arguments(scene, iri, (await read_of(scene, iri)).version),
            "mia",
        )
        assert moved.is_error, "mia was never made an assignee through a replace"
        assert await state_of(scene, iri) == "review:in_review", "nothing moved"


# -- versions --------------------------------------------------------------------------------------


@pytest.mark.parametrize("tool", ["replace_aggregate", "delete_aggregate", "move_aggregate"])
async def test_the_version_of_another_aggregate_is_a_conflict(tool: str) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=DELETES) as scene:
        await grant_reviewers(scene)
        iri = await add_book(scene, "b2", "rita", in_review=True)
        mine = await version_of(scene, scene.book_iri)
        before = await stored_text(scene)
        args = arguments_of(tool, scene, iri, mine)
        result = await call_tool(scene, tool, args, "ada")
        assert problem_of(result)["type"].endswith("problems/conflict"), "a conflict"
        assert await stored_text(scene) == before, "nothing written"


async def test_two_replaces_at_one_version_let_exactly_one_win() -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=WRITES) as scene:
        version = await version_of(scene, scene.book_iri)
        args = arguments_of("replace_aggregate", scene, scene.book_iri, version)
        results = await asyncio.gather(
            *(
                call_tool(
                    scene, "replace_aggregate", {**args, "document": {**RETITLED, "label": n}}
                )
                for n in ("first", "second")
            )
        )
        assert sorted(r.is_error for r in results) == [False, True], "one wins, one conflicts"
        assert sum("serviceAgent" in line for line in (await stored_text(scene)).splitlines()) == 1


# -- the body --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "extra",
    [{"unknown_slot": "x"}, {"@id": "https://evil.example/book/1"}, {"id": "urn:other:1"}],
    ids=["unknown-slot", "at-id", "other-id"],
)
async def test_a_body_with_a_foreign_key_or_a_changed_id_matches_rest(extra: dict) -> None:
    async with mcp_scene(ceilings_of(ALL), settings=WRITES) as scene:
        second = await add_book(scene, "second", "rita", in_review=False)
        second_url = f"{scene.tenant}/books/{second.rsplit('/', 1)[-1]}"
        rest = await scene.http.put(
            second_url,
            json={**RETITLED, **extra},
            headers=agent_headers(scene, "ada", await etag_of(scene, second_url)),
        )
        version = await version_of(scene, scene.book_iri)
        args = arguments_of("replace_aggregate", scene, scene.book_iri, version)
        mcp = await call_tool(
            scene, "replace_aggregate", {**args, "document": {**RETITLED, **extra}}
        )
        assert mcp.is_error == (rest.status_code >= 400), f"MCP {mcp}, REST {rest.status_code}"
        stored = await stored_text(scene)
        assert "evil.example" not in stored, "no foreign @id stored"
        assert "urn:other:1" not in stored, "no foreign id stored"
        assert (await scene.http.get(scene.book, headers=scene.headers("ada"))).status_code == 200


@pytest.mark.parametrize("key", ["principal", "agent", "caller", "tenant_iri"])
async def test_a_forged_principal_in_the_arguments_is_refused_or_ignored(key: str) -> None:
    forged = "https://example.org/people/mallory"
    async with mcp_scene({MCP_AGENT: ALL}, settings=WRITES) as scene:
        version = await version_of(scene, scene.book_iri)
        args = {**arguments_of("replace_aggregate", scene, scene.book_iri, version), key: forged}
        with contextlib.suppress(MCPError):  # an unknown argument may be refused as invalid params
            await call_tool(scene, "replace_aggregate", args)
        assert forged not in await stored_text(scene), "the activity never names a forged caller"


# -- the classes the service writes ----------------------------------------------------------------


@pytest.mark.parametrize(
    "class_name", ["Library", "Activity", "PostComment", "Grant", "book", "Book "]
)
async def test_create_names_only_a_served_aggregate_class(class_name: str) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=WRITES) as scene:
        before = await stored_text(scene)
        args = {"tenant": tenant_of(scene), "class_name": class_name, "document": DUNE_BODY}
        result = await call_tool(scene, "create_aggregate", args)
        assert problem_of(result)["type"].endswith("problems/bad-query"), class_name
        assert await stored_text(scene) == before, "nothing created"


@pytest.mark.parametrize("tool", ["replace_aggregate", "delete_aggregate", "move_aggregate"])
@pytest.mark.parametrize("target", ["tenant-root", "an-activity"])
async def test_the_tenant_root_and_an_activity_are_no_aggregates_to_write(
    tool: str, target: str
) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=DELETES) as scene:
        if target == "tenant-root":
            iri = scene.tenant_iri
        else:
            iri = next(
                s
                for s, _, o, _ in _quads(await stored_text(scene))
                if str(o).endswith("#Activity") or str(o).endswith("/Activity")
            )
        before = await stored_text(scene)
        result = await call_tool(scene, tool, arguments_of(tool, scene, str(iri), "any"))
        assert result.is_error, "refused"
        assert await stored_text(scene) == before, "the root and the history stay"
        assert (await scene.http.get(scene.tenant, headers=scene.headers("ada"))).status_code == 200


def _quads(text: str):
    data = Dataset()
    data.parse(data=text, format="nquads")
    return data.quads((None, None, None, None))


@pytest.mark.parametrize("tool", ["replace_aggregate", "delete_aggregate"])
async def test_a_stored_file_is_untouched_by_the_write_tools_with_the_right_version(
    tool: str,
) -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=DELETES) as scene:
        scan = await store_scan(scene.service.kit, scene.tenant_iri, principal_of("ada"))
        version = await version_of(scene, scan.id)
        before = await stored_text(scene)
        result = await call_tool(scene, tool, arguments_of(tool, scene, scan.id, version))
        assert problem_of(result)["type"].endswith("problems/bad-query"), (
            "a right version helps not"
        )
        assert await stored_text(scene) == before, "the file stays"


# -- the in-use refusal ----------------------------------------------------------------------------


async def test_the_in_use_refusal_names_neither_the_hidden_referrer_nor_its_title() -> None:
    async with mcp_scene({MCP_AGENT: ALL}, settings=DELETES) as scene:
        headers = scene.headers("ada")
        author = await scene.http.post(
            f"{scene.tenant}/authors",
            json={"label": "Herbert", "description": "An author."},
            headers=headers,
        )
        author_iri = author.json()["id"]
        hidden = await scene.http.post(
            f"{scene.tenant}/books",
            json={**DUNE_BODY, "label": "Secret Title", "written_by": author_iri},
            headers=headers,
        )
        await ban_reading(scene, hidden.json()["id"])
        version = await version_of(scene, author_iri)
        result = await call_tool(
            scene, "delete_aggregate", arguments_of("delete_aggregate", scene, author_iri, version)
        )
        problem = problem_of(result)
        assert problem["type"].endswith("problems/in-use"), problem
        leaked = str(problem) + str(result.content)
        assert "Secret Title" not in leaked, "the hidden referrer's title is not leaked"
        assert hidden.json()["id"].rsplit("/", 1)[-1] not in leaked, "nor its id"
