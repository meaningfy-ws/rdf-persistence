"""Steps of ``assignable_route.feature``: the principals a tenant may assign, over REST (collaboration-for-clients D-2)."""

import asyncio
import re
from collections.abc import Awaitable
from pathlib import Path

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.access.services.identity import NoIdentity
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AssignablePage
from rdf_persistence.core.domain.exceptions import IdentityUnavailable
from rdf_persistence.testkit import FakeIdentity
from tests.scene import Scene, grant_role
from tests.toy_service import ToyService, principal_of
from tests.unit.api.transition_scene import REVIEW_FOR_REVIEWERS

ROUTE = "The router serves the principals a tenant may assign"
LISTING = "A tenant lists the principals who may be assigned"
SPEC_SCENARIOS = {
    "A screen lists who it may assign": pytest.mark.spec(
        "rp-service-api", ROUTE, "a screen lists who it may assign"
    ),
    "A kit without an identity": pytest.mark.spec(
        "rp-service-api", ROUTE, "a kit without an identity"
    ),
    "The identity provider is down": pytest.mark.spec(
        "rp-workflow", LISTING, "the identity provider is down"
    ),
    "A prohibited reader is not listed": pytest.mark.spec(
        "rp-workflow", LISTING, "a prohibited reader is not listed"
    ),
    **{  # the error matrix rows E11 to E13, the decline of D-6 and the paging of D-2
        name: pytest.mark.spec("rp-service-api", ROUTE)
        for name in (
            "The list is sorted and paged, and a page costs one call of the port",
            "An outsider may not list them",
            "A bad or extra query key is 400",
            "A service that declines the family or has no assignable workflow has no route",
        )
    },
}

scenarios("assignable_route.feature")

NAMES = {"ada": "Ada Lovelace", "rita": "Rita Reader", "mia": "Mia Mason"}


class Run:
    """One service whose review workflow is assignable, a tenant in it, and the answer last seen."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.toy = self.service()
        self.scene: Scene
        self.identity = FakeIdentity()
        self.answer: httpx.Response

    def service(self, *, assignable: bool = True, declined: tuple[str, ...] = ()) -> ToyService:
        workflow = self.folder / "review.yaml"
        workflow.write_text(
            REVIEW_FOR_REVIEWERS + ("assignable: true\n" if assignable else ""), encoding="utf-8"
        )
        return ToyService(workflows=[workflow], declined_routes=declined)

    def do[T](self, step: Awaitable[T]) -> T:
        return asyncio.run(step)

    async def tenant(self) -> None:
        await self.toy.kit.tenancy.ensure_system_database()
        async with self.toy.client() as http:
            self.scene = await Scene.set_up(self.toy, http)


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


def _account(sub: str) -> AccountSummary:
    return AccountSummary(account_id=sub, user_name=sub, active=True)


@given(
    parsers.re(
        r"a tenant where Ada is a librarian and (?P<readers>.+), and (?P<identity>the identity .+|the kit has no identity)"
    )
)
def _tenant(run: Run, readers: str, identity: str) -> None:
    run.do(run.tenant())
    for who in re.findall(r"Mia", readers):
        run.do(_grant_reader(run, who.lower()))
    named = list(NAMES) if "all three" in identity else ["ada"]
    run.identity = FakeIdentity(
        [_account(sub) for sub in NAMES], names={sub: NAMES[sub] for sub in named}
    )
    if "is down" in identity:
        run.identity.on("display_names", IdentityUnavailable("down"), times=9)
    run.toy.kit.identity = NoIdentity() if "no identity" in identity else run.identity


async def _grant_reader(run: Run, who: str) -> None:
    async with run.toy.client() as http:
        run.scene.http = http
        await grant_role(run.scene, who, "reader")


@given("read is prohibited to Rita")
def _prohibited(run: Run) -> None:
    async def ban() -> None:
        async with run.toy.client() as http:
            scene = run.scene
            scene.http = http
            held = GrantSet.model_validate(
                (await http.get(f"{scene.tenant}/grants", headers=scene.headers("ada"))).json()
            )
            banned = Prohibition(
                assignee=principal_of("rita"), target=scene.tenant_iri, action=Action.READ
            )
            await scene.set_grants(GrantSet(grants=held.grants, prohibitions=[banned]))

    run.do(ban())


@given(
    parsers.re(
        r"a service (?P<kind>that declines the assignees family|whose workflow is not assignable)"
    )
)
def _service(run: Run, kind: str) -> None:
    run.toy = (
        run.service(declined=("assignees",))
        if kind.startswith("that")
        else run.service(assignable=False)
    )
    run.do(run.tenant())


async def _get(run: Run, who: str, query: str) -> httpx.Response:
    async with run.toy.client() as http:
        scene = run.scene
        headers = scene.headers(who.lower())
        return await http.get(f"{scene.tenant}/rp-assignable{query}", headers=headers)


@when(parsers.parse("{who} gets the assignable principals"))
def _list(run: Run, who: str) -> None:
    run.answer = run.do(_get(run, who, ""))


@when(parsers.parse("{who} gets the assignable principals with the query {query}"))
def _list_with(run: Run, who: str, query: str) -> None:
    run.answer = run.do(_get(run, who, f"?{query}"))


@then(parsers.parse("the answer is {status:d}"))
def _status(run: Run, status: int) -> None:
    assert run.answer.status_code == status, run.answer.text


@then("the answer is 403 or 404")
def _gate(run: Run) -> None:
    assert run.answer.status_code in (403, 404), run.answer.text


def _items(run: Run) -> list[dict]:
    assert run.answer.status_code == 200, run.answer.text
    return run.answer.json()["principals"]


@then(parsers.parse("the principals are {listed}"))
def _principals(run: Run, listed: str) -> None:
    items = _items(run)
    entries = [
        re.fullmatch(
            r'(?P<who>\w+)(?: with the name "(?P<name>[^"]+)"| with no name)?(?: and the role (?P<role>\w+))?',
            entry,
        )
        for entry in listed.split(", then ")
    ]
    assert all(entries), f"the sentence is understood: {listed}"
    assert [i["principal"] for i in items] == [principal_of(e["who"].lower()) for e in entries], (
        "the principals, sorted by principal"
    )
    for item, entry in zip(items, entries, strict=True):
        if "with the name" in entry[0]:
            assert item.get("display_name") == entry["name"], f"{entry['who']} is named"
        if "with no name" in entry[0]:
            assert "display_name" not in item, f"{entry['who']} has no name"
        if entry["role"]:
            assert item["tenant_roles"] == [entry["role"]], f"{entry['who']}'s roles"


@then("no principal carries an email")
def _no_email(run: Run) -> None:
    for item in _items(run):
        assert set(item) <= {"principal", "tenant_roles", "display_name"}, "no email, no username"


@then("no principal carries a name")
def _no_name(run: Run) -> None:
    assert all("display_name" not in item for item in _items(run)), "no one is named"


@then(
    parsers.parse("the page holds {who} of {total:d}, with limit {limit:d} and offset {offset:d}")
)
def _page(run: Run, who: str, total: int, limit: int, offset: int) -> None:
    page = AssignablePage.model_validate(run.answer.json())
    assert [p.principal for p in page.principals] == [principal_of(who.lower())], "the one on it"
    assert (page.total, page.limit, page.offset) == (total, limit, offset), "the page's position"


@then(parsers.parse("the identity was asked once, for {who} alone"))
def _asked_once(run: Run, who: str) -> None:
    assert run.identity.sent("display_names") == [who.lower()], "one call, naming the page only"


@then("no route answers and the OpenAPI document holds no rp-assignable operation")
def _no_route(run: Run) -> None:
    assert run.answer.status_code in (404, 405), run.answer.text
    paths = run.toy.app.openapi()["paths"]
    assert not [p for p in paths if p.endswith("/rp-assignable")], "no rp-assignable operation"
