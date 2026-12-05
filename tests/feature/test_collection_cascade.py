"""Steps of ``collection_cascade.feature``: a collection deleted with its members, over the generic API (rp-service-api).

One toy service on the fakes, one event loop for the whole scenario. Ada is the tenant's librarian; Bob may
delete only what a step grants him. A step that needs a schema copy of the toy (books that refuse deletion,
authors only the service writes) serves that copy in place of the background's service: the library of the
background is not used by those scenarios.
"""

import asyncio
import re
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import InUseProblem
from tests.scene import Scene
from tests.toy_service import ToyService, assert_problem
from tests.unit.api.cascade_shelves import (
    Shelves,
    authors_by_service_schema,
    books_that_refuse_schema,
    stored_author,
)

pytestmark = pytest.mark.spec(
    "rp-reverse-references",
    "A class may refuse deletion while referenced",
    "a cascade whose only referrers go with it",
)
SPEC_SCENARIOS = {
    "A delete with members that is not well asked deletes nothing": pytest.mark.spec(
        "rp-service-api",
        "A collection is deleted with its members on request",
        "an unknown cascade",
    ),
    "A member held from outside stops everything": pytest.mark.spec(
        "rp-service-api",
        "A collection is deleted with its members on request",
        "a member in use refuses the whole cascade",
    ),
    "A member only the service writes stops everything": pytest.mark.spec(
        "rp-service-api",
        "A collection is deleted with its members on request",
        "a member the service writes",
    ),
    "A member the caller may not delete stops everything": pytest.mark.spec(
        "rp-service-api",
        "A collection is deleted with its members on request",
        "a member the caller may not delete",
    ),
    "The shelf and its books go together": pytest.mark.spec(
        "rp-service-api",
        "A collection is deleted with its members on request",
        "a shelf goes with its books",
    ),
    "Without asking for the members, they stay": pytest.mark.spec(
        "rp-service-api",
        "A collection is deleted with its members on request",
        "a plain delete keeps the members",
    ),
}

scenarios("collection_cascade.feature")

# How a request is asked: (query, If-Match), the version being "current", none or a stale one.
HOWS = {
    " with its members at its current version": ("cascade=members", "current"),
    ' with the members "all" at its current version': ("cascade=all", "current"),
    " with its members and no version": ("cascade=members", None),
    " with its members at an old version": ("cascade=members", '"stale"'),
    " at its current version": ("", "current"),
}
# What an answer is: (status, problem slug).
ANSWERS = {
    "forbidden": (403, "forbidden"),
    "a bad query": (400, "bad-query"),
    "a precondition required": (428, "precondition-required"),
    "a version conflict": (409, "conflict"),
}


class World:
    """One service, its tenant and what the scenario has seen of it so far."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.serve(None)

    def serve(self, schema: Path | None) -> None:
        """Serve the toy, or its copy ``schema``, with an empty library (the previous service, if any, is closed)."""
        if hasattr(self, "http"):
            self.close_service()
        self.service = ToyService(schema=schema) if schema else ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.run(self.lifespan.__aenter__())
        self.shelves = Shelves(self.run(Scene.set_up(self.service, self.http)))
        self.iris: dict[str, str] = {}  # the name of a shelf, a book or an author -> its IRI
        self.collections: dict[str, str] = {}  # the same names -> where they are served
        self.answer: httpx.Response | None = None

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close_service(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))

    def close(self) -> None:
        self.close_service()
        self.loop.close()

    def name(self, name: str, iri: str, collection: str) -> None:
        self.iris[name] = iri
        self.collections[name] = collection

    def stored(self, names: list[str]) -> list[str]:
        """The names, among ``names``, that are stored."""
        found = self.run(self.shelves.stored(*(self.iris[n] for n in names)))
        return [n for n in names if self.iris[n] in found]


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def names_in(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


@given(
    parsers.parse('Ada has a library with the shelf "{shelf}" holding the books "{b1}" and "{b2}"')
)
def _library(world: World, shelf: str, b1: str, b2: str) -> None:
    books = [world.run(world.shelves.book()) for _ in (b1, b2)]
    world.name(b1, books[0], "books")
    world.name(b2, books[1], "books")
    world.name(shelf, world.run(world.shelves.shelf(*books)), "shelves")


@given(parsers.parse('the shelf "{shelf}" holds the author "{author}"'))
def _shelf_holds_author(world: World, shelf: str, author: str) -> None:
    iri = world.run(stored_author(world.shelves))
    world.name(author, iri, "authors")
    world.name(shelf, world.run(world.shelves.shelf(iri, member_class="Author")), "shelves")


@given(parsers.parse('the book "{book}", outside the shelf, is written by "{author}"'))
def _outside_book(world: World, book: str, author: str) -> None:
    world.name(book, world.run(world.shelves.book(written_by=world.iris[author])), "books")


@given("books refuse deletion while another aggregate refers to them")
def _books_refuse(world: World, tmp_path_factory: pytest.TempPathFactory) -> None:
    world.serve(books_that_refuse_schema(tmp_path_factory))


@given(parsers.parse('the shelf "{shelf}" holds the book "{book}" and its sequel "{sequel}"'))
def _book_and_sequel(world: World, shelf: str, book: str, sequel: str) -> None:
    first = world.run(world.shelves.book())
    second = world.run(world.shelves.book(sequel_of=first))
    world.name(book, first, "books")
    world.name(sequel, second, "books")
    world.name(shelf, world.run(world.shelves.shelf(first, second)), "shelves")


@given(
    parsers.parse(
        'Bob may delete the shelf "{shelf}" and the book "{book}" but not the book "{other}"'
    )
)
def _bob_may_delete(world: World, shelf: str, book: str, other: str) -> None:
    world.run(world.shelves.grant_delete("bob", world.iris[shelf], world.iris[book]))


@given("authors are written only by the service")
def _authors_by_service(world: World, tmp_path_factory: pytest.TempPathFactory) -> None:
    world.serve(authors_by_service_schema(tmp_path_factory))


@when(parsers.re(r'(?P<who>Ada|Bob) deletes the (?:shelf|book) "(?P<name>[^"]+)"(?P<how>.*)'))
def _deletes(world: World, who: str, name: str, how: str) -> None:
    query, if_match = HOWS[how]
    world.answer = world.run(
        world.shelves.cascade(
            world.iris[name],
            who=who.lower(),
            query=query,
            collection=world.collections[name],
            if_match=if_match,
        )
    )


@then(
    parsers.re(r"(?P<things>the .+) (?P<state>is gone|are gone|are still stored|is still stored)")
)
def _stored_or_gone(world: World, things: str, state: str) -> None:
    names = names_in(things)
    expected = [] if "gone" in state else names
    assert world.stored(names) == expected, f"{things}: {state}"


@then(parsers.parse('the answer is in use, naming the book "{book}" by "{slot}"'))
def _in_use(world: World, book: str, slot: str) -> None:
    assert world.answer is not None, "the delete was asked"
    body = assert_problem(world.answer, 409, "in-use", model=InUseProblem)
    assert isinstance(body, InUseProblem), "the body is an in-use problem"
    held = [(r.referrer, r.referrer_slot) for r in body.referrers or []]
    assert held == [(world.iris[book], slot)], "the outside book is named, with its slot"


@then(parsers.parse('the answer is a bad query naming the class "{name}"'))
def _bad_query_naming(world: World, name: str) -> None:
    assert world.answer is not None, "the delete was asked"
    problem = assert_problem(world.answer, 400, "bad-query")
    assert name in (problem.detail or ""), "the problem names the class"


@then(
    parsers.re(
        r"the answer is (?P<kind>forbidden|a bad query|a precondition required|a version conflict)"
    )
)
def _answer(world: World, kind: str) -> None:
    assert world.answer is not None, "the delete was asked"
    status, slug = ANSWERS[kind]
    assert_problem(world.answer, status, slug)
