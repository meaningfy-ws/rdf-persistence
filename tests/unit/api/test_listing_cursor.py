"""A summary listing pages by cursor over the router and the fakes (catalogue-port D-11, Q-18).

Read-only, so one service and one shelf of five books serve the whole class, as in
``test_listing_routes_read.py``. Class decorators, not a module ``pytestmark`` (pytest.ini forbids it).
"""

from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio

from rdf_persistence import Page
from tests.toy_service import ToyService, assert_problem
from tests.unit.api.listing_shelf import Shelf

pytestmark = pytest.mark.spec(
    "rp-catalogue", "A cursor walks a listing without repeating or skipping", confidence="medium"
)

CLASS_LOOP = "class"
BAD_QUERY = "bad-query"
IRI_ORDER = ("Dune", "Emma", "Ulysses", "Candide", "Beloved")


@pytest.mark.xdist_group("listing_cursor")
@pytest.mark.asyncio(loop_scope=CLASS_LOOP)
class TestListingCursor:
    @pytest_asyncio.fixture(scope="class", loop_scope=CLASS_LOOP)
    async def service(self) -> AsyncIterator[ToyService]:
        toy = ToyService()
        async with toy.app.router.lifespan_context(toy.app):
            yield toy

    @pytest_asyncio.fixture(scope="class", loop_scope=CLASS_LOOP)
    async def client(self, service: ToyService) -> AsyncIterator[httpx.AsyncClient]:
        async with service.client() as http:
            yield http

    @pytest_asyncio.fixture(scope="class", loop_scope=CLASS_LOOP)
    async def shelf(self, service: ToyService, client: httpx.AsyncClient) -> Shelf:
        return await Shelf.set_up(service, client)

    async def page(self, shelf: Shelf, query: str) -> Page:
        answer = await shelf.page_of(query)
        assert answer.status_code == 200, answer.text
        return Page.model_validate(answer.json())

    async def labels_by_cursor(self, shelf: Shelf, query: str) -> tuple[list[Page], list[str]]:
        """The pages of ``query`` followed by their cursors, and the labels in the order read."""
        pages = [await self.page(shelf, query)]
        while pages[-1].next_cursor:
            pages.append(await self.page(shelf, f"{query}&cursor={pages[-1].next_cursor}"))
        return pages, [item["label"] for page in pages for item in page.items]

    @pytest.mark.spec("rp-service-api", "A listing pages by cursor", "two pages by cursor")
    async def test_two_pages_by_cursor_hold_every_book_once_and_say_where_they_sit(
        self, shelf: Shelf
    ) -> None:
        first, second = (await self.labels_by_cursor(shelf, "fields=&limit=3"))[0]
        by_iri = shelf.by_iri(*IRI_ORDER)
        assert [i["label"] for i in first.items] == by_iri[:3], "the first page, in IRI order"
        assert first.next_cursor, "more follow, so the first page carries a cursor"
        assert (first.total, first.offset) == (5, 0), "a first page counts the listing"
        assert [i["label"] for i in second.items] == by_iri[3:], "the second page holds the rest"
        assert second.next_cursor is None, "the last page carries no cursor"
        assert (second.total, second.offset) == (5, 3), (
            "a cursor page counts it too and sits after 3"
        )

    async def test_a_cursor_walk_sorted_by_a_slot_holds_every_book_once_in_the_pages_order(
        self, shelf: Shelf
    ) -> None:
        _, walked = await self.labels_by_cursor(shelf, "fields=&limit=2&sort=-label")
        assert walked == await shelf.labels("fields=&limit=5&sort=-label"), "the one page's order"
        assert sorted(walked) == sorted(IRI_ORDER), "every book, none twice"

    @pytest.mark.spec(
        "rp-service-api", "A listing pages by cursor", "a full-body listing has no cursor"
    )
    async def test_a_full_body_listing_carries_no_cursor(self, shelf: Shelf) -> None:
        answer = (await shelf.page_of("limit=3")).json()
        assert "next_cursor" not in answer, "the page holds b1 to b3 as full bodies and no cursor"

    @pytest.mark.spec(
        "rp-service-api", "A listing pages by cursor", "the same query in another order"
    )
    async def test_the_same_listing_with_its_parameters_in_another_order_takes_the_cursor(
        self, shelf: Shelf
    ) -> None:
        first = await self.page(shelf, "fields=isbn&genre=fiction&limit=2")
        later = await self.page(
            shelf, f"limit=2&genre=fiction&cursor={first.next_cursor}&fields=isbn"
        )
        assert len(later.items) == 1, "the third fiction book follows"

    @pytest.mark.spec("rp-service-api", "A listing pages by cursor", "a cursor from another query")
    @pytest.mark.parametrize(
        "query",
        [
            "limit=3&cursor={cursor}",
            "fields=&cursor={cursor}&offset=2",
            "fields=&cursor=abc",
            "fields=&genre=nonfiction&cursor={cursor}",
            "fields=isbn&cursor={cursor}",
            "fields=&sort=label&cursor={cursor}",
        ],
        ids=[
            "full-body-listing",
            "with-an-offset",
            "made-up",
            "other-filter",
            "other-fields",
            "other-sort",
        ],
    )
    async def test_a_cursor_the_listing_cannot_take_is_a_bad_query(
        self, shelf: Shelf, query: str
    ) -> None:
        given = await self.page(shelf, "fields=&limit=2")
        answer = await shelf.page_of(query.format(cursor=given.next_cursor))
        assert_problem(answer, 400, BAD_QUERY)
