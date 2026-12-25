"""Steps of ``write_rule_hidden_referrers.feature``: a shelf's write and delete rules refuse while any book stands on it,
over HTTP on the toy service (write-rule-hidden-matches DEC-1, DEC-3, T4).

Bob of the feature is the scene's ``ada``, banned from reading a book after the books are stored.
"""

import asyncio
from collections.abc import Awaitable
from contextlib import AsyncExitStack
from typing import Any

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import Refused, RuleRefusal, aggregate_rules, delete_rules
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from tests.fixtures.library.domain.generated.books import Book, Shelf
from tests.fixtures.library.services.generated.library_problems import HeldKeyProblem
from tests.scene import Scene, ban_reading
from tests.toy_service import DUNE_BODY, HELD, ToyService, held_isbn
from tests.unit.api.cascade_shelves import SHELF_BODY

pytestmark = pytest.mark.spec(
    "rp-service-api", "A consumer rule learns that a hidden aggregate refers to the root it guards"
)
SPEC_SCENARIOS = {
    "A book Bob may not read still holds the shelf": [
        pytest.mark.spec(
            "rp-service-api",
            "A consumer rule learns that a hidden aggregate refers to the root it guards",
            "a hidden aggregate refers to the root",
        ),
        pytest.mark.spec(
            "rp-service-api",
            "A consumer rule learns that a hidden aggregate refers to the root it guards",
            "a delete rule",
        ),
    ],
    "A book Bob may read holds the shelf": pytest.mark.spec(
        "rp-service-api",
        "A consumer rule learns that a hidden aggregate refers to the root it guards",
        "only readable referrers",
    ),
    "Guessing a hidden book's isbn tells only that some book holds it": pytest.mark.spec(
        "rp-access",
        "A write rule learns of hidden aggregates only what refers to its own root",
        "a value probe stays blind",
    ),
}

scenarios("write_rule_hidden_referrers.feature")

RENAMED = "Renamed"
REFUSALS = {"rename": 422, "renames": 422, "delete": 409, "deletes": 409}


async def a_book_stands_on(reader: AggregateReader, shelf: str) -> bool:
    """The two calls of the rule: the readable referrers by ``find``, the hidden ones by ``any_hidden_referrer``."""
    if await reader.find(Book, shelf=shelf):
        return True
    return await reader.any_hidden_referrer(Book, "shelf")


async def no_change_while_held(
    old: Any, new: Shelf, principal: Any, reader: AggregateReader
) -> None:
    if await a_book_stands_on(reader, str(new.id)):
        raise RuleRefusal(
            HeldKeyProblem(
                type=HELD,
                title="Shelf held",
                status=422,
                detail="a book stands on the shelf",
                holder=str(new.id),
            )
        )


async def no_removal_while_held(old: Shelf, principal: Any, reader: AggregateReader) -> None:
    if await a_book_stands_on(reader, str(old.id)):
        raise Refused("a book stands on the shelf")


class Run:
    """One toy service with the shelf rules, a scene on it, and what the scenario has done so far."""

    def __init__(self) -> None:
        self.runner = asyncio.Runner()
        self.stack = AsyncExitStack()
        self.isbn_rule = False

        async def isbn_when_asked(old: Any, new: Book, principal: Any, reader: Any) -> None:
            if self.isbn_rule:
                await held_isbn(old, new, principal, reader)

        self.toy = ToyService(
            aggregate_validators=dict(
                [
                    aggregate_rules(Shelf, no_change_while_held),
                    aggregate_rules(Book, isbn_when_asked),
                ]
            ),
            delete_validators=dict([delete_rules(Shelf, no_removal_while_held)]),
            refusal_problems=(HeldKeyProblem,),
        )
        self.scene: Scene
        self.shelves: dict[str, str] = {}  # the name of a shelf -> its IRI
        self.books: dict[str, str] = {}  # the name of a book -> its IRI
        self.hidden: list[str] = []
        self.before: httpx.Response
        self.answer: httpx.Response

    def go[T](self, work: Awaitable[T]) -> T:
        return self.runner.run(work)  # type: ignore[arg-type]

    async def start(self) -> None:
        await self.stack.enter_async_context(self.toy.app.router.lifespan_context(self.toy.app))
        http = await self.stack.enter_async_context(self.toy.client())
        self.scene = await Scene.set_up(self.toy, http)

    def url(self, shelf: str) -> str:
        return f"{self.scene.tenant}/shelves/{self.shelves[shelf].rsplit('/', 1)[1]}"

    async def read(self, shelf: str) -> httpx.Response:
        return await self.scene.http.get(self.url(shelf), headers=self.scene.headers("ada"))

    async def add_shelf(self, name: str) -> None:
        made = await self.scene.http.post(
            f"{self.scene.tenant}/shelves", json=SHELF_BODY, headers=self.scene.headers("ada")
        )
        assert made.status_code == 201, made.text
        self.shelves[name] = made.json()["id"]

    async def add_book(self, name: str, **slots: str) -> httpx.Response:
        made = await self.scene.http.post(
            f"{self.scene.tenant}/books",
            json={**DUNE_BODY, **slots},
            headers=self.scene.headers("ada"),
        )
        if made.status_code == 201:
            self.books[name] = made.json()["id"]
        return made

    async def stand_on(self, book: str, shelf: str) -> None:
        if shelf not in self.shelves:
            await self.add_shelf(shelf)
        made = await self.add_book(book, shelf=self.shelves[shelf])
        assert made.status_code == 201, made.text

    async def act(self, action: str, shelf: str) -> httpx.Response:
        current = await self.read(shelf)
        headers = self.scene.headers("ada", **{"If-Match": current.headers["etag"]})
        if action == "renames":
            return await self.scene.http.put(
                self.url(shelf), json={**current.json(), "label": RENAMED}, headers=headers
            )
        return await self.scene.http.delete(self.url(shelf), headers=headers)

    def close(self) -> None:
        self.go(self.stack.aclose())
        self.runner.close()


@pytest.fixture
def run():
    current = Run()
    yield current
    current.close()


@given("a library whose rule refuses to change or remove a shelf that any book stands on")
def _library(run: Run) -> None:
    run.go(run.start())


@given("Bob may change shelves in the library")
def _bob_may_change(run: Run) -> None:
    assert run.scene.tenant, "the scene's tenant is Bob's (ada, its librarian)"


@given(parsers.parse('the shelf "{shelf}" is in the library'))
def _shelf_in_library(run: Run, shelf: str) -> None:
    run.go(run.add_shelf(shelf))
    run.before = run.go(run.read(shelf))


@given(parsers.parse('the book "{book}" stands on the shelf "{shelf}"'))
def _book_stands_on(run: Run, book: str, shelf: str) -> None:
    run.go(run.stand_on(book, shelf))


@given(parsers.parse('Bob may not read the book "{book}"'))
def _bob_may_not_read(run: Run, book: str) -> None:
    run.go(ban_reading(run.scene, run.books[book]))
    run.hidden.append(run.books[book])


@given(parsers.parse('Bob may read the book "{book}"'))
def _bob_may_read(run: Run, book: str) -> None:
    listed = run.go(
        run.scene.http.get(f"{run.scene.tenant}/books", headers=run.scene.headers("ada"))
    )
    assert run.books[book] in listed.text, "Bob reads the book"


@given("the library refuses a second book with an isbn another book holds")
def _isbn_rule(run: Run) -> None:
    run.isbn_rule = True


@given(parsers.parse('the book "{book}" has the isbn "{isbn}"'))
def _book_has_isbn(run: Run, book: str, isbn: str) -> None:
    made = run.go(run.add_book(book, isbn=isbn))
    assert made.status_code == 201, made.text


@when(parsers.re(r'Bob (?P<action>renames|deletes) the shelf "(?P<shelf>[^"]+)"'))
def _bob_acts(run: Run, action: str, shelf: str) -> None:
    run.answer = run.go(run.act(action, shelf))


@when(parsers.parse('Bob adds a book with the isbn "{isbn}"'))
def _bob_adds_book(run: Run, isbn: str) -> None:
    run.answer = run.go(run.add_book("added", isbn=isbn))


@then(parsers.re(r"the (?P<action>renames?|deletes?) is refused"))
def _refused(run: Run, action: str) -> None:
    assert run.answer.status_code == REFUSALS[action], run.answer.text
    if action.startswith("delete"):
        assert run.answer.json()["type"].endswith("problems/refused"), "the delete rule's refusal"
    else:
        assert run.answer.json()["type"] == HELD, "the write rule's refusal"


@then(parsers.parse('the shelf "{shelf}" is unchanged'))
def _unchanged(run: Run, shelf: str) -> None:
    after = run.go(run.read(shelf))
    assert after.status_code == 200, "the shelf is still there"
    assert after.json() == run.before.json(), "the shelf's body is as it was"
    assert after.headers["etag"] == run.before.headers["etag"], "no new version"


@then("the refusal names no book")
def _names_no_book(run: Run) -> None:
    for iri in run.books.values():
        assert iri not in run.answer.text, "the refusal holds no IRI of a book"


@then(parsers.parse('the shelf "{shelf}" has its new name'))
def _renamed(run: Run, shelf: str) -> None:
    assert run.answer.status_code == 200, run.answer.text
    assert run.go(run.read(shelf)).json()["label"] == RENAMED, "the shelf has its new name"


@then("the answer is not the library's isbn refusal")
def _not_isbn_refusal(run: Run) -> None:
    # the rule saw no holder; the store's isbn key, checked after the rules, answers (a crash cannot pass)
    assert run.answer.status_code == 409, run.answer.text
    assert run.answer.json()["type"].endswith("problems/key-conflict"), "the key, not the rule"


@then("no book Bob may not read is named")
def _no_hidden_named(run: Run) -> None:
    assert run.hidden, "a book was hidden from Bob"
    for iri in run.hidden:
        assert iri not in run.answer.text, "the answer names no unreadable book"
