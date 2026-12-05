"""Steps of ``concurrent_reads.feature``: requests that meet inside the service all answer (rp-service-api).

One toy service on the fakes and one event loop per scenario. The requests of a step go out together
through ``asyncio.gather`` over the ASGI app, with pyld's two caches shrunk to two entries so that
every call evicts (``tests/pyld_race.py``).
"""

import asyncio
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.core.domain.media import JSON, JSON_LD
from tests.pyld_race import tiny_pyld_caches
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "Concurrent requests never fail on the JSON-LD processor",
    "parallel JSON-LD writes all succeed",
)
SPEC_SCENARIOS = {
    "Parallel pages of a listing all answer": pytest.mark.spec(
        "rp-service-api",
        "Concurrent requests never fail on the JSON-LD processor",
        "parallel pages of a listing all answer",
    ),
    "Parallel reads of one book all answer the same book": pytest.mark.spec(
        "rp-service-api",
        "Concurrent requests never fail on the JSON-LD processor",
        "parallel reads of one book all answer",
    ),
}

scenarios("concurrent_reads.feature")

MEDIA_TYPES = {"plain JSON": JSON, "JSON-LD": JSON_LD}


class World:
    """One service, Ada's library and the answers of the last requests sent together."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.headers = self.service.bearer("ada")
        self.tenant = ""
        self.run(self.lifespan.__aenter__())
        self.answers: list[httpx.Response] = []

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    @property
    def books(self) -> str:
        return f"{self.tenant}/books"

    def together(self, requests) -> list[httpx.Response]:
        """Send every request at once and keep the answers in order."""
        sent = list(requests)

        async def gather() -> list[httpx.Response]:
            return await asyncio.gather(*sent)

        self.answers = self.run(gather())
        return self.answers

    async def create_books(self, count: int) -> None:
        tenant = await self.http.post("/libraries", json=TENANT_BODY, headers=self.headers)
        assert tenant.status_code == 201, tenant.text
        self.tenant = tenant.headers["location"]
        for n in range(count):
            body = {**DUNE_BODY, "label": f"Book {n:02d}"}
            made = await self.http.post(self.books, json=body, headers=self.headers)
            assert made.status_code == 201, made.text

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def _labels(answer: httpx.Response) -> list[str]:
    return [item["label"] for item in answer.json()["items"]]


@given(parsers.parse("Ada's library holds {count:d} books"))
def _library(world: World, count: int) -> None:
    world.run(world.create_books(count))


@given("the service's JSON-LD processor remembers only two contexts at a time")
def _tiny_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    tiny_pyld_caches(monkeypatch)


@when(parsers.parse("Ada asks for {pages:d} pages of {size:d} books at once as {representation}"))
def _pages(world: World, pages: int, size: int, representation: str) -> None:
    accept = {**world.headers, "Accept": MEDIA_TYPES[representation]}
    world.together(
        world.http.get(f"{world.books}?limit={size}&offset={n * size}", headers=accept)
        for n in range(pages)
    )


@when(parsers.parse("Ada reads the same book {times:d} times at once as JSON-LD"))
def _same_book(world: World, times: int) -> None:
    first = world.run(world.http.get(f"{world.books}?limit=1", headers=world.headers))
    book = first.json()["items"][0]["id"].rsplit("/", 1)[1]
    accept = {**world.headers, "Accept": JSON_LD}
    world.together(world.http.get(f"{world.books}/{book}", headers=accept) for _ in range(times))


@when(parsers.parse("Ada creates {count:d} books at once, each written as JSON-LD"))
def _create_as_json_ld(world: World, count: int) -> None:
    context = world.service.kit.documents.context
    headers = {**world.headers, "Content-Type": JSON_LD}
    # JSON-LD names the class of the book and of each part it holds
    chapters = [
        {"type": "Chapter", **chapter, "notes": [{"type": "Note", **n} for n in chapter["notes"]]}
        for chapter in DUNE_BODY["chapters"]
    ]
    world.together(
        world.http.post(
            world.books,
            json={
                "@context": context,
                "type": "Book",
                **DUNE_BODY,
                "chapters": chapters,
                "label": f"Parallel {n}",
            },
            headers=headers,
        )
        for n in range(count)
    )


@then(parsers.re(r"every (?:page|read) answers 200"))
def _every_answers_200(world: World) -> None:
    refused = [answer.text for answer in world.answers if answer.status_code != 200]
    assert not refused, f"answers that were not 200: {refused}"


@then("every create answers 201")
def _every_create_201(world: World) -> None:
    refused = [answer.text for answer in world.answers if answer.status_code != 201]
    assert not refused, f"answers that were not 201: {refused}"


@then(parsers.parse("the {pages:d} pages together hold the {books:d} books once each"))
def _pages_hold_books(world: World, pages: int, books: int) -> None:
    assert len(world.answers) == pages, "one answer per page"
    labels = [label for answer in world.answers for label in _labels(answer)]
    assert len(labels) == books, "every book is on a page"
    assert len(set(labels)) == books, "and on one page only"


@then("every read describes the same book")
def _same_book_described(world: World) -> None:
    described = {answer.text for answer in world.answers}
    assert len(described) == 1, f"{len(described)} different bodies for one book"


@then(parsers.parse("the library holds {count:d} books"))
def _library_holds(world: World, count: int) -> None:
    page = world.run(world.http.get(f"{world.books}?limit=1", headers=world.headers)).json()
    assert page["total"] == count, "the library's total of books"
