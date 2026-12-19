"""Steps of ``file_content_rules.feature``: a rule reads a stored file over REST (rp-file-store, #753)."""

import asyncio
from collections.abc import Awaitable

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import aggregate_rules
from tests.fixtures.library.domain.generated.books import Book
from tests.toy_service import DUNE_BODY
from tests.unit.api.file_scene import send, served
from tests.unit.collaboration.test_file_reads import CSV, CSV_ISBN, header_has_isbn

REQUIREMENT = "An aggregate validator reads a stored file"
CHECKED = pytest.mark.spec(
    "rp-file-store", REQUIREMENT, "a validator checks a write against a stored file"
)
SPEC_SCENARIOS = {
    "A write naming a column the stored file lacks is refused": CHECKED,
    "A write naming a column the stored file has is accepted": CHECKED,
}

scenarios("file_content_rules.feature")


class Run:
    """The header of the stored file, and what the book's write answered."""

    def __init__(self) -> None:
        self.header = b""
        self.answer: httpx.Response
        self.unchanged = False

    def do[T](self, step: Awaitable[T]) -> T:
        return asyncio.run(step)


@pytest.fixture
def run() -> Run:
    return Run()


@given("a stored CSV file whose header lacks the column isbn")
def _lacking(run: Run) -> None:
    run.header = CSV


@given("a stored CSV file whose header holds the column isbn")
def _holding(run: Run) -> None:
    run.header = CSV_ISBN


@given("a book rule that refuses a write when the header of its scan lacks isbn")
def _rule() -> None:
    """The rule is the service's, installed when the book is written."""


@when("the book is written")
def _write(run: Run) -> None:
    async def put() -> None:
        async with served(
            aggregate_validators=dict([aggregate_rules(Book, header_has_isbn)])
        ) as scene:
            made = await send(scene, data=run.header, name="s.csv")
            assert made.status_code == 201, made.text
            run.answer = await scene.http.put(
                scene.book,
                json=DUNE_BODY,
                headers=scene.headers("ada", **{"If-Match": scene.book_etag}),
            )
            current = await scene.http.get(scene.book, headers=scene.headers("ada"))
            run.unchanged = current.headers["etag"] == scene.book_etag

    run.do(put())


@then(parsers.parse("the answer is {status:d}"))
def _answer(run: Run, status: int) -> None:
    assert run.answer.status_code == status, run.answer.text


@then("the book is unchanged")
def _unchanged(run: Run) -> None:
    assert run.unchanged, "the book kept its version"
