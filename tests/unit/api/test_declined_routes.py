"""``declined_routes`` names the families of toolkit routes a consumer serves itself (split-the-api-kit D-11)."""

from pathlib import Path

import pytest

from tests.scene import Scene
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
    pytest.param("comments", "is the string 'comments'", id="a-bare-string"),
    pytest.param("", None, id="an-empty-string"),
]


@pytest.mark.parametrize(("declined", "refused"), FAMILIES)
def test_a_family_name_is_checked_before_anything_is_created(
    declined: str | set[str], refused: str | None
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


@pytest.mark.spec(
    "rp-service-api",
    "A consumer may decline a family of toolkit routes",
    "a consumer keeps its own file routes",
)
@pytest.mark.parametrize(
    ("family", "calls", "suffixes"),
    [
        pytest.param(
            "tenant-dump",
            [("GET", "/libraries/t1/dump"), ("POST", "/libraries/restore")],
            ("/dump", "/restore"),
            id="tenant-dump",
        ),
        pytest.param(
            "files", [("GET", "/libraries/t1/scans/s1/content")], ("/content",), id="files"
        ),
    ],
)
async def test_a_declined_file_or_dump_family_has_no_route_and_no_operation(
    family: str, calls: list[tuple[str, str]], suffixes: tuple[str, ...]
) -> None:
    served = ToyService()
    declined = ToyService(declined_routes={family})
    async with served.client() as with_family, declined.client() as without_family:
        for method, path in calls:
            assert (await with_family.request(method, path)).status_code == 401, (
                f"{path}: the toolkit's route answers and asks for a token"
            )
            # 405 where another route owns the path (``/libraries/restore`` reads as a tenant id)
            assert (await without_family.request(method, path)).status_code in (404, 405), (
                f"{path}: no toolkit route answers a declined family"
            )
    for toy, expected in ((served, True), (declined, False)):
        found = [p for p in toy.app.openapi()["paths"] if p.endswith(suffixes)]
        assert bool(found) is expected, f"{family}: the OpenAPI operations are {found}"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer may decline a family of toolkit routes",
    "a consumer keeps its own file routes",
)
async def test_a_multipart_post_of_a_scan_is_not_served_when_files_are_declined() -> None:
    toy = ToyService(declined_routes={"files"})
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        sent = await http.post(
            f"{scene.tenant}/scans",
            files={"file": ("a.pdf", b"x", "application/pdf")},
            data={"document": "{}"},
            headers=scene.headers("ada"),
        )
    assert sent.status_code == 405, "no toolkit route takes a scan's POST: none is made"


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
