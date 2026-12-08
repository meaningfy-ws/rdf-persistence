"""Steps of ``s2_submit.feature``: S2, submit with a file (react-layer 3.3, D-12).

Each scenario runs in a new tenant (UI-6) as the librarian. Selectors are by role and label; every
wait is a retrying ``expect``.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import LIBRARIAN, Library

pytestmark = pytest.mark.spec(
    "rp-react-layer",
    "The layer is proved story by story on a real app",
    "a librarian puts a book through review",
)
SPEC_SCENARIOS = {
    "A book with no label is refused": pytest.mark.spec(
        "rp-react-layer", "Forms keep the service's rules", "a required value is missing"
    ),
    "Two pages edit one book": pytest.mark.spec(
        "rp-react-layer",
        "Forms keep the service's rules",
        "Outline of the answers a save may get",
    ),
}

scenarios("s2_submit.feature")

STALE = "This was changed since you opened it."


@dataclass
class Run:
    """The library behind the scenario and the pages the librarian has open."""

    library: Library
    open_app: Callable[..., Page]
    pages: list[Page] = field(default_factory=list)

    @property
    def page(self) -> Page:
        return self.pages[-1]

    def open(self, path: str = "") -> Page:
        self.pages.append(self.open_app(LIBRARIAN, f"{self.library.path.lstrip('/')}/{path}"))
        return self.page


@pytest.fixture
def run(library: Library, open_app: Callable[..., Page]) -> Run:
    return Run(library, open_app)


def fill_book(page: Page, label: str) -> None:
    """Open the new-book form from the list of books and fill its label."""
    page.get_by_role("navigation", name="Classes", exact=True).get_by_role(
        "link", name="Book", exact=True
    ).click()
    page.get_by_role("link", name="New").click()
    if label:
        page.get_by_label("Label", exact=True).fill(label)
    page.get_by_role("button", name="Save").click()


@given(parsers.parse('a book "{label}"'))
def _book(run: Run, label: str) -> None:
    run.library.create_book(label)


@when(
    parsers.parse(
        'the librarian creates the book "{label}" and uploads "{name}" of {size:d} bytes as a scan of it'
    )
)
def _create_and_upload(run: Run, label: str, name: str, size: int) -> None:
    page = run.open()
    fill_book(page, label)
    expect(page.get_by_role("heading", level=1, name=label, exact=True)).to_be_visible()
    page.goto(f"{run.library.app.base_url}/app{run.library.path}/scans")
    page.get_by_role("link", name="Upload a scan").click()
    page.get_by_label("Label", exact=True).fill(f"{label}, scanned")
    # the select's name holds its options once they load, so the label is matched by prefix
    page.get_by_label(re.compile("^Scan of")).select_option(label=label)
    page.get_by_label("File", exact=True).set_input_files(
        files=[{"name": name, "mimeType": "application/pdf", "buffer": b"%" * size}]
    )
    assert_accessible(page)
    page.get_by_role("button", name="Upload").click()


@when("the librarian creates a book with no label")
def _no_label(run: Run) -> None:
    fill_book(run.open(), "")


@when(parsers.parse('two pages open the edit form of "{label}" and each saves a genre in turn'))
def _two_pages(run: Run, label: str) -> None:
    pages = []
    for genre in ("poetry", "fiction"):
        page = run.open("books")
        page.get_by_role("row", name=label).click()
        page.get_by_role("button", name="Edit").click()
        page.get_by_label("Genre", exact=True).select_option(genre)
        pages.append((page, genre))
    first, second = pages
    first[0].get_by_role("button", name="Save").click()
    expect(first[0].get_by_role("button", name="Edit")).to_be_visible()
    second[0].get_by_role("button", name="Save").click()


@then("the detail of the scan names the book and offers its content")
def _scan_detail(run: Run) -> None:
    page = run.page
    expect(page.get_by_role("heading", level=1, name="Dune, scanned", exact=True)).to_be_visible()
    # the detail names the book by its id, as a button (friction.md)
    expect(page.get_by_role("definition").get_by_role("button")).to_have_count(1)
    # the layer's detail offers no content (friction.md): the app's "Content" page offers it as a download
    page.get_by_role("link", name="Content", exact=True).click()
    with page.expect_download() as download:
        page.get_by_role("link", name="Download scan.pdf").click()
    assert download.value.suggested_filename == "scan.pdf", "the download is not named as uploaded"
    path = download.value.path()
    assert path is not None, "the download has no file"
    assert Path(path).stat().st_size == 256, "the download is not the 256 bytes uploaded"


@then(parsers.parse('the form says "{message}" and the librarian stays on it'))
def _required(run: Run, message: str) -> None:
    page = run.page
    expect(page.get_by_text(message)).to_be_visible()
    expect(page).to_have_url(re.compile(r"/books/new$"))


@then(parsers.parse('the second page shows "{message}"'))
def _stale(run: Run, message: str) -> None:
    expect(run.page.get_by_text(message)).to_be_visible()


@then("the page is accessible")
def _accessible(run: Run) -> None:
    assert_accessible(run.page)
