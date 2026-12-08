"""The fixtures of the ``ui`` lane: the toy and the built page on loopback, Chromium at 1280 by 720.

Headless, no retries (a flaky test is quarantined, not retried). Each xdist worker serves its own
toy and starts its own browser.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest
from playwright.sync_api import Browser, Page, Playwright

from tests.integration.ui.app import DIST, UiApp, build_ui_app
from tests.integration.ui.browser import require_chromium
from tests.loopback import serve_on_loopback
from tests.toy_service import DUNE_BODY, TENANT_BODY, principal_of

VIEWPORT = {"width": 1280, "height": 720}
LIBRARIAN, REVIEWER_A, REVIEWER_B, ADMINISTRATOR = "librarian", "reviewer-a", "reviewer-b", "admin"
# who the stories use and the roles each is granted on a new tenant (the librarian creates it, so holds its role)
GRANTED = {
    REVIEWER_A: ("reader", "reviewer"),
    REVIEWER_B: ("reader", "reviewer"),
    ADMINISTRATOR: ("librarian",),
}


@pytest.fixture(scope="session", autouse=True)
def _chromium_installed(playwright: Playwright) -> None:
    require_chromium(Path(playwright.chromium.executable_path))


@pytest.fixture(scope="session")
def ui_app() -> Iterator[UiApp]:
    if not (DIST / "index.html").exists():
        pytest.fail(f"{DIST / 'index.html'} is missing: run make build-web", pytrace=False)
    holder: list[UiApp] = []
    for base_url in serve_on_loopback(lambda: build_ui_app(holder)):
        holder[0].base_url = base_url
        yield holder[0]


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict) -> dict:
    return {**browser_context_args, "viewport": VIEWPORT}


@dataclass
class Library:
    """A tenant made for one scenario, and the API calls the journeys set it up with (UI-6)."""

    app: UiApp
    path: str  # `/libraries/<id>`
    iri: str
    http: httpx.Client = field(repr=False)

    def token(self, who: str) -> str:
        """The bearer token of the principal ``who`` (a name the stories use)."""
        return self.app.service.bearer(who)["Authorization"].removeprefix("Bearer ")

    def call(self, method: str, path: str, who: str = LIBRARIAN, **request: Any) -> httpx.Response:
        """One API call as ``who``; a refusal fails the test with the answer."""
        headers = {"Authorization": f"Bearer {self.token(who)}", **request.pop("headers", {})}
        answer = self.http.request(method, path, headers=headers, **request)
        assert answer.is_success, f"{method} {path} as {who}: {answer.status_code} {answer.text}"
        return answer

    def grant(self, who: str, *roles: str) -> None:
        """Give the principal ``who`` the tenant-level ``roles``, beside the grants there are."""
        held = self.call("GET", f"{self.path}/grants")
        grants = held.json().get("grants") or []
        added = [{"assignee": principal_of(who), "target": self.iri, "role": r} for r in roles]
        self.call(
            "PUT",
            f"{self.path}/grants",
            json={**held.json(), "grants": [*grants, *added]},
            headers={"If-Match": held.headers["etag"]},
        )

    def create_book(self, label: str = "Dune", **slots: Any) -> str:
        """A book through the API as the librarian; gives its id."""
        body = {**DUNE_BODY, "label": label, **slots}
        return (
            self.call("POST", f"{self.path}/books", json=body)
            .headers["location"]
            .rsplit("/", 1)[-1]
        )

    def create_author(self, label: str = "Herbert") -> str:
        """An author through the API as the librarian; gives its IRI, the value of a book's ``written_by``."""
        body = {"label": label, "description": "An author."}
        made = self.call("POST", f"{self.path}/authors", json=body)
        return self.call("GET", made.headers["location"]).json()["id"]

    def assign(self, book_id: str, *who: str) -> None:
        """Put the principals ``who`` as the assignees of the book (DD-9)."""
        path = f"{self.path}/books/{book_id}"
        etag = self.call("GET", path).headers["etag"]
        self.call(
            "PUT",
            f"{path}/assignees",
            json={"assigned_to": [principal_of(name) for name in who]},
            headers={"If-Match": etag},
        )


@pytest.fixture
def library(ui_app: UiApp) -> Iterator[Library]:
    """A new tenant for the scenario, made by the librarian; reviewers A and B and the administrator hold their roles."""
    with httpx.Client(base_url=ui_app.base_url) as http:
        probe = Library(ui_app, "", "", http)
        made = probe.call("POST", "/libraries", json=TENANT_BODY)
        tenant = Library(ui_app, made.headers["location"], made.json()["id"], http)
        for who, roles in GRANTED.items():
            tenant.grant(who, *roles)
        yield tenant


@pytest.fixture
def open_app(browser: Browser, library: Library) -> Iterator[Callable[[str, str], Page]]:
    """``open_app(who, path)``: a page in its own browser context, the token of ``who`` in ``sessionStorage``
    before the app loads (UI-2, no login screen), opened at ``path`` below ``/app/``. Call it twice for two people."""
    contexts = []

    def opened(who: str, path: str = "") -> Page:
        context = browser.new_context(viewport=VIEWPORT)
        contexts.append(context)
        context.add_init_script(f"sessionStorage.setItem('rp-token', '{library.token(who)}')")
        page = context.new_page()
        page.goto(f"{library.app.base_url}/app/{path}")
        return page

    yield opened
    for context in contexts:
        context.close()
