"""The marking script turns the hand map into `spec` markers in the test files (D-7, TC-10).

Every case runs the script on `tmp_path` copies, never on the real tests.
"""

import csv
import json
from pathlib import Path

import pytest

from tests.audit.mark_from_map import main

pytestmark = pytest.mark.spec("rp-developer-checks", "Every test is mapped to what it serves")

HEADER = ["test", "level", "capability", "requirement", "scenario", "confidence", "evidence"]
STORE = "tests/unit/x/test_store.py"
LOOKUP = "tests/feature/test_lookup.py"
MODULE_A = "tests/unit/x/test_a.py"

_STORE_SOURCE = '''"""Store tests."""

import pytest
from x import store


def test_a():
    pass


def test_b():
    pass


def test_c():
    pass


def test_d():
    pass
'''
_STORE_MARKED_C = (
    "@pytest.mark.spec('rp-store', 'Aggregates are stored', 'a removed aggregate', "
    "confidence='medium', part=True)"
)
_STORE_EXPECTED = f'''"""Store tests."""

import pytest
from x import store

pytestmark = pytest.mark.spec('rp-store', 'Aggregates are stored')


def test_a():
    pass


def test_b():
    pass


{_STORE_MARKED_C}
def test_c():
    pass


@pytest.mark.spec(none='tooling')
def test_d():
    pass
'''
_STORE_ROWS = [
    [f"{STORE}::test_a", "requirement", "rp-store", "Aggregates are stored", "", "high", "name"],
    [f"{STORE}::test_a", "requirement", "rp-store", "Aggregates are stored", "", "high", "name"],
    [f"{STORE}::test_b", "requirement", "rp-store", "Aggregates are stored", "", "high", "code"],
    [
        f"{STORE}::test_c",
        "scenario",
        "rp-store",
        "Aggregates are stored",
        "a removed aggregate",
        "medium",
        "name; part",
    ],
    [f"{STORE}::test_d", "none", "", "", "", "none", "tooling"],
]

_LOOKUP_SOURCE = """import pytest
from pytest_bdd import scenarios

scenarios("lookup.feature")
"""
_LOOKUP_EXPECTED = """import pytest
from pytest_bdd import scenarios

pytestmark = pytest.mark.spec('rp-x', 'R')
SPEC_SCENARIOS = {'An unknown id is refused': pytest.mark.spec('rp-x', 'R', 'an unknown id')}

scenarios("lookup.feature")
"""
_LOOKUP_ROWS = [
    [f"{LOOKUP}::test_a_known_id_is_found", "requirement", "rp-x", "R", "", "high", "name"],
    [
        f"{LOOKUP}::test_an_unknown_id_is_refused",
        "scenario",
        "rp-x",
        "R",
        "an unknown id",
        "high",
        "name",
    ],
]
_LOOKUP_TITLES = {
    f"{LOOKUP}::test_a_known_id_is_found": "A known id is found",
    f"{LOOKUP}::test_an_unknown_id_is_refused": "An unknown id is refused",
}

_CLASS_SOURCE = """import pytest


class TestA:
    def test_x(self):
        pass


class TestB:
    @pytest.mark.parametrize("v", [1])
    def test_x(self, v):
        pass
"""
_CLASS_EXPECTED = """import pytest

pytestmark = pytest.mark.spec('rp-a', 'R1')


class TestA:
    def test_x(self):
        pass


class TestB:
    @pytest.mark.spec('rp-a', 'R2')
    @pytest.mark.parametrize("v", [1])
    def test_x(self, v):
        pass
"""
_CLASS_ROWS = [
    [f"{MODULE_A}::TestA::test_x", "requirement", "rp-a", "R1", "", "high", "name"],
    [f"{MODULE_A}::TestB::test_x", "requirement", "rp-a", "R2", "", "high", "name"],
]

_FUTURE_SOURCE = '''"""Doc."""

from __future__ import annotations

from x import y


def test_a():
    pass
'''
_FUTURE_EXPECTED = '''"""Doc."""

from __future__ import annotations

import pytest

from x import y

pytestmark = pytest.mark.spec('rp-a', 'R')


def test_a():
    pass
'''
_FUTURE_ROWS = [[f"{MODULE_A}::test_a", "requirement", "rp-a", "R", "", "high", "name"]]

_SLOW_SOURCE = """import pytest

pytestmark = pytest.mark.slow


def test_a():
    pass
"""
_SLOW_EXPECTED = """import pytest

pytestmark = [pytest.mark.slow, pytest.mark.spec('rp-a', 'R')]


def test_a():
    pass
"""

_NO_DEFAULT_SOURCE = """import pytest


def test_a():
    pass


def test_b():
    pass
"""
_NO_DEFAULT_EXPECTED = """import pytest


@pytest.mark.spec('rp-a', 'R1')
@pytest.mark.spec('rp-a', 'R2')
def test_a():
    pass


@pytest.mark.spec('rp-a', 'R1')
@pytest.mark.spec('rp-a', 'R3')
def test_b():
    pass
"""
_NO_DEFAULT_ROWS = [
    [f"{MODULE_A}::test_a", "requirement", "rp-a", "R1", "", "high", "name"],
    [f"{MODULE_A}::test_a", "requirement", "rp-a", "R2", "", "high", "name"],
    [f"{MODULE_A}::test_b", "requirement", "rp-a", "R1", "", "high", "name"],
    [f"{MODULE_A}::test_b", "requirement", "rp-a", "R3", "", "high", "name"],
]

CASES = [
    pytest.param(STORE, _STORE_SOURCE, _STORE_ROWS, {}, _STORE_EXPECTED, id="example-1-unit-file"),
    pytest.param(
        LOOKUP, _LOOKUP_SOURCE, _LOOKUP_ROWS, _LOOKUP_TITLES, _LOOKUP_EXPECTED, id="feature-table"
    ),
    pytest.param(MODULE_A, _CLASS_SOURCE, _CLASS_ROWS, {}, _CLASS_EXPECTED, id="class-method"),
    pytest.param(
        MODULE_A,
        _FUTURE_SOURCE,
        _FUTURE_ROWS,
        {},
        _FUTURE_EXPECTED,
        id="docstring-future-no-pytest",
    ),
    pytest.param(
        MODULE_A,
        _SLOW_SOURCE,
        _FUTURE_ROWS,
        {},
        _SLOW_EXPECTED,
        id="slow-pytestmark-becomes-list",
    ),
    pytest.param(
        MODULE_A,
        _NO_DEFAULT_SOURCE,
        _NO_DEFAULT_ROWS,
        {},
        _NO_DEFAULT_EXPECTED,
        id="no-one-row-function",
    ),
]


def _run(tmp_path: Path, source_path: str, source: str, rows: list[list[str]], titles: dict):
    """Write the three inputs under `tmp_path` and run the script on them."""
    target = tmp_path / source_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    map_path = tmp_path / "map.csv"
    with map_path.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows([HEADER, *rows])
    records = [
        {"nodeid": test, "function": test, "markers": [], "source": "none", "title": title}
        for test, title in titles.items()
    ]
    records_path = tmp_path / "records.json"
    records_path.write_text(json.dumps({"records": records, "problems": []}), encoding="utf-8")
    exit_code = main([str(map_path), str(records_path), str(tmp_path)])
    return exit_code, target


@pytest.mark.parametrize(("source_path", "source", "rows", "titles", "expected"), CASES)
def test_the_script_writes_the_markers_of_each_shape(
    tmp_path, source_path, source, rows, titles, expected
):
    exit_code, target = _run(tmp_path, source_path, source, rows, titles)
    assert exit_code == 0, "the script exits 0"
    assert target.read_text(encoding="utf-8") == expected, "the file holds the expected markers"


@pytest.mark.parametrize(("source_path", "source", "rows", "titles", "expected"), CASES)
def test_a_second_run_changes_nothing(tmp_path, source_path, source, rows, titles, expected):
    _, target = _run(tmp_path, source_path, source, rows, titles)
    _run(tmp_path, source_path, target.read_text(encoding="utf-8"), rows, titles)
    assert target.read_text(encoding="utf-8") == expected, "the second run left the file as it was"


def test_the_script_lists_what_the_lead_reads(tmp_path, capsys):
    rows = [
        [f"{MODULE_A}::test_a", "requirement", "rp-a", "R", "", "high", "name"],
        [f"{MODULE_A}::test_a", "requirement", "rp-a", "R", "", "high", "name"],
        [f"{MODULE_A}::test_b", "requirement", "rp-a", "R", "", "medium", "name; part"],
        [f"{MODULE_A}::test_c", "requirement", "rp-a", "R", "", "high", "covers part of R"],
        [f"{MODULE_A}::test_gone", "requirement", "rp-a", "R", "", "high", "name"],
    ]
    source = "import pytest\n\n\ndef test_a():\n    pass\n\n\ndef test_b():\n    pass\n"
    source += "\n\ndef test_c():\n    pass\n"
    _run(tmp_path, MODULE_A, source, rows, {})
    out = capsys.readouterr().out
    assert "duplicates dropped: 1" in out, "the duplicate row is counted"
    assert f"part flagged: {MODULE_A}::test_b" in out, "the token row is listed"
    assert f"part not flagged: {MODULE_A}::test_c" in out, "the word-only row is listed"
    assert f"unplaced: {MODULE_A}::test_gone" in out, "a test with no def and no title is unplaced"
    assert "functions marked: 1" in out, "only test_b differs from the default"
