"""Steps of ``catalogue_listing.feature``: a listing over the generic API, read through the Catalogue."""

import asyncio
import re
from collections.abc import Iterator

from urllib.parse import quote
from uuid import UUID

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import Action, Page
from rdf_persistence.access.domain.generated.rp_access import Prohibition
from tests.toy import graph_of
from tests.toy_service import RITA, ADA, ToyService, principal_of
from tests.unit.api.listing_shelf import Shelf

scenarios("catalogue_listing.feature")

# uvicorn's h11 refuses a request line longer than h11's default incomplete-event size (16 KiB).
H11_REQUEST_LIMIT = 16 * 1024


class World:
    """One service with its five-book shelf, on one event loop, and the last page read."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http: httpx.AsyncClient = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.shelf = self.loop.run_until_complete(Shelf.set_up(self.service, self.http))
        self.page: Page | None = None
        self.status = 0
        self.target = ""

    def close(self) -> None:
        self.loop.run_until_complete(self.http.aclose())
        self.loop.run_until_complete(self.lifespan.__aexit__(None, None, None))
        self.loop.close()


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


@given("Ada has a library with five books, three of genre fiction")
def _library(world: World) -> None:
    assert len(world.shelf.books) == 5, "the shelf holds five books"


@when(parsers.parse('Ada lists the books with "{query}"'))
def _list(world: World, query: str) -> None:
    answer = world.loop.run_until_complete(world.shelf.page_of(query))
    assert answer.status_code == 200, answer.text
    world.page = Page.model_validate(answer.json())


@given(parsers.parse('Rita is prohibited from reading "{label}"'))
def _prohibited(world: World, label: str) -> None:
    ban = Prohibition(
        assignee=principal_of(RITA),
        target=graph_of(world.shelf.books[label]),
        action=Action.READ,
    )
    world.loop.run_until_complete(world.shelf.grant(prohibitions=[ban]))


def _iri_of(world: World, label: str) -> str:
    """The IRI of a shelf book, or one in the library that names no aggregate."""
    return world.shelf.books.get(label, f"{world.shelf.tenant_iri}/books/{UUID(int=0)}")


def _by_iris(iris: list[str], extra: str = "") -> str:
    return "&".join([*(f"id={quote(iri, safe='')}" for iri in iris), *([extra] if extra else [])])


@when(
    parsers.re(
        r'(?P<who>Ada|Rita) lists the books by the IRIs of (?P<labels>.+) and "(?P<query>[^"]*)"'
    )
)
def _list_by_iris(world: World, who: str, labels: str, query: str) -> None:
    iris = [_iri_of(world, label) for label in re.findall(r'"([^"]+)"', labels)]
    answer = world.loop.run_until_complete(
        world.shelf.page_of(_by_iris(iris, query), ADA if who == "Ada" else RITA)
    )
    assert answer.status_code == 200, answer.text
    world.page = Page.model_validate(answer.json())


@when(parsers.parse('Ada asks for the books with "{query}"'))
def _ask(world: World, query: str) -> None:
    answer = world.loop.run_until_complete(world.shelf.page_of(query))
    world.status, world.target = answer.status_code, str(answer.request.url.raw_path, "ascii")


@when(parsers.parse("Ada asks for the books by {count:d} distinct IRIs"))
def _ask_by_count(world: World, count: int) -> None:
    iris = [f"{world.shelf.tenant_iri}/books/{UUID(int=n)}" for n in range(count)]
    _ask(world, _by_iris(iris))


@then(parsers.parse("the answer is {status:d}"))
def _answer(world: World, status: int) -> None:
    assert world.status == status, f"the status of the answer was {world.status}"


@then("the request line stays under the server's limit")
def _request_line(world: World) -> None:
    assert len(world.target) < H11_REQUEST_LIMIT, (
        f"the request target of fifty IRIs is {len(world.target)} bytes"
    )


@then(parsers.parse("the page holds {labels}, in IRI order"))
def _holds_by_iri(world: World, labels: str) -> None:
    assert world.page is not None, "a page was read"
    expected = world.shelf.by_iri(*re.findall(r'"([^"]+)"', labels))
    assert [item["label"] for item in world.page.items] == expected, (
        "the labels of the page, in the order of their IRIs"
    )


@then(parsers.parse("the page holds {labels}, in that order"))
def _holds(world: World, labels: str) -> None:
    assert world.page is not None, "a page was read"
    assert [item["label"] for item in world.page.items] == re.findall(r'"([^"]+)"', labels), (
        "the labels of the page, in order"
    )


@then(parsers.parse("the total is {total:d}"))
def _total(world: World, total: int) -> None:
    assert world.page is not None, "a page was read"
    assert world.page.total == total, "the total counts every match, not the page"
