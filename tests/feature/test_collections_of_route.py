"""Steps of ``collections_of_route.feature``: the collections that hold an aggregate, read over the generic API.

One toy service on the fakes, one event loop for the whole scenario. Ada is the librarian of the library; Bob
is the toy scene's reader (``rita``), made unable to read what a step says. The ids are drawn in increasing
order, so the IRI order in which a page lists its collections is the order the shelves were made in.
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
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import CollectionPage
from rdf_persistence.iris.services.generated.rp_iris_services import IdKind, IdSpec
from rdf_persistence.iris.services.iri_policy import draw_id
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of, poetry
from tests.toy_service import (
    ToyService,
    assert_problem,
    body_of,
    dune_book,
    nesting_shelf,
    principal_of,
)

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "The router serves the collections that hold an aggregate",
    "a collection that names and selects",
)
SPEC_SCENARIOS = {
    "Each holder says where to read it and how it holds": pytest.mark.spec(
        "rp-service-api",
        "The router serves the collections that hold an aggregate",
        "by name and by rule",
    ),
    "A holder the reader may not read is counted, never shown": pytest.mark.spec(
        "rp-service-api",
        "The router serves the collections that hold an aggregate",
        "a hidden holder",
    ),
    "Every page tells the same counts": pytest.mark.spec(
        "rp-service-api",
        "The router serves the collections that hold an aggregate",
        "pages keep their counts",
    ),
    "Something that is no book has no book's collections": pytest.mark.spec(
        "rp-service-api",
        "The router serves the collections that hold an aggregate",
        "no aggregate of the route's class",
    ),
    "Only paging is taken": pytest.mark.spec(
        "rp-service-api",
        "The router serves the collections that hold an aggregate",
        "a refused query",
    ),
}

scenarios("collections_of_route.feature")

ADA, BOB = "ada", "rita"  # Bob is the scene's reader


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
        self.iris: dict[str, str] = {"nobody": "https://example.org/data/book/nobody"}
        self.answer: httpx.Response | None = None

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    def who(self, name: str) -> str:
        return {"Ada": ADA, "Bob": BOB}[name]

    async def make(self, kind: str, name: str, body: dict) -> None:
        made = await self.http.post(
            f"{self.scene.tenant}/{kind}", json=body, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = str(made.json()["id"])

    async def shelve(self, name: str, *, names: bool = False, by_rule: bool = False) -> None:
        shelf = body_of(nesting_shelf(name, [self.iris["b3"]] if names else None, nests=False))
        ruled = {"membership_rule": body_of(poetry())} if by_rule else {}
        await self.make("shelves", name, {**shelf, **ruled})

    async def forbid(self, name: str) -> None:
        """Make Bob a reader of the library who is prohibited from reading ``name``."""
        ban = Prohibition(
            assignee=principal_of(BOB), target=graph_of(self.iris[name]), action=Action.READ
        )
        await everyone_has_a_role(self.scene, ban)

    async def read(self, who: str, book: str, query: str = "") -> httpx.Response:
        url = f"{self.scene.tenant}/books/{self.iris[book].rsplit('/', 1)[1]}/collections"
        return await self.http.get(f"{url}?{query}", headers=self.scene.headers(self.who(who)))

    def page(self) -> CollectionPage:
        assert self.answer is not None, "the collections were read"
        assert self.answer.status_code == 200, self.answer.text
        return CollectionPage.model_validate(self.answer.json())

    def listed(self) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri[item.collection] for item in self.page().collections]


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def names_in(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


@given(parsers.parse('Ada has a library with the poetry book "{name}"'))
def _book(world: World, name: str) -> None:
    world.run(world.make("books", name, {**body_of(dune_book(name)), "genre": "poetry"}))


@given(parsers.re(r'the shelf "(?P<shelf>[^"]+)" names the book "[^"]+"$'))
def _names(world: World, shelf: str) -> None:
    world.run(world.shelve(shelf, names=True))


@given(parsers.re(r'the shelf "(?P<shelf>[^"]+)" holds every poetry book by its rule$'))
def _selects(world: World, shelf: str) -> None:
    world.run(world.shelve(shelf, by_rule=True))


@given(
    parsers.re(
        r'the shelf "(?P<shelf>[^"]+)" names the book "[^"]+" and holds every poetry book by its rule$'
    )
)
def _names_and_selects(world: World, shelf: str) -> None:
    world.run(world.shelve(shelf, names=True, by_rule=True))


@given(parsers.re(r'the shelves (?P<shelves>"[^"]+" and "[^"]+") name the book "[^"]+"$'))
def _several_name(world: World, shelves: str) -> None:
    for shelf in names_in(shelves):
        world.run(world.shelve(shelf, names=True))


@given(parsers.parse('Bob may read the library but not the shelf "{name}"'))
def _bob_not_the_shelf(world: World, name: str) -> None:
    world.run(world.forbid(name))


@when(parsers.re(r'(?P<who>\w+) reads the collections of the book "(?P<book>[^"]+)"$'))
def _reads(world: World, who: str, book: str) -> None:
    world.answer = world.run(world.read(who, book))


@when(
    parsers.re(
        r'(?P<who>\w+) reads the collections of the book "(?P<book>[^"]+)"'
        r" with a page of (?P<limit>\d+) from (?P<offset>\d+)$"
    )
)
def _reads_a_page(world: World, who: str, book: str, limit: str, offset: str) -> None:
    world.answer = world.run(world.read(who, book, f"limit={limit}&offset={offset}"))


@when(
    parsers.re(
        r'(?P<who>\w+) reads the collections of the book "(?P<book>[^"]+)"'
        r' with the query "(?P<query>[^"]+)"$'
    )
)
def _reads_with_a_query(world: World, who: str, book: str, query: str) -> None:
    world.answer = world.run(world.read(who, book, query))


@then(parsers.re(r"(?:she|he) gets (?P<things>(?:the shel(?:f|ves) )?(?:\"[^\"]+\".*|no shelf))$"))
def _gets(world: World, things: str) -> None:
    assert world.listed() == names_in(things), "the page lists these shelves, in that order"


@then(parsers.parse('"{by_name}" holds it by name and "{by_rule}" by rule'))
def _how(world: World, by_name: str, by_rule: str) -> None:
    held = dict(zip(world.listed(), world.page().collections, strict=True))
    assert held[by_name].by_rule is False, f"{by_name} holds it by name"
    assert held[by_rule].by_rule is True, f"{by_rule} holds it by rule"


@then("each names its class and where the shelf is read")
def _address(world: World) -> None:
    for item in world.page().collections:
        assert item.collection_class == "Shelf", "its class"
        address = (item.collection_rp_path, item.collection_id)
        assert address == ("shelves", item.collection.rsplit("/", 1)[1]), "where it is read"


@then(parsers.parse('"{shelf}" is listed once and holds it by name'))
def _once(world: World, shelf: str) -> None:
    items = [i for i in world.page().collections if i.collection == world.iris[shelf]]
    assert len(items) == 1, "listed once"
    assert items[0].by_rule is False, "by name, not by rule"


@then(parsers.parse("the total is {total:d} and the hidden count is {hidden:d}"))
def _total_and_hidden(world: World, total: int, hidden: int) -> None:
    page = world.page()
    assert page.total == total, "the total counts the readable holders, whatever the page"
    assert page.hidden_count == hidden, "the hidden count is the holders the reader may not read"


@then(parsers.parse("the hidden count is {hidden:d}"))
def _hidden(world: World, hidden: int) -> None:
    assert world.page().hidden_count == hidden, "the holder the reader may not read is counted"


@then(parsers.parse('the shelf "{name}" is nowhere in the answer'))
def _nowhere(world: World, name: str) -> None:
    assert world.answer is not None, "the collections were read"
    assert world.iris[name] not in world.answer.text, "its IRI is nowhere in the answer"


@then("the answer is not found")
def _not_found(world: World) -> None:
    assert world.answer is not None, "the collections were read"
    assert_problem(world.answer, 404, "not-found")


@then("the answer is a bad query")
def _bad_query(world: World) -> None:
    assert world.answer is not None, "the collections were read"
    assert_problem(world.answer, 400, "bad-query")
