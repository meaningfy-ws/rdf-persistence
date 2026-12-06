"""Steps of ``catalogue_stream.feature``: the NDJSON stream of an aggregate listing, over the generic API."""

import asyncio
import json
import re
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import Action, Page
from rdf_persistence.access.domain.generated.rp_access import Prohibition
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.core.domain.media import NDJSON, PROBLEM_JSON
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from tests.toy import dune, graph_of, toy_mapper
from tests.toy_service import (
    ADA,
    OMAR,
    RITA,
    TENANT_BODY,
    ToyService,
    body_of,
    dune_book,
    nesting_shelf,
    principal_of,
)
from tests.unit.api.listing_shelf import Shelf

pytestmark = pytest.mark.spec(
    "rp-catalogue", "A cursor walks a listing without repeating or skipping", "sorted by an enum"
)
SPEC_SCENARIOS = {
    "A stream holds every match in order": pytest.mark.spec(
        "rp-service-api", "A listing streams every match as NDJSON", "all fiction books"
    ),
    "A stream holds the slots asked for": pytest.mark.spec(
        "rp-service-api", "A listing streams every match as NDJSON", "chosen slots"
    ),
    "A stream of nothing is empty": pytest.mark.spec(
        "rp-catalogue", "The stream gives every match", "nothing matches"
    ),
    "A stream refuses what pages a listing": pytest.mark.spec(
        "rp-service-api", "A listing streams every match as NDJSON", "paging parameters"
    ),
    "A stream refuses a filter the listing refuses": pytest.mark.spec(
        "rp-service-api", "A listing streams every match as NDJSON", "a bad filter"
    ),
    "The stream equals the pages of a cursor walk": pytest.mark.spec(
        "rp-catalogue", "The stream gives every match", "the stream equals the cursor pages"
    ),
    "A store failure on the first page is a problem response": pytest.mark.spec(
        "rp-service-api",
        "A listing streams every match as NDJSON",
        "the database is gone before the first line",
    ),
    "A store failure after the first page aborts the stream": pytest.mark.spec(
        "rp-catalogue", "The stream gives every match", "the store fails mid-stream"
    ),
    "A route that is no aggregate listing refuses NDJSON": pytest.mark.spec(
        "rp-service-api",
        "A listing streams every match as NDJSON",
        "a collection's members in NDJSON",
    ),
    "A book the caller may not read is neither streamed nor walked": pytest.mark.spec(
        "rp-catalogue",
        "What the caller may not read is neither listed nor counted",
        "a hidden book in the stream",
    ),
    "A book of another library is neither streamed nor walked": pytest.mark.spec(
        "rp-catalogue",
        "What the caller may not read is neither listed nor counted",
        "another tenant's book",
    ),
    "An outsider is refused as a listing refuses it": pytest.mark.spec(
        "rp-catalogue", "What the caller may not read is neither listed nor counted", "an outsider"
    ),
    "A line separator in a label is escaped and reads back": pytest.mark.spec(
        "rp-catalogue", "The stream gives every match", "a label holds a line separator"
    ),
}

scenarios("catalogue_stream.feature")

LOGINS = {"Ada": ADA, "Rita": RITA, "Omar": OMAR}
ROUTES = {"the tenant listing": "/libraries", "the shelf's members": "{shelf}/members"}
BOOKS_AT_START = 5
BATCH = 50  # the books a commit holds
SEPARATED = "Line Separator"


class World:
    """One service with its five-book shelf, on one event loop, and what the last stream and walk answered."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        # A relay round on its timer would add a query between a stream's pages, where a failure is
        # armed by count; commits still wake it, and those rounds run during the steps that commit.
        self.service = ToyService(
            toolkit=ToolkitSettings(events=EventSettings(relay_interval_seconds=3600))
        )
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http: httpx.AsyncClient = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.shelf = self.loop.run_until_complete(Shelf.set_up(self.service, self.http))
        self.books = BOOKS_AT_START
        self.answer: httpx.Response | None = None  # the last stream, or the last refused read
        self.walk: list[httpx.Response] = []
        self.shelf_path = ""
        self.foreign = ""  # the IRI of the book of the second library

    def run[T](self, work) -> T:
        return self.loop.run_until_complete(work)

    def close(self) -> None:
        self.loop.run_until_complete(self.http.aclose())
        self.loop.run_until_complete(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    def stream(self, query: str, who: str = "Ada") -> httpx.Response:
        return self.run(self.shelf.page_of(query, LOGINS[who], Accept=NDJSON))

    def walked(self, query: str, who: str = "Ada") -> list[httpx.Response]:
        """The pages of ``query`` followed by their cursors; the one refusal if the first is refused."""
        pages = [self.run(self.shelf.page_of(query, LOGINS[who]))]
        while pages[-1].status_code == 200 and (cursor := pages[-1].json().get("next_cursor")):
            pages.append(self.run(self.shelf.page_of(f"{query}&cursor={cursor}", LOGINS[who])))
        return pages

    def lines(self) -> list[dict]:
        assert self.answer is not None, "a stream was read"
        return [json.loads(line) for line in self.answer.text.splitlines()]


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def _labels(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


def _walk_labels(pages: list[httpx.Response]) -> list[str]:
    return [item["label"] for page in pages for item in page.json()["items"]]


@given("Ada has a library with five books, three of genre fiction")
def _library(world: World) -> None:
    assert len(world.shelf.books) == BOOKS_AT_START, "the shelf holds five books"


@given("Ada's library holds 205 books")
def _more_books(world: World) -> None:
    async def make() -> None:
        """The books go in through a session, ``BATCH`` to a commit: a request each would take a minute."""
        kit, tenant = world.service.kit, world.shelf.tenant_iri
        async with kit.session(tenant, principal_of(ADA)) as session:
            work = UnitOfWork(session, toy_mapper())
            for number in range(205 - BOOKS_AT_START):
                iri = str(kit.iris.mint_aggregate(tenant, "book", "books"))
                book = dune(iri, chapters=0)
                book.label = f"Book {number:03}"
                work.add(book)
                if (number + 1) % BATCH == 0:
                    await work.commit()
            await work.commit()

    world.run(make())
    world.books = 205


@given(parsers.parse("the store fails on page {page:d} of the stream of the books"))
def _store_fails(world: World, page: int) -> None:
    """Arm the store to fail on that page's query: the pages' queries end the request's, as many as the pages."""
    store = world.service.store
    pages = -(-world.books // PAGE)
    queries = 0
    for _ in range(2):  # the second request is the one that holds no read an earlier one cached
        before = len(store.sent("query"))
        world.stream("")
        queries = len(store.sent("query")) - before
    store.on("query", StoreUnavailable("down"), after=queries - pages + page - 1)


@given(parsers.parse('Rita is prohibited from reading "{label}"'))
def _prohibited(world: World, label: str) -> None:
    ban = Prohibition(
        assignee=principal_of(RITA), target=graph_of(world.shelf.books[label]), action=Action.READ
    )
    world.run(world.shelf.grant(prohibitions=[ban]))


@given(parsers.parse('Ada has a second library with the book "{label}"'))
def _second_library(world: World, label: str) -> None:
    async def make() -> str:
        headers = world.shelf.headers(ADA)
        made = await world.http.post("/libraries", json=TENANT_BODY, headers=headers)
        created = await world.http.post(
            f"{made.headers['location']}/books", json=body_of(dune_book(label)), headers=headers
        )
        assert created.status_code == 201, created.text
        return str(created.json()["id"])

    world.foreign = world.run(make())


@given("Ada's library holds a book labelled with the line separator U+2028")
def _separator_book(world: World) -> None:
    created = world.run(
        world.http.post(
            f"{world.shelf.tenant}/books",
            json=body_of(dune_book(SEPARATED)),
            headers=world.shelf.headers(ADA),
        )
    )
    assert created.status_code == 201, created.text
    world.books += 1


@given("Ada has a shelf")
def _shelf(world: World) -> None:
    created = world.run(
        world.http.post(
            f"{world.shelf.tenant}/shelves",
            json=body_of(nesting_shelf("Shelf")),
            headers=world.shelf.headers(ADA),
        )
    )
    assert created.status_code == 201, created.text
    world.shelf_path = f"{world.shelf.tenant}/shelves/{created.json()['id'].rsplit('/', 1)[-1]}"


@when(parsers.re(r'(?P<who>Ada|Rita) streams the books with "(?P<query>[^"]*)"'))
def _stream(world: World, who: str, query: str) -> None:
    world.answer = world.stream(query, who)


@when(parsers.re(r'(?P<who>Ada|Rita) walks the book summaries by cursor with "(?P<query>[^"]*)"'))
def _walk(world: World, who: str, query: str) -> None:
    world.walk = world.walked(query, who)


@when(
    parsers.re(
        r'Ada reads (?P<route>the tenant listing|the shelf\'s members) accepting "(?P<accept>[^"]+)"'
    )
)
def _read_accepting(world: World, route: str, accept: str) -> None:
    path = ROUTES[route].format(shelf=world.shelf_path)
    world.answer = world.run(
        world.http.get(path, headers={**world.shelf.headers(ADA), "Accept": accept})
    )


@when(parsers.re(r"Omar (?P<read>streams|walks by cursor) the books in Ada's library"))
def _outsider(world: World, read: str) -> None:
    if read == "streams":
        world.answer = world.stream("", "Omar")
    else:
        world.answer = world.walked("fields=&limit=2", "Omar")[0]


def _refused(world: World, status: int) -> None:
    assert world.answer is not None, "a read was answered"
    assert world.answer.status_code == status, f"the status was {world.answer.text}"
    assert world.answer.headers["content-type"].startswith(PROBLEM_JSON), (
        "the answer is one problem, not a line of the stream"
    )


@then(parsers.parse("the answer is {status:d} and no line is sent"))
def _answer_without_lines(world: World, status: int) -> None:
    _refused(world, status)


@then(parsers.parse('the answer is {status:d} with the media type "{media}"'))
def _answer_as(world: World, status: int, media: str) -> None:
    assert world.answer is not None, "a stream was read"
    assert (world.answer.status_code, world.answer.headers["content-type"].split(";")[0]) == (
        status,
        media,
    ), "the status and the media type of the stream"


@then(parsers.parse("the stream holds {labels}, in that order"))
def _holds(world: World, labels: str) -> None:
    assert [line["label"] for line in world.lines()] == _labels(labels), "the stream's labels"


@then(parsers.parse("the stream holds {labels}, in IRI order"))
def _holds_by_iri(world: World, labels: str) -> None:
    assert [line["label"] for line in world.lines()] == world.shelf.by_iri(*_labels(labels)), (
        "the stream's labels, in the order of their IRIs"
    )


@then(parsers.parse("the walk holds {labels}, in IRI order"))
def _walk_holds_by_iri(world: World, labels: str) -> None:
    assert _walk_labels(world.walk) == world.shelf.by_iri(*_labels(labels)), (
        "the labels of the pages of the walk, in the order of their IRIs"
    )


@then("the stream holds one line per book, the separator written as an escape")
def _one_line_per_book(world: World) -> None:
    assert world.answer is not None, "a stream was read"
    raw = world.answer.content
    assert b"\xe2\x80\xa8" not in raw, "U+2028 is not written raw"
    assert b"\\u2028" in raw, "U+2028 is written as its escape"
    assert len(raw.split(b"\n")) - 1 == world.books, "one line per book"


@then("the book's line parses to its label with the separator")
def _separator_reads_back(world: World) -> None:
    assert SEPARATED in [line["label"] for line in world.lines()], "the label reads back equal"


@then("the stream holds nothing")
def _holds_nothing(world: World) -> None:
    assert world.lines() == [], "the stream holds no line"


@then(parsers.re(r"each line holds exactly (?P<keys>.+)"))
def _line_keys(world: World, keys: str) -> None:
    lines = world.lines()
    assert lines, "the stream holds a line"
    assert [set(line) for line in lines] == [set(_labels(keys))] * len(lines), (
        "each line holds the identity, the label and the slots asked for, and no other key"
    )


@then(
    parsers.parse(
        "the stream holds {count:d} lines, equal to the concatenation of the {pages:d} pages"
    )
)
def _equals_walk(world: World, count: int, pages: int) -> None:
    walked = [item for page in world.walk for item in Page.model_validate(page.json()).items]
    assert len(world.walk) == pages, "the walk takes as many pages"
    assert len(world.lines()) == count, "the stream holds every book"
    assert world.lines() == walked, "the stream is the pages' items, in the same order"


@then("the stream holds the 200 lines of the first page and no line reports an error")
def _cut_stream(world: World) -> None:
    lines = world.lines()
    assert len(lines) == PAGE, "the first page was sent"
    assert all({"iri", "label"} <= set(line) and "error" not in line for line in lines), (
        "each line is a summary, none a report of the failure"
    )


@then(parsers.re(r'"(?P<label>[^"]+)" is nowhere in the stream or the walk'))
def _nowhere(world: World, label: str) -> None:
    assert world.answer is not None, "a stream was read"
    iri = world.shelf.books.get(label) or world.foreign
    texts = [world.answer.text, *(page.text for page in world.walk)]
    assert all(label not in text and iri not in text for text in texts), (
        f"neither the label nor the IRI of {label} is in an answer"
    )
