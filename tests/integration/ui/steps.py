"""Step bodies that more than one journey of the ``ui`` lane uses, kept here so no test module imports another."""

import re

from playwright.sync_api import Locator, Page, expect

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.conftest import REVIEWER_A, Library
from tests.toy_service import principal_of


def fill_book(page: Page, label: str) -> None:
    """Open the new-book form from the list of books and fill its label."""
    page.get_by_role("navigation", name="Classes", exact=True).get_by_role(
        "link", name="Book", exact=True
    ).click()
    page.get_by_role("link", name="New").click()
    if label:
        page.get_by_label("Label", exact=True).fill(label)
    page.get_by_role("button", name="Save").click()


def upload_scan(page: Page, library: Library, label: str, name: str, size: int) -> None:
    """From any page: open the scan form of the library, fill it for the book ``label`` and upload."""
    page.goto(f"{library.app.base_url}/app{library.path}/scans")
    page.get_by_role("link", name="Upload a scan").click()
    page.get_by_label("Label", exact=True).fill(f"{label}, scanned")
    # the select's name holds its options once they load, so the label is matched by prefix
    page.get_by_label(re.compile("^Scan of")).select_option(label=label)
    page.get_by_label("File", exact=True).set_input_files(
        files=[{"name": name, "mimeType": "application/pdf", "buffer": b"%" * size}]
    )
    assert_accessible(page)
    page.get_by_role("button", name="Upload").click()


def discussion(page: Page):
    return page.get_by_role("region", name="Discussion", exact=True)


def assign_reviewer_a(page: Page) -> None:
    """From a book's detail: open its Assignees page, give it reviewer A, save, and check the page."""
    page.get_by_role("link", name="Assignees", exact=True).click()
    expect(page.get_by_role("heading", level=1, name="Assignees", exact=True)).to_be_visible()
    page.get_by_label("Assignees (one principal per line)").fill(principal_of(REVIEWER_A))
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_role("status")).to_have_text("Saved")
    assert_accessible(page)


def status(page: Page, state: str) -> Locator:
    """The detail's workflow status, shown as `<workflow>:<state>` (friction.md)."""
    return page.get_by_role("definition").get_by_text(re.compile(f":{state}$"))


def move(page: Page, state: str, comment: str) -> None:
    """One move of the book on the detail's moves panel."""
    page.get_by_role("textbox", name=f"Comment for {state}", exact=True).fill(comment)
    page.get_by_role("button", name=f"Move to {state}", exact=True).click()
