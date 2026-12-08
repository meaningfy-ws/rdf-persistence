"""Steps of ``s6_history.feature``: S6, the history, a search by label and the export (react-layer 3.5, D-12).

Each scenario runs in a new tenant (UI-6). A download is asserted through Playwright's download event, its
suggested filename and its size; every wait is a retrying ``expect``.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import ADMINISTRATOR, LIBRARIAN, REVIEWER_A, Library

REQUIREMENT = "The layer is proved story by story on a real app"
pytestmark = pytest.mark.spec(
    "rp-react-layer", REQUIREMENT, "a librarian puts a book through review"
)
SPEC_SCENARIOS = {
    "Books are found by a word of their label": pytest.mark.spec(
        "rp-react-layer",
        "Lists page, filter and open through the service",
        "a filtered second page",
    ),
}

scenarios("s6_history.feature")


@dataclass
class Run:
    """The library, the page the person has open and the book they work on."""

    library: Library
    open_app: Callable[..., Page]
    page: Page | None = None
    book: str = ""
    download: Path | None = None
    filename: str = ""


@pytest.fixture
def run(library: Library, open_app: Callable[..., Page]) -> Run:
    return Run(library, open_app)


def below(run: Run, path: str = "") -> str:
    return f"{run.library.path.lstrip('/')}/{path}".rstrip("/")


def moved(run: Run, who: str, state: str, comment: str) -> None:
    """One move of the book on its detail page, through the screens, as ``who``."""
    page = run.open_app(who, below(run, f"books/{run.book}"))
    page.get_by_role("textbox", name=f"Comment for {state}", exact=True).fill(comment)
    page.get_by_role("button", name=f"Move to {state}", exact=True).click()
    expect(page.get_by_role("definition").get_by_text(re.compile(f":{state}$"))).to_be_visible()


@given(parsers.parse('a book "{label}" assigned to the reviewer'))
def _assigned(run: Run, label: str) -> None:
    run.book = run.library.create_book(label)
    run.library.assign(run.book, REVIEWER_A)


@given(parsers.parse('the librarian moved the book to review with "{comment}"'))
def _in_review(run: Run, comment: str) -> None:
    moved(run, LIBRARIAN, "in_review", comment)


@given(parsers.parse('the reviewer accepted the book with "{comment}"'))
def _accepted(run: Run, comment: str) -> None:
    moved(run, REVIEWER_A, "accepted", comment)


@given(parsers.parse('a book "{label}"'))
def _book(run: Run, label: str) -> None:
    run.book = run.library.create_book(label)


@given(parsers.parse('the books "{first}", "{second}" and "{third}"'))
def _books(run: Run, first: str, second: str, third: str) -> None:
    for label in (first, second, third):
        run.library.create_book(label)


@when("the librarian opens the book")
def _open_book(run: Run) -> None:
    run.page = run.open_app(LIBRARIAN, below(run, f"books/{run.book}"))


@when(parsers.parse('the librarian filters the books with the label containing "{word}"'))
def _filter(run: Run, word: str) -> None:
    page = run.page = run.open_app(LIBRARIAN, below(run, "books"))
    expect(page.get_by_role("row", name=re.compile("Dune"))).to_be_visible()
    page.get_by_label("Label contains", exact=True).fill(word)
    page.get_by_role("button", name="Apply").click()


@when("the administrator exports the library")
def _export(run: Run, tmp_path: Path) -> None:
    page = run.page = run.open_app(ADMINISTRATOR, below(run, "export"))
    with page.expect_download() as started:
        page.get_by_role("button", name="Download the archive", exact=True).click()
    run.filename = started.value.suggested_filename
    run.download = tmp_path / "archive"
    started.value.save_as(run.download)


@then(parsers.parse('the history lists "{first}" and then "{second}"'))
def _history(run: Run, first: str, second: str) -> None:
    assert run.page is not None
    moves = run.page.get_by_role("list", name="History").get_by_role("listitem")
    expect(moves).to_have_count(2)
    expect(moves.first).to_contain_text("draft → in_review")
    expect(moves.last).to_contain_text("in_review → accepted")
    expect(moves.first).to_contain_text(first)
    expect(moves.last).to_contain_text(second)


@then(parsers.parse('the list holds "{first}" and "{second}" only'))
def _found(run: Run, first: str, second: str) -> None:
    assert run.page is not None
    rows = run.page.get_by_role("row").filter(has=run.page.get_by_role("cell"))
    expect(rows).to_have_count(2)
    expect(rows.filter(has_text=first)).to_have_count(1)
    expect(rows.filter(has_text=second)).to_have_count(1)


@then("a download named after the library arrives and is not empty")
def _downloaded(run: Run) -> None:
    tenant = run.library.path.rstrip("/").rsplit("/", 1)[-1]
    assert run.filename == f"{tenant}.tar.gz", "the archive is named after the library"
    assert run.download is not None
    assert run.download.stat().st_size > 0, "the archive holds bytes"


@then("the page is accessible")
def _accessible(run: Run) -> None:
    assert run.page is not None
    assert_accessible(run.page)
