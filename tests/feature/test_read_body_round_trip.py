"""Steps of ``read_body_round_trip.feature``: a read body goes back unchanged (generic-write-contract PD-1, PD-2).

One toy service on the fakes, one event loop for the whole scenario. The shared ``Reads`` and body builders
(``tests/read_bodies.py``) read and write the toy over HTTP; the steps only say what the
scenario says.
"""

import asyncio
import json
from collections.abc import Iterator

import httpx
import pytest
from pydantic import ValidationError
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import Graph

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import WriteBatchResult
from rdf_persistence.testkit import assert_isomorphic
from tests.fixtures.library.domain.generated.books import Author, Book
from tests.read_bodies import BUILDERS, CLASSES, Reads
from tests.scene import Scene
from tests.toy_service import ToyService, assert_problem

pytestmark = pytest.mark.spec(
    "rp-service-api", "A read body goes back unchanged", "a book goes back as it was read"
)
SPEC_SCENARIOS = {
    "A body that names another kind is refused": pytest.mark.spec(
        "rp-service-api", "A read body goes back unchanged", "a type of another class"
    ),
    "A read body goes back in a batch": pytest.mark.spec(
        "rp-service-api", "A read body goes back unchanged", "in a batch"
    ),
    "Every kind of aggregate a client writes goes back": pytest.mark.spec(
        "rp-service-api", "A read body goes back unchanged", "every class written by clients"
    ),
    "The generated class takes what a read gave": pytest.mark.spec(
        "rp-service-api", "A read body goes back unchanged", "the generated class takes a read body"
    ),
    "The library's own record goes back": pytest.mark.spec(
        "rp-service-api", "A read body goes back unchanged", "the tenant root"
    ),
}

scenarios("read_body_round_trip.feature")


class World:
    """One service and its tenant with the book Ada made, what she read of it and the last answers."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.run(self.lifespan.__aenter__())
        self.scene = self.run(Scene.set_up(self.service, self.http))
        self.reads = Reads(self.scene)
        self.read: httpx.Response  # the book as Ada read it
        self.before: Graph  # the book's triples when she read it
        self.answer: httpx.Response
        self.kinds: list[str] = []  # the URL of one aggregate of each client-written class
        self.answers: list[httpx.Response] = []

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def read_book(self) -> None:
        _, self.read = self.run(self.reads.read(self.scene.book))
        self.before = self.run(self.reads.turtle(self.scene.book))

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


async def _create_each(reads: Reads) -> list[str]:
    urls = []
    for rp_path, cls in CLASSES:
        builder = BUILDERS.get(rp_path)
        if builder is None:
            pytest.fail(f"{cls} ({rp_path}) is client-written and has no body builder")
        iri = await reads.made(rp_path, await builder(reads.made))
        urls.append(f"{reads.scene.tenant}/{rp_path}/{iri.rsplit('/', 1)[1]}")
    return urls


@given(parsers.parse('Ada has a library with the book "{title}", which has a chapter with a note'))
def _library(world: World, title: str) -> None:
    pass  # the scene's tenant holds the toy's Dune book, with its chapter and note


@given("one aggregate of each kind a client writes")
def _one_of_each(world: World) -> None:
    world.kinds = world.run(_create_each(world.reads))


@when(parsers.parse('Ada reads the book "{title}"'))
def _reads_book(world: World, title: str) -> None:
    world.read_book()


@when("Ada sends the body she read back as the book's replacement")
def _sends_back(world: World) -> None:
    world.answer = world.run(world.reads.put(world.scene.book, world.read))


@when("Ada reads each one and sends its body back")
def _each_goes_back(world: World) -> None:
    async def send() -> list[httpx.Response]:
        answers = []
        for url in world.kinds:
            _, read = await world.reads.read(url)
            answers.append(await world.reads.put(url, read))
        return answers

    world.answers = world.run(send())


@when("Ada reads the library's own record and sends it back")
def _root_goes_back(world: World) -> None:
    url, read = world.run(world.reads.read(world.scene.tenant))
    world.answer = world.run(world.reads.put(url, read))


@when(parsers.parse('Ada sends the body she read of "{title}" as the one change of a batch'))
def _batch(world: World, title: str) -> None:
    world.read_book()
    operation = {
        "method": "PUT",
        "rp_path": "books",
        "id": world.scene.book.rsplit("/", 1)[1],
        "if_match": world.read.headers["etag"],
        "body": world.read.json(),
    }
    world.answer = world.run(
        world.http.post(
            f"{world.scene.tenant}/rp-transactions",
            json={"operations": [operation]},
            headers=world.reads.headers,
        )
    )


@when(parsers.parse('Ada sends the book "{title}" back saying it is an author'))
def _typed_author(world: World, title: str) -> None:
    world.read_book()
    typed_author = json.dumps({**world.read.json(), "type": "Author"}).encode()
    world.answer = world.run(world.reads.put(world.scene.book, world.read, content=typed_author))


@then("the replacement is accepted")
def _replacement_accepted(world: World) -> None:
    assert world.answer.status_code == 200, world.answer.text


@then("every replacement is accepted")
def _every_replacement_accepted(world: World) -> None:
    refused = {
        url: answer.text
        for url, answer in zip(world.kinds, world.answers, strict=True)
        if answer.status_code != 200
    }
    assert not refused, f"replacements refused: {refused}"
    assert len(world.answers) == len(CLASSES), "one replacement per client-written class"


@then("the batch is accepted")
def _batch_accepted(world: World) -> None:
    assert world.answer.status_code == 200, world.answer.text
    results = WriteBatchResult.model_validate(world.answer.json()).results
    assert [r.status for r in results] == [200], "one result, of status 200"


@then("the answer is an invalid body")
def _invalid_body(world: World) -> None:
    assert_problem(world.answer, 422, "invalid-body")


@then(parsers.parse('the book "{title}" is as it was'))
def _book_as_it_was(world: World, title: str) -> None:
    assert_isomorphic(world.run(world.reads.turtle(world.scene.book)), world.before)


@then("the body she read is a valid Book")
def _valid_book(world: World) -> None:
    assert Book.model_validate(world.read.json()), "the read body is a Book"


@then("it is not a valid Author")
def _not_author(world: World) -> None:
    with pytest.raises(ValidationError):
        Author.model_validate(world.read.json())
