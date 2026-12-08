"""The browser guard of the ``ui`` lane: a missing Chromium is a failure that names what to run."""

from pathlib import Path

import pytest


def require_chromium(executable: Path) -> None:
    """Fail, naming ``make ui-browsers``, unless the Chromium Playwright would launch is installed."""
    if not executable.exists():
        pytest.fail(
            f"Chromium is not installed ({executable}): run make ui-browsers", pytrace=False
        )
