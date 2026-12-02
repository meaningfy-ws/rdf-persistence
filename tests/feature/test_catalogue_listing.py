"""Steps of ``catalogue_listing.feature``: a listing over the generic API, read through the Catalogue."""

import asyncio
import re
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import Page
from tests.toy_service import ToyService
from tests.unit.api.listing_shelf import Shelf

scenarios("catalogue_listing.feature")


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
