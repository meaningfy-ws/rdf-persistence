"""Steps of ``s3_discuss.feature``: S3, a reviewer and a librarian discuss a book (react-layer 3.4, D-12).

The reviewer is assigned through the API first (B5: ``annotate`` holds for an assignee, RISK-9). Each
person has a page of their own, opened with their token (UI-2). Selectors are by role and label.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import LIBRARIAN, REVIEWER_A, Library

pytestmark = pytest.mark.spec(
    "rp-react-layer",
    "The layer is proved story by story on a real app",
    "a librarian puts a book through review",
)

scenarios("s3_discuss.feature")


@dataclass
class Run:
    """The library, the book and the pages the people have open."""

    library: Library
    open_app: Callable[..., Page]
    book: str = ""
    pages: dict[str, Page] = field(default_factory=dict)

    def page(self, who: str) -> Page:
        """The page of ``who`` on the book, opened the first time it is asked for."""
        if who not in self.pages:
            self.pages[who] = self.open_app(
                who, f"{self.library.path.lstrip('/')}/books/{self.book}"
            )
        return self.pages[who]


@pytest.fixture
def run(library: Library, open_app: Callable[..., Page]) -> Run:
    return Run(library, open_app)


def discussion(page: Page):
    return page.get_by_role("region", name="Discussion", exact=True)


@given(parsers.parse('a book "{label}" assigned to reviewer A'))
def _book(run: Run, label: str) -> None:
    run.book = run.library.create_book(label)
    run.library.assign(run.book, REVIEWER_A)


@when(parsers.parse('reviewer A comments "{text}"'))
def _comment(run: Run, text: str) -> None:
    page = run.page(REVIEWER_A)
    page.get_by_label("Comment", exact=True).fill(text)
    page.get_by_role("button", name="Post", exact=True).click()
    expect(discussion(page).get_by_role("listitem").filter(has_text=text)).to_be_visible()


@when(parsers.parse('the librarian replies "{reply}" to "{text}"'))
def _reply(run: Run, reply: str, text: str) -> None:
    page = run.page(LIBRARIAN)
    discussion(page).get_by_role("listitem").filter(has_text=text).get_by_role(
        "button", name="Reply"
    ).click()
    page.get_by_label("Comment", exact=True).fill(reply)
    page.get_by_role("button", name="Post", exact=True).click()
    expect(discussion(page).get_by_role("listitem").filter(has_text=reply)).to_be_visible()


@then(parsers.parse('reviewer A sees "{text}" followed by "{reply}"'))
def _sees(run: Run, text: str, reply: str) -> None:
    page = run.page(REVIEWER_A)
    page.reload()
    items = discussion(page).get_by_role("listitem")
    expect(items).to_have_text([re.compile(re.escape(text)), re.compile(re.escape(reply))])


@then("the page is accessible")
def _accessible(run: Run) -> None:
    assert_accessible(run.page(REVIEWER_A))
