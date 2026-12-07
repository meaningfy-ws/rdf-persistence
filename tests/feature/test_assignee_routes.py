"""Steps of ``assignee_routes.feature``: the assignees of a book put and read over REST (rp-service-api)."""

import asyncio
from collections.abc import Awaitable
from pathlib import Path

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AssignmentPage
from tests.scene import Scene
from tests.toy_service import ToyService, principal_of
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS

REQUIREMENT = "The router serves the assignees of an aggregate under an assignable workflow"
pytestmark = pytest.mark.spec("rp-service-api", REQUIREMENT, "a librarian assigns a reviewer")
SPEC_SCENARIOS = {
    "A stale version is refused": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "a stale version is refused"
    ),
}

scenarios("assignee_routes.feature")

LIBRARIAN, RITA = "ada", "rita"


class Run:
    """One service whose review workflow is assignable, a tenant with a book, and the answer last seen."""

    def __init__(self, folder: Path) -> None:
        workflow = folder / "review.yaml"
        workflow.write_text(REVIEW_FOR_REVIEWERS + "assignable: true\n", encoding="utf-8")
        self.toy = ToyService(workflows=[workflow])
        self.scene: Scene
        self.old_etag = ""
        self.answer: httpx.Response

    def do[T](self, step: Awaitable[T]) -> T:
        return asyncio.run(step)

    async def client_scene(self, http: httpx.AsyncClient) -> Scene:
        self.scene.http = http
        return self.scene


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


@given("a book b1 under an assignable workflow")
def _book(run: Run) -> None:
    async def set_up() -> Scene:
        await run.toy.kit.tenancy.ensure_system_database()
        async with run.toy.client() as http:
            return await Scene.set_up(run.toy, http)

    run.scene = run.do(set_up())
    run.old_etag = run.scene.book_etag


@given("b1 was changed since the caller read it")
def _changed(run: Run) -> None:
    async def change() -> None:
        async with run.toy.client() as http:
            scene = await run.client_scene(http)
            held = await http.get(scene.book, headers=scene.headers(LIBRARIAN))
            changed = {**held.json(), "label": "Dune, revised"}
            put = await http.put(
                scene.book,
                json=changed,
                headers=scene.headers(LIBRARIAN, **{"If-Match": held.headers["etag"]}),
            )
            assert put.status_code == 200, put.text

    run.do(change())


async def _put(run: Run, etag: str) -> httpx.Response:
    async with run.toy.client() as http:
        scene = await run.client_scene(http)
        return await http.put(
            f"{scene.book}/assignees",
            json={"assigned_to": [principal_of(RITA)]},
            headers=scene.headers(LIBRARIAN, **{"If-Match": etag}),
        )


@when("the librarian puts Rita as the assignee of b1 with b1's ETag")
def _put_current(run: Run) -> None:
    run.answer = run.do(_put(run, run.scene.book_etag))


@when("the librarian puts Rita as the assignee of b1 with b1's old ETag")
def _put_old(run: Run) -> None:
    run.answer = run.do(_put(run, run.old_etag))


@then("the answer is 200 with a new ETag")
def _ok(run: Run) -> None:
    assert run.answer.status_code == 200, run.answer.text
    assert run.answer.headers["etag"] != run.old_etag, "the version moved"


@then(parsers.parse("the answer is {status:d}"))
def _status(run: Run, status: int) -> None:
    assert run.answer.status_code == status, run.answer.text


async def _history(run: Run) -> AssignmentPage:
    async with run.toy.client() as http:
        scene = await run.client_scene(http)
        got = await http.get(f"{scene.book}/assignments", headers=scene.headers(LIBRARIAN))
        assert got.status_code == 200, got.text
        return AssignmentPage.model_validate(got.json())


@then("b1's assignments list one assignment naming Rita")
def _one(run: Run) -> None:
    page = run.do(_history(run))
    assert [a.assigned_principals for a in page.assignments] == [[principal_of(RITA)]], (
        "one change, which added Rita"
    )


@then("b1's assignments list nothing")
def _none(run: Run) -> None:
    assert run.do(_history(run)).assignments == [], "the assignees are unchanged"
