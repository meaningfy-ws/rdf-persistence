"""Steps of ``catalogue_search.feature``: the search across types, over the generic API."""

import asyncio
import re
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import Action
from rdf_persistence.access.domain.generated.rp_access import Grant, Prohibition
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.core.domain.media import JSON, PROBLEM_JSON
from tests.toy import graph_of
from tests.toy_service import (
    ADA,
    OMAR,
    RITA,
    TENANT_BODY,
    ToyService,
    assert_problem,
    body_of,
    dune_book,
    principal_of,
)
from tests.unit.api.listing_shelf import Shelf

ROUTE = "The router serves a search across types"
FINDS = "Search finds aggregates by the words in their text"
FRESH = "Search sees every commit that returned"
REFUSES = "The search route refuses a bad query"
JSON_ONLY = "The search route answers JSON, and only to a caller with a grant"
HIDES = "Search leaves out what the caller may not read"
SPEC_SCENARIOS = {
    "A search answers the book and then the pamphlet with their wire keys": pytest.mark.spec(
        "rp-service-api", ROUTE, "a search across books and pamphlets"
    ),
    "A page that reaches past the first 1,000 matches is refused": pytest.mark.spec(
        "rp-service-api", REFUSES, "a window too deep"
    ),
    "A language that is no tag is refused": pytest.mark.spec(
        "rp-service-api", REFUSES, "not a language tag"
    ),
    "A request outside the route's rules is refused": pytest.mark.spec("rp-service-api", ROUTE),
    "A search is JSON only": pytest.mark.spec("rp-service-api", JSON_ONLY, "JSON only"),
    "A tenant whose database is gone or a store that is down is answered as a listing is": (
        pytest.mark.spec("rp-service-api", ROUTE)
    ),
    "An outsider is refused as a listing refuses it": pytest.mark.spec("rp-service-api", ROUTE),
    "A reader who may not read the library is forbidden": pytest.mark.spec("rp-service-api", ROUTE),
    "A book the caller may not read is not answered and nothing is counted": pytest.mark.spec(
        "rp-catalogue", HIDES, "a hidden book in the search"
    ),
    "A book of another library is not answered": pytest.mark.spec(
        "rp-catalogue", HIDES, "another tenant's book"
    ),
    "A description replaced is found at once": pytest.mark.spec(
        "rp-catalogue", FRESH, "a search right after a write"
    ),
}

scenarios("catalogue_search.feature")

LOGINS = {"Ada": ADA, "Rita": RITA, "Omar": OMAR}
WIRE_KEYS = {"iri", "type", "rp_path", "id", "label"}


class World:
    """One service with an empty library of Ada's (Rita reads it), on one event loop, and the searches answered."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http: httpx.AsyncClient = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.shelf = Shelf(self.service, self.http)
        self.loop.run_until_complete(self._open_library())
        self.answers: list[httpx.Response] = []  # the last one is the current

    async def _open_library(self) -> None:
        made = await self.http.post("/libraries", json=TENANT_BODY, headers=self.shelf.headers())
        self.shelf.tenant, self.shelf.tenant_iri = made.headers["location"], made.json()["id"]
        reader = Grant(assignee=principal_of(RITA), target=self.shelf.tenant_iri, role="reader")
        await self.shelf.grant(reader)

    def run[T](self, work) -> T:
        return self.loop.run_until_complete(work)

    def close(self) -> None:
        self.loop.run_until_complete(self.http.aclose())
        self.loop.run_until_complete(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    @property
    def answer(self) -> httpx.Response:
        assert self.answers, "a search was sent"
        return self.answers[-1]

    def send(self, query: str, who: str = "Ada", **headers: str) -> httpx.Response:
        """``GET rp-search`` with ``query`` as the query string, kept as the current answer."""
        sent = self.run(
            self.http.get(
                f"{self.shelf.tenant}/rp-search?{query}",
                headers={**self.shelf.headers(LOGINS[who]), **headers},
            )
        )
        self.answers.append(sent)
        return sent

    def create(self, rp_path: str, body: dict, tenant: str | None = None) -> str:
        created = self.run(
            self.http.post(
                f"{tenant or self.shelf.tenant}/{rp_path}",
                json=body,
                headers=self.shelf.headers(ADA),
            )
        )
        assert created.status_code == 201, created.text
        return str(created.json()["id"])

    def items(self, answer: httpx.Response | None = None) -> list[dict]:
        answer = answer or self.answer
        assert answer.status_code == 200, answer.text
        return answer.json()["items"]


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def _texts(listed: str) -> list[str]:
    return re.findall(r'"([^"]+)"', listed)


def _book(label: str, description: str) -> dict:
    return {**body_of(dune_book(label)), "description": description}


@given("Ada has an empty library")
def _library(world: World) -> None:
    assert world.shelf.tenant, "the library is made"


@given(parsers.parse('Ada has a book "{label}" described "{description}"'))
def _book_described(world: World, label: str, description: str) -> None:
    world.shelf.books[label] = world.create("books", _book(label, description))


@given(parsers.parse('Ada has a pamphlet "{label}" described "{description}"'))
def _pamphlet(world: World, label: str, description: str) -> None:
    world.create("pamphlets", {"label": label, "description": description})


@given(parsers.parse('Rita is prohibited from reading "{label}"'))
def _prohibited(world: World, label: str) -> None:
    ban = Prohibition(
        assignee=principal_of(RITA), target=graph_of(world.shelf.books[label]), action=Action.READ
    )
    world.run(world.shelf.grant(prohibitions=[ban]))


@given("Rita is prohibited from reading the library")
def _prohibited_library(world: World) -> None:
    ban = Prohibition(
        assignee=principal_of(RITA), target=world.shelf.tenant_iri, action=Action.READ
    )
    world.run(world.shelf.grant(prohibitions=[ban]))


@given(parsers.parse('Ada has a second library with the book "{label}"'))
def _second_library(world: World, label: str) -> None:
    async def make() -> str:
        made = await world.http.post(
            "/libraries", json=TENANT_BODY, headers=world.shelf.headers(ADA)
        )
        return made.headers["location"]

    world.create("books", _book(label, "d"), tenant=world.run(make()))


@given("the tenant's database is dropped")
def _dropped(world: World) -> None:
    kit = world.service.kit
    world.run(world.service.store.drop_dataset(kit.tenancy.database_of(world.shelf.tenant_iri)))


@given("the tenant's store is down")
def _store_down(world: World) -> None:
    world.service.store.on("query", StoreUnavailable("down"), times=1000)


@when(parsers.parse('Ada replaces the description of "{label}" with "{description}"'))
def _replace(world: World, label: str, description: str) -> None:
    url = world.shelf.books[label]
    path = f"{world.shelf.tenant}/books/{url.rsplit('/', 1)[1]}"
    headers = world.shelf.headers(ADA)
    current = world.run(world.http.get(path, headers=headers))
    put = world.run(
        world.http.put(
            path,
            json={**current.json(), "description": description},
            headers={**headers, "If-Match": current.headers["etag"]},
        )
    )
    assert put.status_code in (200, 204), put.text


@when(parsers.re(r'(?P<who>Ada|Rita|Omar) searches "(?P<text>[^"]+)"$'))
def _search(world: World, who: str, text: str) -> None:
    world.send(f"text={text.replace(' ', '%20')}", who)


@when(parsers.parse('{who} searches "{text}" with the limit {limit:d}'))
def _search_limited(world: World, who: str, text: str, limit: int) -> None:
    world.send(f"text={text}&limit={limit}", who)


@when(parsers.parse('Ada searches "{text}" accepting "{accept}"'))
def _search_accepting(world: World, text: str, accept: str) -> None:
    world.send(f"text={text}", Accept=accept)


@when(parsers.re(r'Ada sends the search query "(?P<query>[^"]*)"'))
def _send(world: World, query: str) -> None:
    world.send(query)


@then(parsers.parse('the answer is {status:d} with the media type "{media}"'))
def _answer_as(world: World, status: int, media: str) -> None:
    assert (world.answer.status_code, world.answer.headers["content-type"].split(";")[0]) == (
        status,
        media,
    ), f"the status and the media type: {world.answer.text}"


@then(parsers.re(r"the answer is (?P<status>\d{3}) (?P<problem>[a-z-]+)$"))
def _problem(world: World, status: str, problem: str) -> None:
    assert_problem(world.answer, int(status), problem)


@then("the answer is 404 and the same as Omar's listing of the books")
def _outsider(world: World) -> None:
    listing = world.run(world.shelf.page_of("", OMAR))
    assert (world.answer.status_code, world.answer.json()) == (
        404,
        listing.json(),
    ), "the search is refused as a listing of the same library is"
    assert world.answer.headers["content-type"].startswith(PROBLEM_JSON), "one problem"


@then(parsers.parse("the items are {labels}, in that order"))
def _items(world: World, labels: str) -> None:
    assert [item["label"] for item in world.items()] == _texts(labels), "the labels of the items"


@then("the items are nothing")
def _no_items(world: World) -> None:
    assert world.items() == [], "no item"


@then(parsers.re(r"each item holds exactly (?P<keys>.+)"))
def _item_keys(world: World, keys: str) -> None:
    assert sorted(WIRE_KEYS) == sorted(_texts(keys)), "the scenario names the wire keys"
    assert [set(item) for item in world.items()] == [WIRE_KEYS] * len(world.items()), (
        "each item holds the identity, the type, the path and the label"
    )


@then(parsers.parse('the answer holds exactly "{key}"'))
def _body_keys(world: World, key: str) -> None:
    assert set(world.answer.json()) == {key}, "no total, no hidden_count, no next_offset"


@then(parsers.parse('each answer holds exactly "{key}", and its items are "{label}"'))
def _each_answer(world: World, key: str, label: str) -> None:
    for answer in world.answers[-2:]:
        assert set(answer.json()) == {key}, "no total, no hidden_count, no next_offset"
        assert [item["label"] for item in world.items(answer)] == [label], "the one visible book"


@then(parsers.parse('"{label}" is nowhere in the answers'))
def _nowhere(world: World, label: str) -> None:
    iri = world.shelf.books[label]
    for answer in world.answers:
        assert label not in answer.text, f"the label of {label} is not answered"
        assert iri not in answer.text, f"the IRI of {label} is not answered"
        assert answer.headers["content-type"].startswith(JSON), "an answer, not a problem"
