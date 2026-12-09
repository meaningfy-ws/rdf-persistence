"""Steps of ``assignee_routes.feature``: the assignees of a book put and read over REST (rp-service-api)."""

import asyncio
from collections.abc import Awaitable
from pathlib import Path

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import AccessRules, GrantSet, load_role_definitions
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Prohibition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AssignmentPage
from tests.scene import Scene, grant_role
from tests.toy import ROLES
from tests.toy_service import ToyService, principal_of
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS

REQUIREMENT = "The router serves the assignees of an aggregate under an assignable workflow"
pytestmark = pytest.mark.spec("rp-service-api", REQUIREMENT, "a librarian assigns a reviewer")
TAKING = "The router serves taking and dropping an aggregate"
TAKE_WORKFLOW = "A caller takes or drops an aggregate in one request"
_TAKING_SCENARIOS = {
    "A reader takes a book in review in one request": "a reviewer takes a book in one request",
    "Taking twice keeps the version": "taking twice keeps the version",
    "Declining the assignees family declines taking and dropping": "declined with its family",
}
SPEC_SCENARIOS = {
    "A stale version is refused": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "a stale version is refused"
    ),
    **{
        name: pytest.mark.spec("rp-service-api", TAKING, scenario)
        for name, scenario in _TAKING_SCENARIOS.items()
    },
    "Dropping removes the caller only": pytest.mark.spec(
        "rp-workflow", TAKE_WORKFLOW, "drop work without reading the set"
    ),
    "A reader with no role on a leaving edge is refused": pytest.mark.spec(
        "rp-workflow", TAKE_WORKFLOW, "a caller who may not be assigned"
    ),
    **{  # the error matrix rows, E5 to E10 and E1, E2, E4: the requirement they refine
        name: pytest.mark.spec("rp-service-api", TAKING)
        for name in (
            "Dropping when not assigned keeps the version",
            "An If-Match is ignored",
            "A caller who sees the book but may not read it is refused",
            "A caller who sees nothing, or a book that is not stored, is 404",
            "A prohibited modify refuses a drop before the no-op",
            "An Accept that names no representation is 406 before any write",
            "A workflow that is not assignable has no take route",
        )
    },
}

scenarios("assignee_routes.feature")

LIBRARIAN, RITA = "ada", "rita"
NOT_STORED = "00000000-0000-4000-8000-000000000000"
# a caller who sees a book (it may annotate it) and may not read it
ANNOTATOR = RoleDefinition(role="annotator", level=RoleLevel.TENANT, actions=[Action.ANNOTATE])


class Run:
    """One service whose review workflow is assignable, a tenant with a book, and the answer last seen."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.toy = self.service()
        self.scene: Scene
        self.old_etag = ""
        self.answer: httpx.Response

    def service(self, *, assignable: bool = True, declined: tuple[str, ...] = ()) -> ToyService:
        workflow = self.folder / "review.yaml"
        workflow.write_text(
            REVIEW_FOR_REVIEWERS + ("assignable: true\n" if assignable else ""), encoding="utf-8"
        )
        rules = AccessRules([*load_role_definitions(ROLES), ANNOTATOR])
        return ToyService(workflows=[workflow], declined_routes=declined, rules=rules)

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
    _set_up_book(run)


def _set_up_book(run: Run) -> None:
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


# -- take and drop (collaboration-for-clients D-1) -----------------------------------------------


async def _as_ada(run: Run, method: str, url: str, **kwargs) -> httpx.Response:
    async with run.toy.client() as http:
        scene = await run.client_scene(http)
        headers = scene.headers(LIBRARIAN, **kwargs.pop("headers", {}))
        return await http.request(method, url.format(book=scene.book), headers=headers, **kwargs)


async def _in_review(run: Run) -> None:
    moved = await _as_ada(
        run,
        "POST",
        "{book}/transitions",
        json={"target_state": "in_review"},
        headers={"If-Match": run.scene.book_etag},
    )
    assert moved.status_code == 200, moved.text
    run.scene.book_etag = moved.headers["etag"]


async def _assigned_to_ada(run: Run) -> None:
    put = await _as_ada(
        run,
        "PUT",
        "{book}/assignees",
        json={"assigned_to": [principal_of(LIBRARIAN)]},
        headers={"If-Match": run.scene.book_etag},
    )
    assert put.status_code == 200, put.text
    run.scene.book_etag = put.headers["etag"]


def _stage(run: Run, *, in_review: bool, assign: bool, **service) -> None:
    """A tenant with b1, moved to review and assigned to Ada as asked; its ETag is the one ``old_etag`` keeps."""
    run.toy = run.service(**service)
    _set_up_book(run)
    if in_review:
        run.do(_in_review(run))
    if assign:
        run.do(_assigned_to_ada(run))
    run.old_etag = run.scene.book_etag


@given("a book b1 assigned to Ada")
def _draft_assigned(run: Run) -> None:
    _stage(run, in_review=False, assign=True)


@given("a book b1 in review assigned to Ada")
def _review_assigned(run: Run) -> None:
    _stage(run, in_review=True, assign=True)


@given("a book b1 in review under a service that declines the assignees family")
def _declined(run: Run) -> None:
    _stage(run, in_review=True, assign=False, declined=("assignees",))


@given("a book b1 in review under a workflow that is not assignable")
def _not_assignable(run: Run) -> None:
    _stage(run, in_review=True, assign=False, assignable=False)


async def _grants(run: Run, scene: Scene) -> GrantSet:
    held = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(LIBRARIAN))
    return GrantSet.model_validate(held.json())


@given("Mia holds only the annotator role")
def _mia(run: Run) -> None:
    async def grant() -> None:
        async with run.toy.client() as http:
            await grant_role(await run.client_scene(http), "mia", "annotator")

    run.do(grant())


@given("modify is prohibited to Rita")
def _prohibited(run: Run) -> None:
    async def ban() -> None:
        async with run.toy.client() as http:
            scene = await run.client_scene(http)
            held = await _grants(run, scene)
            banned = Prohibition(
                assignee=principal_of(RITA), target=scene.tenant_iri, action=Action.MODIFY
            )
            await scene.set_grants(GrantSet(grants=held.grants, prohibitions=[banned]))

    run.do(ban())


async def _self(run: Run, verb: str, who: str, book: str, **headers: str) -> httpx.Response:
    async with run.toy.client() as http:
        scene = await run.client_scene(http)
        url = f"{scene.tenant}/books/{NOT_STORED}" if book == "a book not stored" else scene.book
        method = "POST" if verb == "takes" else "DELETE"
        return await http.request(
            method, f"{url}/assignees/self", headers=scene.headers(who.lower(), **headers)
        )


@given("Rita took b1")
def _rita_took(run: Run) -> None:
    run.answer = run.do(_self(run, "takes", "Rita", "b1"))
    assert run.answer.status_code == 200, run.answer.text
    run.old_etag = run.answer.headers["etag"]


WHO = r"(?P<who>Rita|Mia|Omar)"


@when(
    parsers.re(rf"{WHO} (?P<verb>takes|drops) (?P<book>b1|a book not stored) sending no If-Match")
)
def _send(run: Run, who: str, verb: str, book: str) -> None:
    run.answer = run.do(_self(run, verb, who, book))


@when(parsers.re(rf"{WHO} takes b1 sending a stale If-Match"))
def _send_stale(run: Run, who: str) -> None:
    run.answer = run.do(_self(run, "takes", who, "b1", **{"If-Match": '"stale"'}))


@when(parsers.re(rf"{WHO} takes b1 asking for a representation that does not exist"))
def _send_unacceptable(run: Run, who: str) -> None:
    run.answer = run.do(_self(run, "takes", who, "b1", Accept="application/x-nothing"))


@then("the answer is 200 with the ETag b1 had")
def _same_etag(run: Run) -> None:
    assert run.answer.status_code == 200, run.answer.text
    assert run.answer.headers["etag"] == run.old_etag, "no new version was stored"


@then("the answer is the document and ETag of a PUT of the same set")
def _as_the_put(run: Run) -> None:
    put = run.do(
        _as_ada(
            run,
            "PUT",
            "{book}/assignees",
            json={"assigned_to": [principal_of(LIBRARIAN), principal_of(RITA)]},
            headers={"If-Match": run.old_etag},
        )
    )
    assert put.status_code == 200, put.text
    assert run.answer.headers["etag"] == put.headers["etag"], "the same ETag"
    assert run.answer.json() == put.json(), "the same document"


@then(parsers.parse("b1's assignees are {names}"))
def _assignees(run: Run, names: str) -> None:
    got = run.do(_as_ada(run, "GET", "{book}"))
    wanted = {principal_of(n.lower()) for n in names.split(" and ")}
    assert set(got.json().get("assigned_to") or []) == wanted, f"b1 is assigned to {names}"


@then("b1's assignments name Rita once")
def _rita_once(run: Run) -> None:
    named = [a for a in run.do(_history(run)).assignments if a.assigned_principals]
    assert [a.assigned_principals for a in named].count([principal_of(RITA)]) == 1, (
        "one record adds Rita; taking again wrote none"
    )


@then("no route answers and the OpenAPI document holds no assignees/self operation")
def _no_route(run: Run) -> None:
    assert run.answer.status_code in (404, 405), run.answer.text
    paths = run.toy.app.openapi()["paths"]
    assert not [p for p in paths if p.endswith("/assignees/self")], "no assignees/self operation"
