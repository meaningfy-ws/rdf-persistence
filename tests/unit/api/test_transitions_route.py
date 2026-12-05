"""The router lists the moves of an aggregate under a workflow (toy-service-without-workarounds, D-6, DEC-9, DEC-10)."""

import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import TransitionPage
from rdf_persistence.core.domain.media import PROBLEM_JSON
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of
from tests.toy_service import assert_problem, body_of, nesting_shelf, principal_of
from tests.unit.api.transition_scene import move

pytestmark = pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves")


async def history(scene: Scene, query: str = "", who: str = "ada", url: str | None = None):
    """``GET …/transitions`` of the scene's book (or ``url``) as ``who``."""
    return await scene.http.get(
        f"{url or scene.book}/transitions?{query}", headers=scene.headers(who)
    )


async def moved_twice(scene: Scene, comment: str | None = None) -> None:
    """ada moves the book to ``in_review``, then rita back to ``draft`` (with ``comment``) or on to ``accepted``."""
    first = await move(scene, "ada", {"target_state": "in_review"}, scene.book_etag)
    assert first.status_code == 200, first.text
    second = (
        {"target_state": "draft", "comment": comment} if comment else {"target_state": "accepted"}
    )
    last = await move(scene, "rita", second, first.headers["etag"])
    assert last.status_code == 200, last.text


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves", "the moves of a book")
async def test_two_moves_are_listed_oldest_first_with_their_states_and_agents(
    reviewed: Scene,
) -> None:  # T7
    await moved_twice(reviewed)
    response = await history(reviewed, who="rita")  # a reader, who holds the review edges
    assert response.status_code == 200, response.text
    page = TransitionPage.model_validate(response.json())
    assert [(m.from_state_iri or "").rsplit("/", 1)[-1] for m in page.transitions] == [
        "draft",
        "in_review",
    ], "the states left, oldest first"
    assert [m.to_state_iri.rsplit("/", 1)[-1] for m in page.transitions] == [
        "in_review",
        "accepted",
    ], "the states entered, oldest first"
    assert [m.was_associated_with for m in page.transitions] == [
        [principal_of("ada")],
        [principal_of("rita")],
    ], "the agents"
    assert (page.total, page.limit, page.offset) == (2, 50, 0), "the paging"


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves", "a page of the moves")
async def test_a_page_of_the_history_keeps_the_whole_total(reviewed: Scene) -> None:  # T7
    await moved_twice(reviewed)
    page = TransitionPage.model_validate((await history(reviewed, "limit=1&offset=1")).json())
    assert [m.to_state_iri.rsplit("/", 1)[-1] for m in page.transitions] == ["accepted"], (
        "the second move only"
    )
    assert (page.total, page.limit, page.offset) == (2, 1, 1), "the total counts both"


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves", "a book never moved")
async def test_a_book_never_moved_has_an_empty_history(reviewed: Scene) -> None:  # T7
    response = await history(reviewed)
    assert response.status_code == 200, response.text
    page = TransitionPage.model_validate(response.json())
    assert (page.transitions, page.total) == ([], 0), "an empty page"


async def test_a_move_with_a_comment_names_its_comment(reviewed: Scene) -> None:  # T7
    await moved_twice(reviewed, comment="chapter 3 is missing")
    page = TransitionPage.model_validate((await history(reviewed)).json())
    assert page.transitions[0].transition_comment is None, "the first move has no comment"
    tenant_id = reviewed.tenant.rsplit("/", 1)[1]
    authorised = await reviewed.service.kit.require(
        reviewed.headers("ada")["Authorization"], tenant_id, Action.READ
    )
    async with reviewed.service.kit.collaboration(authorised) as collaboration:
        thread = await collaboration.thread(reviewed.book_iri)
    assert [page.transitions[1].transition_comment] == [c.id for c in thread], (
        "the second move names the IRI of the comment it posted"
    )


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves", "a sort is refused")
@pytest.mark.parametrize(
    "query",
    [
        pytest.param("sort=label", id="sort"),
        pytest.param("to_state=accepted", id="a-filter"),
        pytest.param("limit=0", id="limit-too-small"),
        pytest.param("limit=201", id="limit-too-large"),
    ],
)
async def test_a_query_other_than_limit_and_offset_in_range_is_refused(
    reviewed: Scene, query: str
) -> None:  # T7
    assert_problem(await history(reviewed, query), 400, "bad-query")


async def test_a_caller_who_sees_nothing_is_told_not_found(reviewed: Scene) -> None:  # T7
    assert_problem(await history(reviewed, who="omar"), 404, "not-found")


async def test_an_iri_of_another_class_is_not_found(flat_reviewed: Scene) -> None:  # T7
    made = await flat_reviewed.http.post(
        f"{flat_reviewed.tenant}/shelves",
        json=body_of(nesting_shelf("Poetry")),
        headers=flat_reviewed.headers("ada"),
    )
    shelf_as_book = made.headers["location"].replace("/shelves/", "/books/")
    asked = f"{flat_reviewed.tenant_iri}/{shelf_as_book.rsplit('/', 1)[1]}"
    assert asked == made.json()["id"], "the book route asks the IRI of the shelf"
    assert_problem(await history(flat_reviewed, url=shelf_as_book), 404, "not-found")


@pytest.mark.spec("rp-service-api", "The router serves an aggregate's moves", "a deleted book")
async def test_a_deleted_book_has_no_history_route_answer(reviewed: Scene) -> None:  # T7
    await moved_twice(reviewed)
    current = await reviewed.http.get(reviewed.book, headers=reviewed.headers("ada"))
    deleted = await reviewed.http.delete(
        reviewed.book, headers=reviewed.headers("ada", **{"If-Match": current.headers["etag"]})
    )
    assert deleted.status_code == 204, deleted.text
    assert_problem(await history(reviewed), 404, "not-found")


async def test_a_caller_with_read_and_no_role_reads_the_history(reviewed: Scene) -> None:  # T7
    await moved_twice(reviewed)
    grants = await reviewed.http.get(f"{reviewed.tenant}/grants", headers=reviewed.headers("ada"))
    held = GrantSet.model_validate(grants.json()).grants or []
    nora = Grant(
        assignee=principal_of("nora"), target=graph_of(reviewed.book_iri), action=Action.READ
    )
    reviewed.access_etag = await reviewed.set_grants(GrantSet(grants=[*held, nora]))
    response = await history(reviewed, who="nora")
    assert response.status_code == 200, response.text
    assert TransitionPage.model_validate(response.json()).total == 2, "both moves are listed"


async def test_the_history_needs_a_token(reviewed: Scene) -> None:  # T11
    response = await reviewed.http.get(f"{reviewed.book}/transitions")
    assert response.status_code == 401, "a call without a token gets 401"
    assert response.headers["content-type"] == PROBLEM_JSON, "the refusal is a problem document"


async def test_a_caller_who_sees_the_book_but_may_not_read_it_is_forbidden(
    reviewed: Scene,
) -> None:  # T7
    ban = Prohibition(
        assignee=principal_of("rita"), target=graph_of(reviewed.book_iri), action=Action.READ
    )
    await everyone_has_a_role(reviewed, ban)
    assert_problem(await history(reviewed, who="rita"), 403, "forbidden")
