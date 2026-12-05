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
from rdf_persistence.core.domain.exceptions import NotFound
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import graph_of
from tests.toy_service import (
    ADA,
    OMAR,
    RITA,
    TENANT_BODY,
    ToyService,
    body_of,
    dune_book,
    principal_of,
)
from tests.unit.api.listing_shelf import Shelf

pytestmark = pytest.mark.spec(
    "rp-service-api", "A listing takes any of several IRIs", confidence="medium"
)
SPEC_SCENARIOS = {
    "A paged, filtered and sorted listing": pytest.mark.spec(
        "rp-catalogue",
        "Reads that find aggregates go through the Catalogue",
        "a paged, filtered and sorted listing",
    ),
    "A listing takes any of several IRIs": pytest.mark.spec(
        "rp-service-api", "A listing takes any of several IRIs", "three books by IRI"
    ),
    "A listing leaves out an IRI the caller may not read": pytest.mark.spec(
        "rp-service-api", "A listing takes any of several IRIs", "a hidden IRI"
    ),
    "A listing refuses an id that is not an IRI": pytest.mark.spec(
        "rp-service-api", "A listing takes any of several IRIs", "not an IRI"
    ),
    "A listing takes fifty distinct IRIs and no more": pytest.mark.spec(
        "rp-service-api", "A listing takes any of several IRIs", "too many IRIs"
    ),
    "A listing neither shows nor counts a book the caller may not read": pytest.mark.spec(
        "rp-catalogue", "Reads that find aggregates go through the Catalogue"
    ),
    "A read by slot value leaves out a book the caller may not read": pytest.mark.spec(
        "rp-catalogue",
        "What the caller may not read is neither listed nor counted",
        "a hidden book by slot value",
    ),
    "A book of another library is not answered": pytest.mark.spec(
        "rp-catalogue",
        "What the caller may not read is neither listed nor counted",
        "another tenant's book",
    ),
    "An outsider is refused": pytest.mark.spec(
        "rp-catalogue", "What the caller may not read is neither listed nor counted", "an outsider"
    ),
    "A page of summaries with two slots": pytest.mark.spec(
        "rp-service-api",
        "A listing answers summaries on request",
        "a page of book summaries with two slots",
    ),
    "A class that marks no summary slot answers its identity and label": pytest.mark.spec(
        "rp-service-api",
        "A listing answers summaries on request",
        "the default summary of a class that marks none",
    ),
    "A class answers the summary slots it marks": pytest.mark.spec(
        "rp-service-api", "A listing answers summaries on request", "the class's own summary slots"
    ),
    "A subclass's own slot is in the summary of its own items only": pytest.mark.spec(
        "rp-service-api", "A listing answers summaries on request", "a subclass's own slot"
    ),
    "A listing refuses a summary it cannot give": pytest.mark.spec(
        "rp-service-api", "A listing answers summaries on request", "summaries in JSON-LD"
    ),
    "A listing by IRI answers summaries on request": pytest.mark.spec(
        "rp-service-api", "A listing takes any of several IRIs", "summaries by IRI"
    ),
    "A summary listing neither shows nor counts a book the caller may not read": pytest.mark.spec(
        "rp-catalogue",
        "What the caller may not read is neither listed nor counted",
        "a hidden book in a summary listing",
    ),
    "A summary listing holds no book of another library": pytest.mark.spec(
        "rp-catalogue",
        "What the caller may not read is neither listed nor counted",
        "another tenant's book",
    ),
}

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
        self.given: list[str] = []  # the labels the kit's read by slot value gave
        self.refused = False
        self.foreign: dict[str, str] = {}  # label -> IRI of a book of the second library
        self.problem: dict = {}  # the problem the last request was refused with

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


@when(parsers.re(r'(?P<who>Ada|Rita) lists the books with "(?P<query>[^"]*)"'))
def _list(world: World, who: str, query: str) -> None:
    answer = world.loop.run_until_complete(world.shelf.page_of(query, _login(who)))
    assert answer.status_code == 200, answer.text
    world.page = Page.model_validate(answer.json())


def _login(who: str) -> str:
    return {"Ada": ADA, "Rita": RITA, "Omar": OMAR}[who]


async def _by_slot_value(world: World, who: str, author: str) -> None:
    """The kit's read by slot value, as ``who``: the labels it gives, or the refusal."""
    kit = world.service.kit
    tenant_id = world.shelf.tenant_iri.rsplit("/", 1)[-1]
    try:
        checked = await kit.require(
            world.shelf.headers(_login(who))["Authorization"], tenant_id, Action.READ
        )
        world.given = [b.label async for b in kit.aggregates_with(checked, Book, authors=author)]
    except NotFound:
        world.refused = True


@when(parsers.re(r'(?P<who>Ada|Rita) reads the books whose authors hold "(?P<author>[^"]+)"'))
@when(
    parsers.re(
        r'(?P<who>Ada) reads the books of the first library whose authors hold "(?P<author>[^"]+)"'
    )
)
def _read_by_slot_value(world: World, who: str, author: str) -> None:
    world.loop.run_until_complete(_by_slot_value(world, who, author))


@given(parsers.parse('Ada has a second library with the book "{label}" by "{author}"'))
def _second_library(world: World, label: str, author: str) -> None:
    async def make() -> str:
        headers = world.shelf.headers(ADA)
        made = await world.http.post("/libraries", json=TENANT_BODY, headers=headers)
        book = dune_book(label).model_copy(update={"authors": [author]})
        created = await world.http.post(
            f"{made.headers['location']}/books", json=body_of(book), headers=headers
        )
        assert created.status_code == 201, created.text
        return str(created.json()["id"])

    world.foreign[label] = world.loop.run_until_complete(make())


@when(
    parsers.re(
        r'Ada lists the books of the first library by the IRI of "(?P<label>[^"]+)"(?: with "(?P<query>[^"]*)")?'
    )
)
def _list_foreign(world: World, label: str, query: str | None) -> None:
    answer = world.loop.run_until_complete(
        world.shelf.page_of(_by_iris([world.foreign[label]], query or ""), ADA)
    )
    assert answer.status_code == 200, answer.text
    world.page = Page.model_validate(answer.json())


@when(parsers.re(r"Omar (?P<read>.+) in Ada's library"))
def _outsider_reads(world: World, read: str) -> None:
    if read.startswith("reads the books whose authors hold"):
        author = re.findall(r'"([^"]+)"', read)[0]
        world.loop.run_until_complete(_by_slot_value(world, "Omar", author))
        return
    iris = [_iri_of(world, label) for label in re.findall(r'"([^"]+)"', read)]
    query = _by_iris(iris, "fields=" if read == "lists the book summaries" else "")
    answer = world.loop.run_until_complete(world.shelf.page_of(query, OMAR))
    world.refused = answer.status_code == 404
    if answer.status_code == 200:
        world.page = Page.model_validate(answer.json())


@then(parsers.parse("the books given are {labels}"))
def _given(world: World, labels: str) -> None:
    expected = [] if labels == "none" else re.findall(r'"([^"]+)"', labels)
    assert world.given == expected, "the labels the kit gave, in IRI order"


@then("the page holds nothing")
def _holds_nothing(world: World) -> None:
    assert world.page is not None, "a page was read"
    assert (world.page.items, world.page.total) == ([], 0), "no item, and none counted"


@then("the read is refused and nothing is answered")
def _refused(world: World) -> None:
    assert world.refused, "the read was refused as a listing of the library is"
    assert world.given == [], "the kit gave no book"
    assert world.page is None, "no page was answered"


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


@when("Ada lists the books by the IRI of her library")
def _list_by_library_iri(world: World) -> None:
    """The library is a stored aggregate of another class than Book."""
    answer = world.loop.run_until_complete(
        world.shelf.page_of(_by_iris([world.shelf.tenant_iri]), ADA)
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


async def _create(world: World, rp_path: str, body: dict) -> str:
    """The IRI of the aggregate Ada creates at ``rp_path`` of the first library."""
    created = await world.http.post(
        f"{world.shelf.tenant}/{rp_path}", json=body, headers=world.shelf.headers(ADA)
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


@given(parsers.parse('Ada has the magazine "{label}" and a loan "L1" of it described "{text}"'))
def _loan(world: World, label: str, text: str) -> None:
    async def make() -> None:
        magazine = await _create(world, "magazines", {"label": label, "description": "d"})
        body = {"label": "L1", "description": text, "lends": magazine}
        await _create(world, "loans", body)

    world.loop.run_until_complete(make())


@given(
    parsers.parse(
        'Ada has the magazine "{plain}" and a special issue "{special}" of the theme "{theme}"'
    )
)
def _special_issue(world: World, plain: str, special: str, theme: str) -> None:
    async def make() -> None:
        await _create(world, "magazines", {"label": plain, "description": "d"})
        issue = {"label": special, "description": "d", "type": "SpecialIssue", "theme": theme}
        await _create(world, "magazines", issue)

    world.loop.run_until_complete(make())


@when(parsers.re(r'Ada lists the (?P<rp_path>loans|magazines) with "(?P<query>[^"]*)"'))
def _list_of(world: World, rp_path: str, query: str) -> None:
    path = f"{world.shelf.tenant}/{rp_path}?{query}"
    answer = world.loop.run_until_complete(world.http.get(path, headers=world.shelf.headers(ADA)))
    assert answer.status_code == 200, answer.text
    world.page = Page.model_validate(answer.json())


@when(parsers.parse('Ada requests the books with "{query}" accepting "{accept}"'))
def _request(world: World, query: str, accept: str) -> None:
    answer = world.loop.run_until_complete(world.shelf.page_of(query, ADA, Accept=accept))
    world.status = answer.status_code
    world.problem = answer.json()


@then(parsers.parse('the problem names "{named}"'))
def _problem_names(world: World, named: str) -> None:
    assert named in world.problem["detail"], f"the problem names {named}: {world.problem}"


@then(parsers.parse("the page holds {count:d} items"))
def _holds_count(world: World, count: int) -> None:
    assert world.page is not None, "a page was read"
    assert len(world.page.items) == count, "the page holds as many items as the limit allows"


@then(parsers.re(r"each item holds exactly (?P<keys>.+)"))
def _item_keys(world: World, keys: str) -> None:
    assert world.page is not None, "a page was read"
    expected = re.findall(r'"([^"]+)"', keys)
    assert world.page.items, "the page holds an item"
    assert [set(item) for item in world.page.items] == [set(expected)] * len(world.page.items), (
        "each item holds the identity, the label and the slots asked for, and no other key"
    )


def _item(world: World, label: str) -> dict:
    assert world.page is not None, "a page was read"
    return next(item for item in world.page.items if item["label"] == label)


@then(parsers.parse('the item "{label}" holds the theme "{theme}"'))
def _has_theme(world: World, label: str, theme: str) -> None:
    assert _item(world, label)["theme"] == theme, "the subclass's own slot is shown"


@then(parsers.parse('the item "{label}" holds no theme'))
def _has_no_theme(world: World, label: str) -> None:
    assert "theme" not in _item(world, label), "an item without a value omits the slot"
