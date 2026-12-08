"""Steps of ``s5_live.feature``: S5, a change by someone else shows on an open page (react-layer 3.5, D-12).

Two browser contexts, the librarian's and the assigned reviewer's (UI-2). The librarian's page is never
reloaded: the assertion retries until the layer's refetch on the event stream shows the new state.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from playwright.sync_api import Locator, Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import LIBRARIAN, REVIEWER_A, Library

pytestmark = pytest.mark.spec(
    "rp-react-layer",
    "The layer is proved story by story on a real app",
    "a librarian puts a book through review",
)

scenarios("s5_live.feature")


@dataclass
class Run:
    """The library, the book under review and the pages of the two people."""

    library: Library
    open_app: Callable[..., Page]
    book: str = ""
    librarian: Page | None = None
    reviewer: Page | None = None


@pytest.fixture
def run(library: Library, open_app: Callable[..., Page]) -> Run:
    return Run(library, open_app)


def status(page: Page, state: str) -> Locator:
    """The detail's workflow status, shown as `<workflow>:<state>` (friction.md)."""
    return page.get_by_role("definition").get_by_text(re.compile(f":{state}$"))


def move(library: Library, who: str, book: str, state: str, comment: str) -> None:
    """One move of the book through the API as ``who``."""
    path = f"{library.path}/books/{book}"
    etag = library.call("GET", path, who=who).headers["etag"]
    library.call(
        "POST",
        f"{path}/transitions",
        who=who,
        json={"target_state": state, "comment": comment},
        headers={"If-Match": etag},
    )


@given(
    parsers.parse(
        'a book "{label}" sent to review by the librarian with "{comment}" and assigned to the reviewer'
    )
)
def _in_review(run: Run, label: str, comment: str) -> None:
    run.book = run.library.create_book(label)
    run.library.assign(run.book, REVIEWER_A)
    move(run.library, LIBRARIAN, run.book, "in_review", comment)


@given("the librarian has the book open")
def _librarian_open(run: Run) -> None:
    run.librarian = run.open_app(LIBRARIAN, f"{run.library.path.lstrip('/')}/books/{run.book}")
    expect(status(run.librarian, "in_review")).to_be_visible()


@given("the reviewer has the book open")
def _reviewer_open(run: Run) -> None:
    run.reviewer = run.open_app(REVIEWER_A, f"{run.library.path.lstrip('/')}/books/{run.book}")
    # the panel offers no move: it reads the state `review:in_review` as one name (upstream finding, friction.md)
    expect(status(run.reviewer, "in_review")).to_be_visible()


@when(parsers.parse('the reviewer accepts the book with "{comment}"'))
def _accept(run: Run, comment: str) -> None:
    # the moves panel asks for a comment only on an edge that requires one (friction.md)
    move(run.library, REVIEWER_A, run.book, "accepted", comment)


@then("the librarian's page shows the book accepted without a reload")
def _live(run: Run) -> None:
    page = run.librarian
    assert page is not None
    expect(status(page, "accepted")).to_be_visible()


@then("the page is accessible")
def _accessible(run: Run) -> None:
    assert run.librarian is not None
    assert_accessible(run.librarian)
