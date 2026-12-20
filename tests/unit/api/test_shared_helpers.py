"""The two shared helpers of the file and dump routes have one home each (file-routes-per-class D-12, TC-3.5b)."""

import re
from pathlib import Path

import pytest

import rdf_persistence.api as api

API = Path(api.__file__).parent

pytestmark = pytest.mark.spec(none="tooling")


@pytest.mark.parametrize(
    ("pattern", "home"),
    [
        pytest.param(r"""["']attachment""", "entrypoints/responses.py", id="content-disposition"),
        pytest.param(r"\bfiles\.delete\(", "services/file_removal.py", id="delete-blob"),
    ],
)
def test_tc_3_5b_the_text_of_a_helper_is_in_its_module_only(pattern: str, home: str) -> None:
    found = {
        str(path.relative_to(API))
        for path in API.rglob("*.py")
        if "generated" not in path.parts and re.search(pattern, path.read_text())
    }
    assert found == {home}, f"{pattern!r} is written in {home} alone"
