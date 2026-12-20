"""Steps of ``collection_members.feature``: a collection's members read over the generic API (rp-service-api).

One toy service on the fakes, one event loop for the whole scenario. Ada is the librarian of the library; Bob
is the toy scene's reader (``rita``), made unable to read what a step says. The ids are drawn in increasing
order, so the IRI order in which a page lists its members is the order the members were made in.
"""

import asyncio
import itertools
import re
from collections.abc import Iterator
from uuid import UUID

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.iris.services.generated.rp_iris_services import IdKind, IdSpec
from rdf_persistence.iris.services.iri_policy import draw_id
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of
from tests.toy_service import (
    ToyService,
    assert_problem,
    body_of,
    dune_book,
    nesting_shelf,
    principal_of,
)

pytestmark = pytest.mark.spec(
    "rp-service-api", "The router serves a collection's members", "a deep read of three levels"
)
SPEC_SCENARIOS = {
    "A member deleted since it was named is left out": pytest.mark.spec(
        "rp-service-api", "The router serves a collection's members", "a deleted member"
    ),
    "A plain read lists what the shelf itself holds": pytest.mark.spec(
        "rp-service-api", "The router serves a collection's members", "a shelf's own members"
    ),
    "Reading the members needs the right to read the shelf": pytest.mark.spec(
        "rp-service-api",
        "The router serves a collection's members",
        "the read right on the collection",
    ),
    "The counts are those of the whole walk on every page": pytest.mark.spec(
        "rp-service-api", "The router serves a collection's members", "paging after the walk"
    ),
    "What the reader may not read is counted, never shown": pytest.mark.spec(
        "rp-service-api", "The router serves a collection's members", "a hidden member", part=True
    ),
}

scenarios("collection_members.feature")

ADA, BOB = "ada", "rita"  # Bob is the scene's reader
ORDINALS = {"first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4}


class World:
    """One service, its library and what the scenario has seen of it so far."""

    def __init__(self) -> None:
        counter = itertools.count(1)

        def id_source(spec: IdSpec) -> str:
            if spec.kind == IdKind.UUID4:
                return str(UUID(int=next(counter)))
            return draw_id(spec)

        self.loop = asyncio.new_event_loop()
        self.service = ToyService(id_source=id_source)
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.iris: dict[str, str] = {}  # the name of a shelf or a book -> its IRI
        self.answer: httpx.Response | None = None

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    def who(self, name: str) -> str:
        return {"Ada": ADA, "Bob": BOB}[name]

    def path(self, name: str) -> str:
        return f"{self.scene.tenant}/shelves/{self.iris[name].rsplit('/', 1)[1]}"

    async def make(self, kind: str, name: str, body: dict) -> None:
        made = await self.http.post(
            f"{self.scene.tenant}/{kind}", json=body, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    async def hold(self, shelf: str, kind: str, names: list[str]) -> None:
        """Make the members named and add them to what the shelf holds."""
        for name in names:
            if kind == "book":
                await self.make("books", name, body_of(dune_book(name)))
        url, headers = self.path(shelf), self.scene.headers(ADA)
        held = await self.http.get(url, headers=headers)
        has_part = [*(held.json().get("has_part") or []), *(self.iris[n] for n in names)]
        body = body_of(nesting_shelf(shelf, has_part))
        put = await self.http.put(
            url, json=body, headers={**headers, "If-Match": held.headers["etag"]}
        )
        assert put.status_code == 200, put.text

    async def read(self, who: str, shelf: str, **query: str | int) -> httpx.Response:
        return await self.http.get(
            f"{self.path(shelf)}/members", params=query, headers=self.scene.headers(self.who(who))
        )

    async def forbid(self, name: str) -> None:
        """Make Bob a reader of the library who is prohibited from reading ``name``."""
        ban = Prohibition(
            assignee=principal_of(BOB), target=graph_of(self.iris[name]), action=Action.READ
        )
        await everyone_has_a_role(self.scene, ban)

    def page(self) -> MemberPage:
        assert self.answer is not None, "the members were read"
        assert self.answer.status_code == 200, self.answer.text
        return MemberPage.model_validate(self.answer.json())

    def listed(self) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri[item["id"]] for item in self.page().items]

    def in_page_order(self, names: list[str]) -> list[str]:
        """``names`` by IRI, the order a page lists its members in."""
        return sorted(names, key=lambda name: self.iris[name])


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def names_in(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


def members_of(things: str) -> list[tuple[str, list[str]]]:
    """``the book "b1" and the shelf "mid"`` -> ``[("book", ["b1"]), ("shelf", ["mid"])]``."""
    found = []
    for part in re.split(r" and (?=the )", things):
        kind = re.match(r"(?:the )?(book|shelf)", part)
        assert kind is not None, f"a book or a shelf in {part!r}"
        found.append((kind.group(1), names_in(part)))
    return found


@given(parsers.parse("Ada has a library with nesting shelves {shelves}"))
def _shelves(world: World, shelves: str) -> None:
    for name in names_in(shelves):
        world.run(world.make("shelves", name, body_of(nesting_shelf(name))))


@given(parsers.parse('the shelf "{shelf}" holds {things}'))
def _holds(world: World, shelf: str, things: str) -> None:
    for kind, names in members_of(things):
        world.run(world.hold(shelf, kind, names))


@given(parsers.parse('Bob may read the library but not the {kind} "{name}"'))
def _bob_not_the(world: World, kind: str, name: str) -> None:
    world.run(world.forbid(name))


@given(parsers.parse('Bob may see the shelf "{shelf}" but not read it'))
def _bob_not_the_shelf(world: World, shelf: str) -> None:
    world.run(world.forbid(shelf))


@given(parsers.parse('Ada has deleted the book "{name}"'))
def _deleted(world: World, name: str) -> None:
    url, headers = (
        f"{world.scene.tenant}/books/{world.iris[name].rsplit('/', 1)[1]}",
        (world.scene.headers(ADA)),
    )
    book = world.run(world.http.get(url, headers=headers))
    gone = world.run(world.http.delete(url, headers={**headers, "If-Match": book.headers["etag"]}))
    assert gone.status_code == 204, gone.text


@when(parsers.parse('{who} reads the members of the shelf "{shelf}"'))
def _reads(world: World, who: str, shelf: str) -> None:
    world.answer = world.run(world.read(who, shelf))


@when(parsers.parse('{who} reads the members of the shelf "{shelf}" deeply'))
def _reads_deeply(world: World, who: str, shelf: str) -> None:
    world.answer = world.run(world.read(who, shelf, deep="true"))


@when(
    parsers.parse(
        '{who} reads the members of the shelf "{shelf}" deeply, {limit:d} from the {ordinal}'
    )
)
def _reads_a_page(world: World, who: str, shelf: str, limit: int, ordinal: str) -> None:
    world.answer = world.run(
        world.read(who, shelf, deep="true", limit=limit, offset=ORDINALS[ordinal])
    )


@then(parsers.re(r"(?:she|he) gets (?P<things>the (?:book|shelf).*)"))
def _gets(world: World, things: str) -> None:
    wanted = [name for _, names in members_of(things) for name in names]
    assert world.listed() == world.in_page_order(wanted), "the page lists these members, by IRI"


@then(parsers.parse("the total is {total:d} and the hidden count is {hidden:d}"))
def _total_and_hidden(world: World, total: int, hidden: int) -> None:
    page = world.page()
    assert page.total == total, "the total counts the readable members of the whole walk"
    assert page.hidden_count == hidden, "the hidden count is the members the reader may not read"


@then(parsers.parse("the total is {total:d}"))
def _total(world: World, total: int) -> None:
    assert world.page().total == total, "the total counts the readable members of the whole walk"


@then(parsers.parse("the hidden count is {hidden:d}"))
def _hidden(world: World, hidden: int) -> None:
    assert world.page().hidden_count == hidden, "the one member the reader may not read is counted"


@then(parsers.parse('"{name}" appears nowhere in the answer'))
def _nowhere(world: World, name: str) -> None:
    assert world.answer is not None, "the members were read"
    assert world.iris[name] not in world.answer.text, "its IRI is nowhere in the answer"


@then("Bob is refused as forbidden")
def _forbidden(world: World) -> None:
    assert world.answer is not None, "the members were read"
    assert_problem(world.answer, 403, "forbidden")
