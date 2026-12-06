"""``declined_routes`` names the families of toolkit routes a consumer serves itself (split-the-api-kit D-11)."""

from pathlib import Path

import pytest

from tests.toy_service import ToyService
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS, written

pytestmark = pytest.mark.spec(
    "rp-service-api", "A consumer may decline a family of toolkit routes", "a misspelt family"
)

# (declined_routes, the name the ValueError must carry or None when accepted)
FAMILIES = [
    pytest.param({"comments"}, None, id="comments"),
    pytest.param({"assignees"}, None, id="assignees"),
    pytest.param({"files"}, None, id="files"),
    pytest.param({"tenant-dump"}, None, id="tenant-dump"),
    pytest.param({"comment"}, "comment", id="misspelt"),
    pytest.param({"comments", "tenant_dump"}, "tenant_dump", id="one-bad-among-good"),
]


@pytest.mark.parametrize(("declined", "refused"), FAMILIES)
def test_a_family_name_is_checked_before_anything_is_created(
    declined: set[str], refused: str | None
) -> None:
    if refused is None:
        ToyService(declined_routes=declined)
        return
    with pytest.raises(ValueError, match=refused) as raised:
        ToyService(declined_routes=declined)
    assert refused in str(raised.value), "the message names the misspelt family"


COMMENTS = "/libraries/{t}/books/{aggregate_id}/comments"
COMMENTS_OTHER_NAME = "/libraries/{t}/books/{cm_id}/comments"


async def own() -> dict:
    return {"mine": True}


@pytest.mark.spec("rp-service-api", "A consumer may decline a family of toolkit routes")
async def test_a_family_that_is_not_declined_is_served_and_documented() -> None:
    toy = ToyService()
    async with toy.client() as http:
        response = await http.post("/libraries/t1/books/b1/comments", json={})
    assert response.status_code == 401, "the toolkit's route answers, and asks for a token"
    assert COMMENTS in toy.app.openapi()["paths"], "the OpenAPI document holds the operation"


@pytest.mark.spec("rp-service-api", "A consumer may decline a family of toolkit routes")
async def test_a_route_that_repeats_an_undeclined_family_stops_the_start_naming_both() -> None:
    toy = ToyService()
    toy.app.add_api_route(COMMENTS_OTHER_NAME, own, methods=["POST"])
    with pytest.raises(ValueError) as refused:
        async with toy.app.router.lifespan_context(toy.app):
            pass
    message = str(refused.value)
    assert COMMENTS_OTHER_NAME in message, "the message names the consumer's route"
    assert COMMENTS in message, "the message names the toolkit's route"
    assert "declined_routes ('comments')" in message, "the hint names the keyword and the family"
    assert await toy.store.list_datasets() == [], "no database was created"


@pytest.mark.spec("rp-service-api", "A consumer may decline a family of toolkit routes")
async def test_a_declined_family_has_no_route_and_no_operation() -> None:
    toy = ToyService(declined_routes={"comments"})
    async with toy.client() as http:
        response = await http.post("/libraries/t1/books/b1/comments", json={})
    assert response.status_code == 404, "no toolkit route answers a declined family"
    assert not [path for path in toy.app.openapi()["paths"] if path.endswith("/comments")], (
        "the OpenAPI document holds no comments operation"
    )


MEMBER = "/libraries/{t}/books/{aggregate_id}"
OWN_ASSIGNEES = "/libraries/{t}/books/{cm_id}/assignees"  # the first consumer's own route (DD-18)


def assignable_workflow(folder: Path) -> list[Path]:
    return [written(folder, "review.yaml", REVIEW_FOR_REVIEWERS + "assignable: true\n")]


def operations(toy: ToyService) -> set[tuple[str, str]]:
    """``(method, path)`` of each operation of the OpenAPI document that is about assignees."""
    return {
        (method, path)
        for path, item in toy.app.openapi()["paths"].items()
        for method in item
        if path.endswith(("/assignees", "/assignments"))
    }


async def start(toy: ToyService) -> None:
    async with toy.app.router.lifespan_context(toy.app):
        pass


@pytest.mark.spec("rp-service-api", "A consumer may decline a family of toolkit routes")
async def test_a_declined_assignees_family_leaves_the_path_to_the_consumers_own_route(
    tmp_path: Path,
) -> None:
    toy = ToyService(workflows=assignable_workflow(tmp_path), declined_routes={"assignees"})
    toy.app.add_api_route(OWN_ASSIGNEES, own, methods=["PUT"])
    assert operations(toy) == {("put", OWN_ASSIGNEES)}, (
        "neither toolkit operation is documented; the consumer's own is"
    )
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        served = await http.put("/libraries/t1/books/b1/assignees")
        history = await http.get("/libraries/t1/books/b1/assignments")
    assert served.json() == {"mine": True}, "the consumer's route answers the put"
    assert history.status_code == 404, "the toolkit's history route is not served either"


@pytest.mark.spec("rp-service-api", "A consumer may decline a family of toolkit routes")
async def test_a_consumers_assignees_route_without_the_decline_stops_the_start(
    tmp_path: Path,
) -> None:
    toy = ToyService(workflows=assignable_workflow(tmp_path))
    toy.app.add_api_route(OWN_ASSIGNEES, own, methods=["PUT"])
    with pytest.raises(ValueError, match="declined_routes") as refused:
        await start(toy)
    message = str(refused.value)
    assert OWN_ASSIGNEES in message, "the message names the consumer's route"
    assert f"{MEMBER}/assignees" in message, "the message names the toolkit's route"
    assert "'assignees'" in message, "the hint names the family"
