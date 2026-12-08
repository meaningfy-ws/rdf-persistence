"""The ``ui`` lane's own fixtures: the served page, the accessibility check, the browser guard (react-layer D-10)."""

import json
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page

from tests.integration.ui.a11y import assert_accessible
from tests.integration.ui.app import UiApp
from tests.integration.ui.browser import require_chromium

UI_DIR = Path(__file__).parent
ROOT = UI_DIR.parents[2]
NO_ALT = UI_DIR / "fixtures" / "no-alt.html"
ACCESSIBLE = UI_DIR / "fixtures" / "accessible.html"
CONTAINERS_SELECTION = "(integration or e2e) and not client and not ui"


@pytest.mark.spec(none="tooling")
@pytest.mark.parametrize("path", ["/app/", "/app/any/deep/path"])
def test_the_built_page_answers_at_the_app_root_and_at_any_deep_path(
    ui_app: UiApp, path: str
) -> None:
    """TC-3.1-1: the page of ``web/dist``, whatever the route below ``/app/``."""
    answer = httpx.get(f"{ui_app.base_url}{path}")

    assert answer.status_code == 200, f"{path} answered {answer.status_code}"
    assert 'id="root"' in answer.text, f"{path} did not answer the built page"


@pytest.mark.spec(none="tooling")
def test_the_toys_routes_answer_beside_the_page(ui_app: UiApp) -> None:
    """TC-3.1-1: the page does not shadow the toy's own listing."""
    answer = httpx.get(f"{ui_app.base_url}/libraries", headers=ui_app.service.bearer("owner"))

    assert answer.status_code == 200, f"GET /libraries answered {answer.status_code}"
    assert "json" in answer.headers["content-type"], (
        "GET /libraries did not answer the toy's listing"
    )


@pytest.mark.spec(none="tooling")
def test_an_image_without_alt_fails_the_accessibility_check_naming_the_rule(
    ui_app: UiApp, page: Page
) -> None:
    """TC-3.1-2: ``image-alt`` is critical and not accepted."""
    with ui_app.serving(NO_ALT):
        page.goto(f"{ui_app.base_url}/app/")
        with pytest.raises(AssertionError, match="image-alt"):
            assert_accessible(page)


@pytest.mark.spec(none="tooling")
def test_an_accessible_page_passes_and_an_accepted_violation_is_let_through(
    ui_app: UiApp, page: Page, tmp_path: Path
) -> None:
    accepted = tmp_path / "accepted.json"
    accepted.write_text(
        json.dumps([{"rule": "image-alt", "selector": "img", "issue": "x", "date": "2026-12-08"}])
    )
    with ui_app.serving(ACCESSIBLE):
        page.goto(f"{ui_app.base_url}/app/")
        assert_accessible(page)
    with ui_app.serving(NO_ALT):
        page.goto(f"{ui_app.base_url}/app/")
        assert_accessible(page, accepted=accepted)


def collected(selection: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", selection, str(UI_DIR)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.spec(none="tooling")
def test_the_container_lane_selection_collects_nothing_of_this_folder() -> None:
    """TC-3.1-4: the container lane's selection leaves the browser tests out; ``ui`` finds them."""
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")

    assert f'-m "{CONTAINERS_SELECTION} ' in makefile, "the container lane's selection moved"
    assert "test_lane.py" not in collected(CONTAINERS_SELECTION).stdout, "the lane would run them"
    assert "test_lane.py" in collected("ui").stdout, "the folder's tests carry no ui marker"


@pytest.mark.spec(none="tooling")
@pytest.mark.parametrize(
    ("installed", "fails"), [(False, True), (True, False)], ids=["missing", "present"]
)
def test_a_missing_browser_fails_naming_the_make_target(
    tmp_path: Path, installed: bool, fails: bool
) -> None:
    """TC-3.1-5: no browser is a failure that says what to run, not a skip."""
    executable = tmp_path / "chrome"
    if installed:
        executable.write_text("")

    if fails:
        with pytest.raises(pytest.fail.Exception, match="run make ui-browsers"):
            require_chromium(executable)
    else:
        require_chromium(executable)
