"""Attacks on ``rpTransitions``, the first root field that checks its own access (graphql-rest-coverage 2.6; INV-1, INV-7).

Each asks the HTTP API and GraphQL the same thing: what one refuses or hides, the other does too.
"""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.schema.services import vocabulary as v
from tests.scene import Scene, ban_reading
from tests.toy_service import ADA, DUNE_BODY, OMAR, RITA, principal_of, store_scan
from tests.unit.api.graphql_attacks import HOSTILE, one_book_caller, second_tenant, stored_text
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem, version_of
from tests.unit.api.transition_scene import (
    BOOK_TAG,
    ISSUE,
    MAGAZINE_TAG,
    SPECIAL_ISSUE_TAG,
    library_with,
    move,
)

HANGS = "GraphQL reads what hangs on an aggregate"
WITHOUT_RIGHT = pytest.mark.spec("rp-graphql-surface", HANGS, "a caller without the right")
NO_SUCH_LIST = pytest.mark.spec(
    "rp-graphql-surface", HANGS, "an aggregate the HTTP API has no such list for"
)
MOVE = "id from_state_iri to_state_iri transition_comment"
MOVES = (
    "query($id: ID!, $limit: Int, $offset: Int) { rpTransitions(id: $id, limit: $limit,"
    f" offset: $offset) {{ total limit offset transitions {{ {MOVE} }} }} }}"
)


async def by_rest(scene: Scene, iri: str, who: str = ADA, **paging: int) -> httpx.Response:
    """REST's moves at the address of ``iri``'s id under the scene's tenant."""
    url = f"{scene.tenant}/books/{iri.rsplit('/', 1)[1]}/transitions"
    return await scene.http.get(url, params=paging, headers=scene.headers(who))


async def by_graphql(scene: Scene, iri: str, who: str = ADA, **paging: int) -> dict[str, Any]:
    return await post(scene, MOVES, headers=scene.headers(who), id=iri, **paging)


def slug_of(answer: dict[str, Any]) -> str:
    """The slug of the one refusal, the field being null."""
    assert answer["data"] == {"rpTransitions": None}, answer
    ((path, slug),) = problems(answer)
    assert path == ["rpTransitions"], "the refusal is on the field"
    return slug


def said_of(answer: dict[str, Any], iri: str) -> str:
    """What the refusal says, but for the id that was asked."""
    return str(answer["errors"][0]["extensions"]["problem"]).replace(iri, "<id>")


async def in_review(scene: Scene) -> str:
    """Send the scene's book to review; its new version."""
    moved = await move(scene, ADA, {"target_state": "in_review"}, scene.book_etag)
    assert moved.status_code == 200, moved.text
    return moved.headers["etag"].strip('"')


def on_moves_read(
    scene: Scene, monkeypatch: pytest.MonkeyPatch, before: Callable[[int], Awaitable[None]]
) -> list[str]:
    """Await ``before`` with the number of each read of recorded moves; the reads made, as they come."""
    query, seen = scene.service.store.query, []

    async def watched(dataset: str, sparql: str) -> Any:
        if str(v.TRANSITION) in sparql:
            seen.append(sparql)
            await before(len(seen))
        return await query(dataset, sparql)

    monkeypatch.setattr(scene.service.store, "query", watched)
    return seen


# -- 1, 9: ids the caller may not read, of another tenant, of nothing, and of a deleted book -------


@WITHOUT_RIGHT
async def test_a_refused_id_says_what_rest_says_and_no_more() -> None:
    async with library() as scene:
        theirs = (await second_tenant(scene, OMAR))["book"]
        own = await one_book_caller(scene)
        gone = await made(scene, "books", DUNE_BODY)
        moved = await move(
            scene,
            ADA,
            {"target_state": "in_review"},
            f'"{await version_of(scene, "books", gone)}"',
            f"{scene.tenant}/books/{gone.rsplit('/', 1)[1]}",
        )
        deleted = await scene.http.delete(
            f"{scene.tenant}/books/{gone.rsplit('/', 1)[1]}",
            headers=scene.headers(ADA, **{"If-Match": moved.headers["etag"]}),
        )
        assert deleted.status_code == 204, deleted.text
        missing = f"{scene.book_iri.rsplit('/', 1)[0]}/00000000-0000-4000-8000-000000000001"
        nowhere = f"{theirs.rsplit('/', 1)[0]}/00000000-0000-4000-8000-000000000001"
        assert "errors" not in await by_graphql(scene, own, "mia"), "mia reads her one book"

        said: dict[tuple[str, str], str] = {}
        for who in (ADA, "mia"):
            for iri in (missing, gone, theirs, nowhere, scene.book_iri):
                if (who, iri) == (ADA, scene.book_iri):
                    await ban_reading(scene, iri)
                refused = await by_rest(scene, iri, who)
                assert refused.status_code >= 400, f"the premise: {who} {iri} {refused.text}"
                answer = await by_graphql(scene, iri, who)
                assert slug_of(answer) == refused.json()["type"].rsplit("/", 1)[1], f"{who} {iri}"
                said[who, iri] = said_of(answer, iri)
        assert said[ADA, gone] == said[ADA, missing], "a deleted book is not told from none"
        assert said[ADA, theirs] == said[ADA, nowhere], "nor is another tenant's book"
        assert said["mia", scene.book_iri] == said["mia", missing], "nor one she may not read"


# -- 2: ids of what has no moves -------------------------------------------------------------------


@NO_SUCH_LIST
async def test_an_id_that_names_no_moved_aggregate_is_not_found() -> None:
    async with library() as scene:
        await in_review(scene)
        ((record, *_),) = [
            m.values()
            for m in (await by_graphql(scene, scene.book_iri))["data"]["rpTransitions"][
                "transitions"
            ]
        ]
        scan = await store_scan(scene.service.kit, scene.tenant_iri, principal_of(ADA))
        chapter = (await scene.http.get(scene.book, headers=scene.headers(ADA))).json()["chapters"]
        ids = {
            "a class that is not served": scan.id,
            "a move": record,
            "the tenant": scene.tenant_iri,
            "a part": chapter[0]["id"],
            "the graph": f"{scene.book_iri}/graph",
            "hostile below a book": f"{scene.book_iri}> }} DROP ALL",
            **{f"hostile {text!r}": text for text in HOSTILE},
        }
        before = await stored_text(scene)
        for what, iri in ids.items():
            assert slug_of(await by_graphql(scene, iri)) == "not-found", what
        assert await stored_text(scene) == before, "nothing is run"


@NO_SUCH_LIST
async def test_a_class_below_a_served_one_has_moves_as_rest_mounts_them(tmp_path: Path) -> None:
    for tag, there in ((SPECIAL_ISSUE_TAG, False), (MAGAZINE_TAG, True)):
        schema = library_with(tmp_path / str(there), (tag, f"{tag}      workflow: review\n"))
        async with library(toy_args={"schema": schema}) as scene:
            issue = await made(scene, "magazines", ISSUE)
            url = f"{scene.tenant}/magazines/{issue.rsplit('/', 1)[1]}/transitions"
            rest = await scene.http.get(url, headers=scene.headers(ADA))
            assert (rest.status_code == 200) is there, f"the premise: {rest.text}"
            answer = await by_graphql(scene, issue)
            if there:
                assert answer["data"]["rpTransitions"] == rest.json(), "REST's page"
            else:
                assert slug_of(answer) == "not-found", "no route, no moves"


# -- 3: paging -------------------------------------------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_every_limit_and_offset_is_answered_as_over_rest() -> None:
    async with library() as scene:
        await in_review(scene)
        pages: list[dict[str, int]] = [
            *({"limit": n} for n in (-1, 0, 1, 200, 201)),
            *({"offset": n} for n in (-1, 0, 1, 2**31 - 1)),
        ]
        for paging in pages:
            rest = await by_rest(scene, scene.book_iri, **paging)
            answer = await by_graphql(scene, scene.book_iri, **paging)
            if rest.status_code == 200:
                page = rest.json()
                kept = [{k: m.get(k) for k in MOVE.split()} for m in page["transitions"]]
                assert answer == {"data": {"rpTransitions": {**page, "transitions": kept}}}, paging
            else:
                assert slug_of(answer) == "bad-query", paging
                same_problem(answer, rest)


# -- 4: the budget ---------------------------------------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", HANGS, "ten lists in one request")
async def test_ten_lists_of_moves_read_no_more_than_the_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def nothing(_: int) -> None: ...

    async with library(max_aggregates=3) as scene:
        store = scene.service.store
        moves = on_moves_read(scene, monkeypatch, nothing)
        sent = []
        for count in (3, 10):
            fields = " ".join(f"f{n}: rpTransitions(id: $id) {{ total }}" for n in range(count))
            before = len(store.sent("query"))
            answer = await post(scene, f"query($id: ID!) {{ {fields} }}", id=scene.book_iri)
            sent.append(len(store.sent("query")) - before)
        assert [k for k, page in answer["data"].items() if page] == ["f0", "f1", "f2"], answer
        over = [str(e) for e in answer["errors"] if "more than 3 aggregates" in str(e)]
        assert len(over) == len(answer["errors"]) == 7, f"the budget refuses the rest: {answer}"
        assert len(moves) == 6, "three reads of moves in each request"
        assert sent[0] == sent[1], "a refused field asks the store nothing, not even the access"


# -- 5: the right to read is lost ------------------------------------------------------------------


@WITHOUT_RIGHT
async def test_a_right_lost_between_two_fields_closes_the_second(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def ban_at_the_first(number: int) -> None:
        if number == 1:
            await ban_reading(scene, scene.book_iri)

    async with library() as scene:
        moves = on_moves_read(scene, monkeypatch, ban_at_the_first)
        two = "query($id: ID!) { a: rpTransitions(id: $id) { total } b: rpTransitions(id: $id) { total } }"
        answer = await post(scene, two, id=scene.book_iri)
        assert answer["data"] == {"a": {"total": 0}, "b": None}, "each field checks for itself"
        assert problems(answer) == [(["b"], "forbidden")], answer
        after = await by_graphql(scene, scene.book_iri)
        same_problem(after, await by_rest(scene, scene.book_iri))
        assert len(moves) == 1, "no moves are read once the right is lost"


# -- 6: the store fails ----------------------------------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", HANGS)
async def test_a_store_failure_in_the_moves_is_rest_s_problem_and_leaves_the_other_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failures = [StoreUnavailable("secret"), RuntimeError("secret")]

    async def fail(_: int) -> None:
        raise failures[0]

    async with library() as scene:
        on_moves_read(scene, monkeypatch, fail)
        beside = "query($id: ID!) { rpTransitions(id: $id) { total } book(id: $id) { label } }"
        while failures:
            answer = await post(scene, beside, id=scene.book_iri)
            assert answer["data"] == {"rpTransitions": None, "book": {"label": "Dune"}}, answer
            assert "secret" not in str(answer), "never the cause's text"
            same_problem(answer, await by_rest(scene, scene.book_iri))
            failures.pop(0)


# -- 7: other documents ----------------------------------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", HANGS)
async def test_only_a_query_reads_moves_and_only_where_it_selects_them() -> None:
    async with library(max_aggregates=1) as scene:
        version = await in_review(scene)
        left_out = (
            "query($id: ID!) { a: rpTransitions(id: $id) @include(if: false) { total }"
            " b: rpTransitions(id: $id) @skip(if: true) { total } ...F }"
            " fragment F on Query { c: rpTransitions(id: $id) { total } }"
        )
        answer = await post(scene, left_out, id=scene.book_iri)
        assert answer == {"data": {"c": {"total": 1}}}, "a field left out counts nothing"

        before = await stored_text(scene)
        moving = 'moveBook(id: $id, version: $v, to: "draft", comment: "c") { id }'
        for kind, beside in (("mutation", moving), ("subscription", "activities { id }")):
            given = "($id: ID!, $v: String!)" if kind == "mutation" else "($id: ID!)"
            document = f"{kind}{given} {{ {beside} rpTransitions(id: $id) {{ total }} }}"
            refused = await post(scene, document, id=scene.book_iri, v=version)
            assert refused.get("data") is None, f"no {kind} reads moves: {refused}"
            assert "rpTransitions" in str(refused["errors"]), f"for that field: {refused}"
        assert await stored_text(scene) == before, "and the move beside it is not made"


# -- 8: no workflow --------------------------------------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", HANGS)
async def test_a_service_without_a_workflow_does_not_name_the_moves(tmp_path: Path) -> None:
    unmoved = library_with(tmp_path, (BOOK_TAG, BOOK_TAG.replace("      workflow: review\n", "")))
    typo = '{ rpTransition(id: "x") { total } }'
    async with library() as scene:
        assert "rpTransitions" in str(await post(scene, typo)), "the premise: it is suggested"
    async with library(toy_args={"schema": unmoved}) as scene:
        refused = await post(scene, typo)
        assert refused["errors"], "no such field"
        assert "rpTransitions" not in str(refused), "nor a hint of one"
        assert (await by_rest(scene, scene.book_iri)).status_code == 404, "as REST has no route"


# -- 10: a move's comment the caller may not read --------------------------------------------------


@pytest.mark.spec("rp-graphql-surface", HANGS, "a comment for another role")
async def test_a_move_shows_each_caller_what_rest_shows_of_it() -> None:
    async with library() as scene:
        version = await in_review(scene)
        back = {"target_state": "draft", "comment": "chapter 3 is missing"}
        assert (await move(scene, ADA, back, f'"{version}"')).status_code == 200
        comment = (await by_rest(scene, scene.book_iri)).json()["transitions"][1][
            "transition_comment"
        ]
        await ban_reading(scene, comment)
        for who in (ADA, RITA):
            page = (await by_rest(scene, scene.book_iri, who)).json()
            answer = await by_graphql(scene, scene.book_iri, who)
            shown = [{k: m.get(k) for k in MOVE.split()} for m in page["transitions"]]
            assert answer["data"]["rpTransitions"]["transitions"] == shown, f"{who} sees REST's"
            assert "chapter 3" not in str(answer), "a move never holds the comment's text"
