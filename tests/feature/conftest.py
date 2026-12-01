"""Tags of the feature files: ``@stage2`` skips a scenario that needs a route not built yet."""

from collections.abc import Callable
from typing import Any

import pytest

STAGE2 = "needs the routes of tenant-prefix-registry stage 2"


def pytest_bdd_apply_tag(tag: str, function: Callable[..., Any]) -> bool | None:
    """Skip a ``@stage2`` scenario with its reason; leave every other tag to pytest-bdd."""
    if tag != "stage2":
        return None
    pytest.mark.skip(reason=STAGE2)(function)
    return True
