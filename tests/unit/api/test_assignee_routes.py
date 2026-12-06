"""The router serves the assignees of an aggregate and the changes made to them (split-the-api-kit D-7, D-8)."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AssignmentPage
from tests.scene import Scene
from tests.toy_service import assert_problem, principal_of
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS, served, written

pytestmark = pytest.mark.spec(
    "rp-service-api", "The router serves the assignees of an aggregate under an assignable workflow"
)

REVIEWER = principal_of(
    "rita"
)  # the scene's reader: she may read the library, so she may be assigned
BOOKS = "/libraries/{t}/books/{aggregate_id}"


@pytest.fixture
async def assignable(tmp_path: Path) -> AsyncIterator[Scene]:
    """The scene over a review workflow that is assignable."""
    workflow = written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS + "assignable: true\n")
    async with served(workflows=[workflow]) as scene:
        yield scene


async def assign(
    scene: Scene, who: str, principals: object, etag: str | None, url: str | None = None
):
    """``PUT …/assignees`` of the scene's book (or ``url``) as ``who``, with ``etag`` as ``If-Match`` when given."""
    headers = scene.headers(who, **({"If-Match": etag} if etag else {}))
    return await scene.http.put(
        f"{url or scene.book}/assignees", json={"assigned_to": principals}, headers=headers
    )


async def assignments(scene: Scene, query: str = "", who: str = "ada"):
    return await scene.http.get(f"{scene.book}/assignments?{query}", headers=scene.headers(who))


def paths(scene: Scene) -> set[str]:
    return set(scene.service.app.openapi()["paths"])


# (who, body, send the version, status, problem slug): the refusals of a put, by the library's own checks
REFUSALS = [
    pytest.param("ada", [REVIEWER], False, 428, "precondition-required", id="no-if-match"),
    pytest.param("rita", [REVIEWER], True, 403, "forbidden", id="reader-may-not-change-the-set"),
    pytest.param("omar", [REVIEWER], True, 404, "not-found", id="sees-nothing"),
    pytest.param("ada", ["not an iri"], True, 422, "invalid-body", id="principal-not-an-iri"),
    pytest.param(
        "ada", [principal_of("omar")], True, 422, "invalid-body", id="added-principal-may-not-read"
    ),
]


@pytest.mark.parametrize(("who", "principals", "versioned", "status", "slug"), REFUSALS)
async def test_a_refused_put_is_a_problem_and_changes_nothing(
    assignable: Scene, who: str, principals: list[str], versioned: bool, status: int, slug: str
) -> None:
    response = await assign(
        assignable, who, principals, assignable.book_etag if versioned else None
    )
    assert_problem(response, status, slug)
    page = AssignmentPage.model_validate((await assignments(assignable)).json())
    assert page.total == 0, "no assignment was stored"


@pytest.mark.parametrize(
    ("body", "status", "changes"),
    [
        pytest.param({}, 422, 1, id="no-list-is-refused"),
        pytest.param({"assigned_to": []}, 200, 2, id="an-empty-list-clears-the-set"),
    ],
)
async def test_only_an_explicit_empty_list_clears_the_assignees(
    assignable: Scene, body: dict, status: int, changes: int
) -> None:
    first = await assign(assignable, "ada", [REVIEWER], assignable.book_etag)
    assert first.status_code == 200, first.text
    headers = assignable.headers("ada", **{"If-Match": first.headers["etag"]})
    answer = await assignable.http.put(f"{assignable.book}/assignees", json=body, headers=headers)
    assert answer.status_code == status, answer.text
    page = AssignmentPage.model_validate((await assignments(assignable)).json())
    assert page.total == changes, "a body without the list changed nothing; the empty list released"


async def test_the_changes_are_listed_oldest_first_and_paged(assignable: Scene) -> None:
    first = await assign(assignable, "ada", [REVIEWER], assignable.book_etag)
    assert first.status_code == 200, first.text
    second = await assign(assignable, "ada", [], first.headers["etag"])
    assert second.status_code == 200, second.text
    whole = AssignmentPage.model_validate((await assignments(assignable)).json())
    assert [(a.assigned_principals, a.released_principals) for a in whole.assignments] == [
        ([REVIEWER], None),
        (None, [REVIEWER]),
    ], "the addition, then the release"
    assert (whole.total, whole.limit, whole.offset) == (2, 50, 0), "the paging"
    last = AssignmentPage.model_validate((await assignments(assignable, "limit=1&offset=1")).json())
    assert (len(last.assignments), last.total, last.offset) == (1, 2, 1), "the second change only"


@pytest.mark.parametrize("query", ["sort=label", "limit=0", "limit=201"])
async def test_a_query_other_than_limit_and_offset_in_range_is_refused(
    assignable: Scene, query: str
) -> None:
    assert_problem(await assignments(assignable, query), 400, "bad-query")


async def test_a_class_under_a_workflow_that_is_not_assignable_has_only_the_history(
    reviewed: Scene,
) -> None:  # TC-4.3d
    assert f"{BOOKS}/assignees" not in paths(reviewed), "no put"
    assert (await assignments(reviewed)).status_code == 200, "the history is served"


async def test_a_class_under_no_workflow_has_neither_route(reviewed: Scene) -> None:  # TC-4.3e
    assert "/libraries/{t}/shelves/{aggregate_id}" in paths(reviewed), "the shelves are served"
    assert not [p for p in paths(reviewed) if "/shelves/" in p and "/assign" in p], (
        "the shelves have no assignees route"
    )
