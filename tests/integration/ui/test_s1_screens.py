"""Steps of ``s1_screens.feature``: S1, one model gives the library its screens (react-layer 3.2, D-12).

Each scenario runs in a new tenant (UI-6) as the librarian, whose token the page finds in
``sessionStorage`` (UI-2). Selectors are by role and label; every wait is a retrying ``expect``.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml
from playwright.sync_api import Locator, Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import LIBRARIAN, Library

REQUIREMENT = "The layer reads the model from the service"
pytestmark = pytest.mark.spec("rp-react-layer", REQUIREMENT)
SPEC_SCENARIOS = {
    "An author two books name is not deleted": pytest.mark.spec(
        "rp-react-layer",
        "Screens show only what the caller may do",
        "a referenced author is deleted",
    ),
}

scenarios("s1_screens.feature")

REGISTERED = [
    "Author",
    "Book",
    "Scan",
    "Shelf",
]  # the classes the app registers, in navigation order
APP = Path(__file__).parents[2] / "fixtures" / "library" / "web" / "src" / "app"
TOY_MODELS = Path(__file__).parents[2] / "fixtures" / "library"


@dataclass
class Run:
    """The page the librarian has open and the library behind it."""

    library: Library
    page: Page


@pytest.fixture
def run(library: Library, open_app: Callable[..., Page]) -> Run:
    return Run(library, open_app(LIBRARIAN, library.path.lstrip("/")))


def classes(page: Page) -> Locator:
    """The navigation of the registered classes."""
    return page.get_by_role("navigation", name="Classes", exact=True)


def open_class(page: Page, name: str) -> None:
    """Open a class's list from the navigation."""
    classes(page).get_by_role("link", name=name, exact=True).click()
    expect(page.get_by_role("heading", level=1, name=name, exact=True)).to_be_visible()


@given(parsers.parse('a book "{label}"'))
def _book(run: Run, label: str) -> None:
    run.library.create_book(label)
    run.page.reload()


@given(parsers.parse('the author "{author}" wrote the books "{first}" and "{second}"'))
def _author_with_books(run: Run, author: str, first: str, second: str) -> None:
    written_by = run.library.create_author(author)
    for label in (first, second):
        run.library.create_book(label, written_by=written_by)
    run.page.reload()


@when("the librarian opens the app")
def _open(run: Run) -> None:
    expect(classes(run.page)).to_be_visible()


@when("the librarian opens each class from the navigation")
def _open_each(run: Run) -> None:
    for name in REGISTERED:
        open_class(run.page, name)
        expect(run.page.get_by_text("Nothing here yet.")).to_be_visible()
        assert_accessible(run.page)


@when(
    parsers.parse(
        'the librarian creates the book "{label}" of genre fiction with the sequel picked by typing "{typed}"'
    )
)
def _create(run: Run, label: str, typed: str) -> None:
    page = run.page
    open_class(page, "Book")
    page.get_by_role("link", name="New").click()
    page.get_by_label("Label", exact=True).fill(label)
    page.get_by_label("Genre", exact=True).select_option("fiction")
    page.get_by_label("Sequel of", exact=True).fill(typed)
    page.get_by_role("button", name="Dune Messiah").click()
    assert_accessible(page)
    page.get_by_role("button", name="Save").click()


@when(parsers.parse('the librarian edits the genre of "{label}" to poetry'))
def _edit(run: Run, label: str) -> None:
    page = run.page
    open_class(page, "Book")
    page.get_by_role("row", name=re.compile(label)).click()
    page.get_by_role("button", name="Edit").click()
    page.get_by_label("Genre", exact=True).select_option("poetry")
    page.get_by_role("button", name="Save").click()


@when("the librarian deletes the book")
def _delete_book(run: Run) -> None:
    run.page.get_by_role("button", name="Delete").click()
    run.page.get_by_role("dialog").get_by_role("button", name="Confirm").click()


@when(parsers.parse('the librarian deletes the author "{label}"'))
def _delete_author(run: Run, label: str) -> None:
    page = run.page
    open_class(page, "Author")
    page.get_by_role("row", name=re.compile(label)).click()
    page.get_by_role("button", name="Delete").click()
    page.get_by_role("dialog").get_by_role("button", name="Confirm").click()


@then("the navigation lists the registered classes")
def _navigation(run: Run) -> None:
    links = classes(run.page).get_by_role("link")
    expect(links).to_have_text(REGISTERED)


@then(parsers.parse('each list shows its heading and "{text}"'))
def _each_list(run: Run, text: str) -> None:
    expect(run.page.get_by_text(text)).to_be_visible()


@then(parsers.parse('the detail of "{label}" shows fiction and the sequel as a button'))
def _detail(run: Run, label: str) -> None:
    page = run.page
    expect(page.get_by_role("heading", level=1, name=label, exact=True)).to_be_visible()
    expect(page.get_by_text(re.compile("^fiction$", re.IGNORECASE))).to_be_visible()
    # the detail names the sequel by its id, not its label (friction.md)
    expect(page.get_by_role("definition").get_by_role("button")).to_have_count(1)


@then("the detail shows poetry")
def _poetry(run: Run) -> None:
    expect(run.page.get_by_text(re.compile("^poetry$", re.IGNORECASE))).to_be_visible()


@then(parsers.parse('the list of books no longer has "{label}"'))
def _gone(run: Run, label: str) -> None:
    expect(run.page.get_by_role("heading", level=1, name="Book", exact=True)).to_be_visible()
    expect(run.page.get_by_text("Nothing here yet.")).to_be_visible()
    expect(run.page.get_by_role("row", name=re.compile(label))).to_have_count(0)


@then("the dialog lists the two books, each a button that opens its detail")
def _dialog(run: Run) -> None:
    dialog = run.page.get_by_role("dialog")
    # the layer names a referrer by its label, or by class and id when the label is not served (react-layer-follow-ups D-8)
    expect(dialog.get_by_role("listitem")).to_have_count(2)
    books = dialog.get_by_role("listitem").get_by_role("button")
    expect(books).to_have_count(2)
    assert_accessible(run.page)
    books.first.click()
    expect(run.page).to_have_url(re.compile(r"/books/[^/]+$"))


@then("the page is accessible")
def _accessible(run: Run) -> None:
    assert_accessible(run.page)


def toy_class_names() -> set[str]:
    """The classes of the toy's LinkML schemas."""
    names: set[str] = set()
    for schema in TOY_MODELS.glob("*.yaml"):
        names |= set(
            (yaml.safe_load(schema.read_text(encoding="utf-8")) or {}).get("classes") or {}
        )
    return names


@pytest.mark.spec(none="tooling")
@pytest.mark.parametrize("file", ["pages.tsx", "Layout.tsx"])
def test_the_generic_pages_name_no_class_of_the_toy(file: str) -> None:
    """TC-3.2-5: a generic page learns the classes from the registry it is given."""
    source = (APP / file).read_text(encoding="utf-8")
    classes = toy_class_names()
    named = sorted(name for name in classes if re.search(rf"\b{name}\b", source))

    assert len(classes) > 10, "the toy's classes were not read"
    assert not named, f"{file} names toy classes: {named}"
