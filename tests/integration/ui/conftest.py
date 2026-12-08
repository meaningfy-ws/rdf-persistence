"""The fixtures of the ``ui`` lane: the toy and the built page on loopback, Chromium at 1280 by 720.

Headless, no retries (a flaky test is quarantined, not retried). Each xdist worker serves its own
toy and starts its own browser.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Playwright

from tests.integration.ui.app import DIST, UiApp, build_ui_app
from tests.integration.ui.browser import require_chromium
from tests.loopback import serve_on_loopback

VIEWPORT = {"width": 1280, "height": 720}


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
