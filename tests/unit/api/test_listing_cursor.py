"""A listing, summary or full body, pages by cursor over the router and the fakes (catalogue-port D-11,
Q-18; typed-ts-client DD-11).

Read-only, so one service and one shelf of five books serve the whole class, as in
``test_listing_routes_read.py``. Class decorators, not a module ``pytestmark`` (pytest.ini forbids it).
"""

from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio

from rdf_persistence import Page
from rdf_persistence.core.domain.media import JSON_LD
from tests.toy_service import ToyService, assert_problem
from tests.unit.api.listing_shelf import Shelf

pytestmark = pytest.mark.spec(
    "rp-catalogue", "A cursor walks a listing without repeating or skipping", confidence="medium"
)

CLASS_LOOP = "class"
BAD_QUERY = "bad-query"
FULL_BODY = "chapters"  # a slot a full body holds and the default summary does not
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
        "rp-service-api", "A listing sorts by an aggregate's creation and modification times"
    )
    @pytest.mark.parametrize(
        "query",
        [
            "fields=&sort=-created&limit=2",
            "sort=-created&limit=2",
            "fields=created&sort=-created&limit=2",
        ],
        ids=["summary", "full-body", "summary-with-the-stamp"],
    )
    async def test_a_cursor_walk_by_the_creation_time_holds_every_book_once_newest_first(
        self, shelf: Shelf, query: str
    ) -> None:  # TC-6: by cursor
        pages, walked = await self.labels_by_cursor(shelf, query)
        assert [len(p.items) for p in pages] == [2, 2, 1], "b5, b4; b3, b2; b1"
        assert walked == ["Beloved", "Candide", "Ulysses", "Emma", "Dune"], (
            "newest first, none repeated or skipped"
        )

    @pytest.mark.spec(
        "rp-service-api", "A listing pages by cursor", "a full-body listing has no cursor"
    )
    async def test_the_last_page_of_a_full_body_listing_carries_no_cursor(
        self, shelf: Shelf
    ) -> None:
        answer = (await shelf.page_of("limit=5")).json()
        assert [i["label"] for i in answer["items"]] == shelf.by_iri(*IRI_ORDER), "b1 to b5"
        assert all(FULL_BODY in item for item in answer["items"]), "each as its full body"
        assert "next_cursor" not in answer, "the last page carries no cursor"

    @pytest.mark.spec(
        "rp-service-api", "A listing pages by cursor", "a cursor on a full-body listing"
    )
    async def test_two_full_body_pages_by_cursor_hold_every_book_once_and_say_where_they_sit(
        self, shelf: Shelf
    ) -> None:
        first, second = (await self.labels_by_cursor(shelf, "limit=3"))[0]
        by_iri = shelf.by_iri(*IRI_ORDER)
        assert [i["label"] for i in first.items] == by_iri[:3], "the first page, in IRI order"
        assert first.next_cursor, "more follow, so the first page carries a cursor"
        assert [i["label"] for i in second.items] == by_iri[3:], "the second page holds the rest"
        assert all(FULL_BODY in i for i in [*first.items, *second.items]), "as full bodies"
        assert second.next_cursor is None, "the last page carries no cursor"
        assert (second.total, second.offset) == (5, 3), (
            "a cursor page counts the listing and sits after 3"
        )

    @pytest.mark.spec(
        "rp-service-api", "A listing pages by cursor", "a cursor on a full-body listing"
    )
    async def test_a_full_body_cursor_serves_the_json_ld_page_too(self, shelf: Shelf) -> None:
        first = await self.page(shelf, "limit=3")
        first_ld = await shelf.page_of("limit=3", Accept=JSON_LD)
        assert first_ld.json().get("next_cursor") == first.next_cursor, (
            "one plan: the JSON-LD page gives the JSON page's cursor"
        )
        answer = await shelf.page_of(f"limit=3&cursor={first.next_cursor}", Accept=JSON_LD)
        assert answer.status_code == 200, answer.text
        second = answer.json()
        assert len(second["items"]) == 2, "b4 and b5: one plan, one cursor for both types"
        assert (second["total"], second["offset"]) == (5, 3), (
            "the JSON-LD cursor page counts the listing and sits after 3"
        )
        assert "next_cursor" not in second, "the last JSON-LD page carries no cursor"

    @pytest.mark.spec(
        "rp-catalogue",
        "A cursor walks a listing without repeating or skipping",
        "a full-body walk sorted by a slot",
    )
    async def test_a_full_body_walk_sorted_by_a_slot_holds_every_book_once_in_the_pages_order(
        self, shelf: Shelf
    ) -> None:
        pages, walked = await self.labels_by_cursor(shelf, "limit=2&sort=-label")
        assert walked == await shelf.labels("limit=5&sort=-label"), "the one page's order"
        assert sorted(walked) == sorted(IRI_ORDER), "every book, none twice"
        assert all(FULL_BODY in i for page in pages for i in page.items), "as full bodies"

    @pytest.mark.spec(
        "rp-service-api", "A listing pages by cursor", "a cursor of the other kind of listing"
    )
    @pytest.mark.parametrize(
        ("giving", "taking"),
        [("fields=&limit=2", "limit=2"), ("limit=2", "fields=&limit=2")],
        ids=["summary-to-full-body", "full-body-to-summary"],
    )
    async def test_a_cursor_of_the_other_kind_of_listing_is_a_bad_query(
        self, shelf: Shelf, giving: str, taking: str
    ) -> None:
        given = await self.page(shelf, giving)
        assert given.next_cursor, "the giving listing has more pages"
        assert_problem(await shelf.page_of(f"{taking}&cursor={given.next_cursor}"), 400, BAD_QUERY)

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
            "fields=&cursor={cursor}&offset=2",
            "fields=&cursor=abc",
            "fields=&genre=nonfiction&cursor={cursor}",
            "fields=isbn&cursor={cursor}",
            "fields=created&cursor={cursor}",
            "fields=&sort=label&cursor={cursor}",
            "limit=2&genre=nonfiction&cursor={full}",
        ],
        ids=[
            "with-an-offset",
            "made-up",
            "other-filter",
            "other-fields",
            "other-stamps",
            "other-sort",
            "full-body-other-filter",
        ],
    )
    async def test_a_cursor_the_listing_cannot_take_is_a_bad_query(
        self, shelf: Shelf, query: str
    ) -> None:
        given = await self.page(shelf, "fields=&limit=2")
        full = await self.page(shelf, "limit=2")
        answer = await shelf.page_of(query.format(cursor=given.next_cursor, full=full.next_cursor))
        assert_problem(answer, 400, BAD_QUERY)
