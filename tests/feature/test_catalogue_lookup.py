"""Steps of ``catalogue_lookup.feature``: the lookup across types, over the generic API."""

import asyncio
import re
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import Action
from rdf_persistence.access.domain.generated.rp_access import Prohibition
from rdf_persistence.core.domain.media import JSON, PROBLEM_JSON
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from tests.toy import dune, graph_of, toy_mapper
from tests.toy_service import (
    ADA,
    OMAR,
    RITA,
    TENANT_BODY,
    ToyService,
    assert_problem,
    body_of,
    dune_book,
    nesting_shelf,
    principal_of,
)
from tests.unit.api.listing_shelf import Shelf

pytestmark = pytest.mark.spec(
    "rp-catalogue",
    "What the caller may not read is neither listed nor counted",
    "another tenant's book",
)
SPEC_SCENARIOS = {
    "A lookup answers the book and then the author with their wire keys": pytest.mark.spec(
        "rp-service-api",
        "The router serves a lookup across types",
        "a lookup across books and authors",
    ),
    "A repeated type narrows the lookup to those types": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "narrowed to two types"
    ),
    "A text outside 1 to 200 characters is refused": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "an empty text"
    ),
    "A text of 201 characters is refused and one of 200 is answered": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "a text too long"
    ),
    "A type that is no served path is refused naming it": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "an unknown type"
    ),
    "A limit outside 1 to 200 or not a number is refused": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "a limit out of range"
    ),
    "A lookup answers the first 20 when no limit is given": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "the default limit"
    ),
    "A lookup is JSON only": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "a lookup in JSON-LD"
    ),
    "An outsider is refused as a listing refuses it": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "an outsider"
    ),
    "A book the caller may not read is not answered and nothing is counted": pytest.mark.spec(
        "rp-service-api", "The router serves a lookup across types", "a hidden match"
    ),
}

scenarios("catalogue_lookup.feature")

LOGINS = {"Ada": ADA, "Rita": RITA, "Omar": OMAR}
WIRE_KEYS = {"iri", "type", "rp_path", "id", "label"}


class World:
    """One service with its five-book shelf, on one event loop, and what the last lookups answered."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http: httpx.AsyncClient = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.shelf = self.loop.run_until_complete(Shelf.set_up(self.service, self.http))
        self.answers: list[
            httpx.Response
        ] = []  # every lookup answered, the last one is the current

    def run[T](self, work) -> T:
        return self.loop.run_until_complete(work)

    def close(self) -> None:
        self.loop.run_until_complete(self.http.aclose())
        self.loop.run_until_complete(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    @property
    def answer(self) -> httpx.Response:
        assert self.answers, "a lookup was sent"
        return self.answers[-1]

    def send(self, query: str, who: str = "Ada", **headers: str) -> httpx.Response:
        """``GET rp-lookup`` with ``query`` as the query string, kept as the current answer."""
        sent = self.run(
            self.http.get(
                f"{self.shelf.tenant}/rp-lookup?{query}",
                headers={**self.shelf.headers(LOGINS[who]), **headers},
            )
        )
        self.answers.append(sent)
        return sent

    def create(self, rp_path: str, body: dict) -> str:
        created = self.run(
            self.http.post(
                f"{self.shelf.tenant}/{rp_path}", json=body, headers=self.shelf.headers(ADA)
            )
        )
        assert created.status_code == 201, created.text
        return str(created.json()["id"])

    def items(self) -> list[dict]:
        assert self.answer.status_code == 200, self.answer.text
        return self.answer.json()["items"]


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def _texts(listed: str) -> list[str]:
    return re.findall(r'"([^"]+)"', listed)


@given("Ada has a library with five books, three of genre fiction")
def _library(world: World) -> None:
    assert len(world.shelf.books) == 5, "the shelf holds five books"


@given(parsers.parse('Ada has an author "{label}"'))
def _author(world: World, label: str) -> None:
    world.create("authors", {"label": label, "description": "d"})


@given(parsers.parse('Ada has a shelf "{label}"'))
def _shelf(world: World, label: str) -> None:
    world.create("shelves", body_of(nesting_shelf(label)))


@given(parsers.parse('Ada has a book "{label}"'))
def _book(world: World, label: str) -> None:
    world.shelf.books[label] = world.create("books", body_of(dune_book(label)))


@given(parsers.parse('Ada\'s library holds {count:d} more books labelled from "{first}"'))
def _more_books(world: World, count: int, first: str) -> None:
    prefix = first.rsplit(" ", 1)[0]

    async def make() -> None:
        """The books go in through a session, in one commit: a request each is slow."""
        kit, tenant = world.service.kit, world.shelf.tenant_iri
        async with kit.session(tenant, principal_of(ADA)) as session:
            work = UnitOfWork(session, toy_mapper())
            for number in range(count):
                book = dune(str(kit.iris.mint_aggregate(tenant, "book", "books")), chapters=0)
                book.label = f"{prefix} {number:02}"
                work.add(book)
            await work.commit()

    world.run(make())


@given(parsers.parse('Rita is prohibited from reading "{label}"'))
def _prohibited(world: World, label: str) -> None:
    ban = Prohibition(
        assignee=principal_of(RITA), target=graph_of(world.shelf.books[label]), action=Action.READ
    )
    world.run(world.shelf.grant(prohibitions=[ban]))


@given(parsers.parse('Ada has a second library with the book "{label}"'))
def _second_library(world: World, label: str) -> None:
    async def make() -> None:
        headers = world.shelf.headers(ADA)
        made = await world.http.post("/libraries", json=TENANT_BODY, headers=headers)
        created = await world.http.post(
            f"{made.headers['location']}/books", json=body_of(dune_book(label)), headers=headers
        )
        assert created.status_code == 201, created.text

    world.run(make())


@when(parsers.re(r'(?P<who>Ada|Rita|Omar) looks up "(?P<text>[^"]+)"$'))
def _look_up(world: World, who: str, text: str) -> None:
    world.send(f"text={text}", who)


@when(parsers.parse('Ada looks up "{text}" in the types {types}'))
def _look_up_in(world: World, text: str, types: str) -> None:
    world.send(f"text={text}&" + "&".join(f"type={name}" for name in _texts(types)))


@when(parsers.parse('Ada looks up "{text}" accepting "{accept}"'))
def _look_up_accepting(world: World, text: str, accept: str) -> None:
    world.send(f"text={text}", Accept=accept)


@when(parsers.re(r'Ada sends the lookup query "(?P<query>[^"]*)"'))
def _send(world: World, query: str) -> None:
    world.send(query)


@when(parsers.parse("Ada looks up a text of {length:d} characters"))
def _long_text(world: World, length: int) -> None:
    world.send("text=" + "d" * length)


@then(parsers.parse('the answer is {status:d} with the media type "{media}"'))
def _answer_as(world: World, status: int, media: str) -> None:
    assert (world.answer.status_code, world.answer.headers["content-type"].split(";")[0]) == (
        status,
        media,
    ), f"the status and the media type: {world.answer.text}"


@then(parsers.parse('the answer is 400 bad-query naming "{name}"'))
def _bad_query_naming(world: World, name: str) -> None:
    problem = assert_problem(world.answer, 400, "bad-query")
    assert name in (problem.detail or ""), "the problem names the type"


@then("the answer is 400 bad-query")
def _bad_query(world: World) -> None:
    assert_problem(world.answer, 400, "bad-query")


@then("the answer is 406 not-acceptable")
def _not_acceptable(world: World) -> None:
    assert_problem(world.answer, 406, "not-acceptable")


@then("the first answer is 400 bad-query and the second is 200")
def _long_then_edge(world: World) -> None:
    refused, answered = world.answers[-2:]
    assert_problem(refused, 400, "bad-query")
    assert answered.status_code == 200, "a text of 200 characters is answered"


@then("the answer is 404 and the same as Omar's listing of the books")
def _outsider(world: World) -> None:
    listing = world.run(world.shelf.page_of("", OMAR))
    assert (world.answer.status_code, world.answer.json()) == (
        404,
        listing.json(),
    ), "the lookup is refused as a listing of the same library is"
    assert world.answer.headers["content-type"].startswith(PROBLEM_JSON), "one problem"


@then(parsers.parse("the items are {labels}, in that order"))
def _items(world: World, labels: str) -> None:
    assert [item["label"] for item in world.items()] == _texts(labels), "the labels of the items"


@then("the items are nothing")
def _no_items(world: World) -> None:
    assert world.items() == [], "no item"


@then(parsers.parse("the paths of the items are {paths}, in that order"))
def _paths(world: World, paths: str) -> None:
    assert [item["rp_path"] for item in world.items()] == _texts(paths), "the paths of the items"


@then(parsers.re(r"each item holds exactly (?P<keys>.+)"))
def _item_keys(world: World, keys: str) -> None:
    assert sorted(WIRE_KEYS) == sorted(_texts(keys)), "the scenario names the wire keys"
    assert [set(item) for item in world.items()] == [WIRE_KEYS] * len(world.items()), (
        "each item holds the identity, the type, the path and the label"
    )


@then(parsers.parse('the answer holds exactly "{key}"'))
def _body_keys(world: World, key: str) -> None:
    assert set(world.answer.json()) == {key}, "no total, no hidden_count"


@then(parsers.parse('the answer holds {count:d} items, from "{first}" to "{last}"'))
def _count(world: World, count: int, first: str, last: str) -> None:
    labels = [item["label"] for item in world.items()]
    assert (len(labels), labels[0], labels[-1]) == (count, first, last), "the best 20, in order"


@then(parsers.parse('"{label}" is nowhere in the answer'))
def _nowhere(world: World, label: str) -> None:
    iri = world.shelf.books[label]
    assert label not in world.answer.text, f"the label of {label} is not answered"
    assert iri not in world.answer.text, f"the IRI of {label} is not answered"
    assert world.answer.headers["content-type"].startswith(JSON), "an answer, not a problem"
