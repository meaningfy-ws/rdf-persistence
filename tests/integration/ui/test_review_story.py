"""Steps of ``review_story.feature``: the whole review story, told through the screens (react-layer 3.6).

One scenario, two browser contexts (the librarian's and the reviewer's). Every WHEN goes through the
UI; the API is used for nothing but the tenant the ``library`` fixture makes. The step bodies that
the s2, s4 and s5 journeys already hold are imported, not copied.
"""

from collections.abc import Callable
from dataclasses import dataclass

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import LIBRARIAN, REVIEWER_A, Library
from tests.integration.ui.steps import (
    assign_reviewer_a,
    discussion,
    fill_book,
    move,
    status,
    upload_scan,
)

pytestmark = pytest.mark.spec(
    "rp-react-layer",
    "The layer is proved story by story on a real app",
    "a librarian puts a book through review",
)

scenarios("review_story.feature")


@dataclass
class Run:
    """The library, the book (its path below ``/app/``) and the pages of the two people."""

    library: Library
    open_app: Callable[..., Page]
    book_path: str = ""
    librarian: Page | None = None
    reviewer: Page | None = None


@pytest.fixture
def run(library: Library, open_app: Callable[..., Page]) -> Run:
    return Run(library, open_app)


def below(run: Run, path: str = "") -> str:
    return f"{run.library.path.lstrip('/')}/{path}".rstrip("/")


@given("a library with a librarian and a reviewer who may comment")
def _library(run: Run) -> None:
    assert run.library.path, "the library fixture made no tenant"


@when(parsers.parse('the librarian creates the book "{label}" through the generic form'))
def _create(run: Run, label: str) -> None:
    page = run.librarian = run.open_app(LIBRARIAN, below(run))
    fill_book(page, label)
    expect(page.get_by_role("heading", level=1, name=label, exact=True)).to_be_visible()
    run.book_path = page.url.removeprefix(f"{run.library.app.base_url}/app/")
    assert "/books/" in run.book_path, f"the created book's page is {run.book_path!r}"
    assert_accessible(page)


@when(parsers.parse('the librarian uploads "{name}" of {size:d} bytes as a scan of it'))
def _upload(run: Run, name: str, size: int) -> None:
    page = run.librarian
    assert page is not None
    upload_scan(page, run.library, "Dune", name, size)
    expect(page.get_by_role("heading", level=1, name="Dune, scanned", exact=True)).to_be_visible()
    assert_accessible(page)


@when(
    parsers.parse(
        'the librarian assigns the reviewer and sends the book to review with "{comment}"'
    )
)
def _assign_and_send(run: Run, comment: str) -> None:
    page = run.librarian
    assert page is not None
    page.goto(f"{run.library.app.base_url}/app/{run.book_path}")
    assign_reviewer_a(page)
    page.goto(f"{run.library.app.base_url}/app/{run.book_path}")
    move(page, "in_review", comment)
    expect(status(page, "in_review")).to_be_visible()
    assert_accessible(page)
    # a mark only the page's own document holds: a reload would lose it
    page.evaluate("window.__opened = true")


@when(parsers.parse('the reviewer comments "{text}" and accepts the book with "{comment}"'))
def _review(run: Run, text: str, comment: str) -> None:
    page = run.reviewer = run.open_app(REVIEWER_A, run.book_path)
    expect(status(page, "in_review")).to_be_visible()
    page.get_by_label("Comment", exact=True).fill(text)
    page.get_by_role("button", name="Post", exact=True).click()
    expect(discussion(page).get_by_role("listitem").filter(has_text=text)).to_be_visible()
    move(page, "accepted", comment)
    expect(status(page, "accepted")).to_be_visible()
    assert_accessible(page)


@then("the librarian's open page shows the book accepted without a reload")
def _live(run: Run) -> None:
    page = run.librarian
    assert page is not None
    expect(status(page, "accepted")).to_be_visible()
    assert page.evaluate("window.__opened === true"), "the librarian's page was reloaded"


@then(parsers.parse('the history lists "{first}" and then "{second}"'))
def _history(run: Run, first: str, second: str) -> None:
    assert run.librarian is not None
    moves = run.librarian.get_by_role("list", name="History").get_by_role("listitem")
    expect(moves).to_have_count(2)
    expect(moves.first).to_contain_text("draft → in_review")
    expect(moves.first).to_contain_text(first)
    expect(moves.last).to_contain_text("in_review → accepted")
    expect(moves.last).to_contain_text(second)


@then("every page visited is accessible")
def _accessible(run: Run) -> None:
    for page in (run.librarian, run.reviewer):
        assert page is not None
        assert_accessible(page)
