"""The batch write has one call site in the entrypoints (file-routes-per-class D-12, TC-3.6b)."""

import re
from pathlib import Path

import pytest

import rdf_persistence.api as api

ENTRYPOINTS = Path(api.__file__).parent / "entrypoints"

pytestmark = pytest.mark.spec(none="tooling")


def test_tc_3_6b_aggregates_write_all_is_called_in_kit_writes_alone() -> None:
    found = {
        path.name
        for path in ENTRYPOINTS.rglob("*.py")
        if "generated" not in path.parts
        and re.search(r"\.aggregates\.write_all\(", path.read_text())
    }
    assert found == {"kit_writes.py"}, "the call is written once, in kit_writes.py"
