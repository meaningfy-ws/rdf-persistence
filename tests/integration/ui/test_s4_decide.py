"""Steps of ``s4_decide.feature``: S4, an assigned reviewer decides on a book (react-layer 3.4, D-12).

The librarian assigns reviewer A on the Assignees page (reviewer A is assigned through the API where
the story starts later). Each person has a page of their own, opened with their token (UI-2).
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

import pytest
from playwright.sync_api import Page, Route, expect
from pytest_bdd import given, parsers, scenarios, then, when

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import LIBRARIAN, REVIEWER_A, REVIEWER_B, Library
from tests.toy_service import principal_of

REQUIREMENT = "The layer is proved story by story on a real app"
pytestmark = pytest.mark.spec(
    "rp-react-layer", REQUIREMENT, "a librarian puts a book through review"
)
SPEC_SCENARIOS = {
    "Only the assigned reviewer has a move": pytest.mark.spec(
        "rp-react-layer",
        "Screens show only what the caller may do",
        "an assigned and an unassigned reviewer",
    ),
}

scenarios("s4_decide.feature")

WHO = {"A": REVIEWER_A, "B": REVIEWER_B}
NO_MOVE = "No move is open to you."


@dataclass
class Run:
    """The library, the book and the pages the people have open; ``last`` is the page of the last step."""

    library: Library
    open_app: Callable[..., Page]
    book: str = ""
    pages: dict[str, Page] = field(default_factory=dict)
    last: str = LIBRARIAN

    def page(self, who: str) -> Page:
        """The page of ``who`` on the book, opened the first time it is asked for."""
        if who not in self.pages:
            self.pages[who] = self.open_app(
                who, f"{self.library.path.lstrip('/')}/books/{self.book}"
            )
        self.last = who
        return self.pages[who]


@pytest.fixture
def run(library: Library, open_app: Callable[..., Page]) -> Run:
    return Run(library, open_app)


def state(name: str) -> re.Pattern[str]:
    """The detail shows the workflow state as a CURIE (``review:in_review``); the prefix is optional."""
    return re.compile(f"^([a-z_]+:)?{name}$", re.IGNORECASE)


def moves(page: Page):
    return page.get_by_role("button", name=re.compile("^Move to "))


@given(parsers.parse('a book "{label}"'))
def _book(run: Run, label: str) -> None:
    run.book = run.library.create_book(label)


@given(parsers.parse('a book "{label}" assigned to reviewer A and in review'))
def _in_review(run: Run, label: str) -> None:
    _book(run, label)
    run.library.assign(run.book, REVIEWER_A)
    _move_to_in_review(run)


@when("the librarian assigns reviewer A on the Assignees page")
def _assign(run: Run) -> None:
    page = run.open_app(LIBRARIAN, f"{run.library.path.lstrip('/')}/books/{run.book}")
    page.get_by_role("link", name="Assignees", exact=True).click()
    expect(page.get_by_role("heading", level=1, name="Assignees", exact=True)).to_be_visible()
    page.get_by_label("Assignees (one principal per line)").fill(principal_of(REVIEWER_A))
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_role("status")).to_have_text("Saved")
    assert_accessible(page)
    run.pages[LIBRARIAN] = page


@when("the librarian moves the book to in_review")
def _move_to_in_review(run: Run) -> None:
    page = run.pages.get(LIBRARIAN)
    if page is None:
        page = run.page(LIBRARIAN)
    else:
        page.goto(f"{run.library.app.base_url}/app/{run.library.path.lstrip('/')}/books/{run.book}")
    page.get_by_role("button", name="Move to in_review", exact=True).click()
    expect(page.get_by_text(state("in_review"))).to_be_visible()


@when(parsers.parse("reviewer {name} opens the book"))
def _open(run: Run, name: str) -> None:
    page = run.page(WHO[name])
    expect(page.get_by_role("region", name="Workflow", exact=True)).to_be_visible()


@when("reviewer A moves the book to accepted")
def _accept(run: Run) -> None:
    run.page(REVIEWER_A).get_by_role("button", name="Move to accepted", exact=True).click()


@then("the detail shows in_review")
def _shows_in_review(run: Run) -> None:
    page = run.page(LIBRARIAN)
    expect(page.get_by_text(state("in_review"))).to_be_visible()


@then(parsers.parse('reviewer A has the moves "{first}" and "{second}"'))
def _moves(run: Run, first: str, second: str) -> None:
    expect(moves(run.page(REVIEWER_A))).to_have_text([first, second])


@then("reviewer B has no move")
def _no_move(run: Run) -> None:
    page = run.page(REVIEWER_B)
    expect(page.get_by_text(NO_MOVE)).to_be_visible()
    expect(moves(page)).to_have_count(0)


@then("the detail shows accepted and no move")
def _accepted(run: Run) -> None:
    page = run.page(REVIEWER_A)
    expect(page.get_by_text(state("accepted"))).to_be_visible()
    expect(page.get_by_text(NO_MOVE)).to_be_visible()
    expect(moves(page)).to_have_count(0)


@then("the page is accessible")
def _accessible(run: Run) -> None:
    assert_accessible(run.pages[run.last])


def test_the_assignees_save_is_open_when_the_user_types_before_the_read_lands(
    library: Library, open_app: Callable[..., Page]
) -> None:
    """#1004: the assignments read is held until the user has typed; Save must still open on the read's version."""
    book = library.create_book("Dune")
    page = open_app(LIBRARIAN, f"{library.path.lstrip('/')}/books/{book}")
    expect(page.get_by_role("region", name="Workflow", exact=True)).to_be_visible()
    held: list[Route] = []
    released = False

    def hold(route: Route) -> None:
        if released:
            route.continue_()
        else:
            held.append(route)

    page.route("**/assignments", hold)
    page.get_by_role("link", name="Assignees", exact=True).click()
    expect(page.get_by_role("heading", level=1, name="Assignees", exact=True)).to_be_visible()
    box = page.get_by_label("Assignees (one principal per line)")
    box.fill(principal_of(REVIEWER_A))
    expect(box).to_have_value(principal_of(REVIEWER_A))
    released = True
    for route in held:
        route.continue_()
    save = page.get_by_role("button", name="Save", exact=True)
    expect(
        save, "Save opens on the version of the read, though the user typed first"
    ).to_be_enabled()
    save.click()
    expect(page.get_by_role("status")).to_have_text("Saved")
