"""The ``spec`` markers become map rows: D-3 (pure) and D-2 (against real pytest, RISK-4)."""

import json
from pathlib import Path

import pytest

from tests.audit.spec_markers import MalformedMarkerError, MapRow, SpecMarker, marker_to_row

pytestmark = pytest.mark.spec("rp-developer-checks", "Every test is mapped to what it serves")

TEST = "tests/unit/x/test_store.py::test_a"


def _marker(*args: str, **kwargs: object) -> SpecMarker:
    return SpecMarker(args=args, kwargs=tuple(sorted(kwargs.items())))


@pytest.mark.parametrize(
    ("marker", "expected"),
    [
        (
            _marker("c"),
            MapRow(TEST, "capability", "c", "", "", "high", "marker"),
        ),
        (
            _marker("c", "R"),
            MapRow(TEST, "requirement", "c", "R", "", "high", "marker"),
        ),
        (
            _marker("c", "R", "s"),
            MapRow(TEST, "scenario", "c", "R", "s", "high", "marker"),
        ),
        (
            _marker("c", "R", confidence="medium", part=True),
            MapRow(TEST, "requirement", "c", "R", "", "medium", "marker; part"),
        ),
        (
            _marker("c", confidence="low"),
            MapRow(TEST, "capability", "c", "", "", "low", "marker"),
        ),
        (
            _marker("c", "R", part=False),
            MapRow(TEST, "requirement", "c", "R", "", "high", "marker"),
        ),
        (
            _marker(none="tooling"),
            MapRow(TEST, "none", "", "", "", "none", "tooling; marker"),
        ),
    ],
    ids=[
        "capability",
        "requirement",
        "scenario",
        "medium-part",
        "low",
        "part-false",
        "none",
    ],
)
def test_marker_gives_its_row(marker: SpecMarker, expected: MapRow) -> None:
    assert marker_to_row(marker, TEST) == expected, "the D-3 table gives this row"


@pytest.mark.parametrize(
    ("marker", "complaint"),
    [
        (_marker(), "no capability"),
        (_marker(confidence="high"), "no capability"),
        (_marker("c", none="tooling"), "none"),
        (_marker(none="tooling", part=True), "none"),
        (_marker("c", "R", "s", "extra"), "more than three"),
        (_marker("c", colour="red"), "unknown keyword colour"),
        (_marker("c", confidence="certain"), "confidence"),
    ],
    ids=[
        "empty",
        "keyword-only",
        "none-and-positional",
        "none-and-part",
        "four-positional",
        "unknown-keyword",
        "bad-confidence",
    ],
)
@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a malformed marker",
)
def test_malformed_marker_gives_no_row(marker: SpecMarker, complaint: str) -> None:
    with pytest.raises(MalformedMarkerError, match=complaint):
        marker_to_row(marker, TEST)


def _collect(pytester: pytest.Pytester, source: str) -> dict:
    """Collect ``source`` with the plugin in real pytest; return the JSON document."""
    pytester.makeini("[pytest]\nmarkers =\n    spec: what the test serves\n")
    pytester.makepyfile(test_mod=source)
    out = pytester.path / "markers.json"
    result = pytester.runpytest(
        "--collect-only",
        "--strict-markers",
        "-p",
        "tests.audit.spec_markers",
        "--spec-markers-out",
        str(out),
    )
    assert result.ret == 0, f"collection succeeds, got exit {result.ret}"
    return json.loads(Path(out).read_text(encoding="utf-8"))


def _by_function(document: dict) -> dict[str, dict]:
    return {record["function"].split("::", 1)[1]: record for record in document["records"]}


def _spec(*args: str) -> dict:
    return {"args": list(args), "kwargs": {}}


def test_strict_markers_accepts_spec(pytestconfig: pytest.Config) -> None:
    registered = [line.split(":", 1)[0] for line in pytestconfig.getini("markers")]
    assert "spec" in registered, "pytest.ini registers the spec marker"


@pytest.mark.spec(
    "rp-developer-checks",
    "Every test is mapped to what it serves",
    "a test's own marker replaces its module's default",
)
def test_own_marker_replaces_the_module_default(pytester: pytest.Pytester) -> None:
    records = _by_function(
        _collect(
            pytester,
            "import pytest\n"
            "pytestmark = pytest.mark.spec('rp-a', 'R-A')\n"
            "@pytest.mark.spec('rp-b', 'R-B', 's')\n"
            "def test_own(): pass\n"
            "def test_plain(): pass\n",
        )
    )

    own, plain = records["test_own"], records["test_plain"]
    assert own["markers"] == [_spec("rp-b", "R-B", "s")], "the module default is replaced"
    assert own["source"] == "own", "a function's marker is own"
    assert plain["markers"] == [_spec("rp-a", "R-A")], "an unmarked test takes the default"
    assert plain["source"] == "module", "the default comes from the module"


def test_closest_of_class_and_module_wins(pytester: pytest.Pytester) -> None:
    records = _by_function(
        _collect(
            pytester,
            "import pytest\n"
            "pytestmark = pytest.mark.spec('rp-m')\n"
            "@pytest.mark.spec('rp-c')\n"
            "class TestMarked:\n"
            "    def test_inherits(self): pass\n"
            "    @pytest.mark.spec('rp-f')\n"
            "    def test_overrides(self): pass\n"
            "class TestBare:\n"
            "    def test_default(self): pass\n",
        )
    )

    assert records["TestMarked::test_inherits"]["markers"] == [_spec("rp-c")], "class beats module"
    assert records["TestMarked::test_inherits"]["source"] == "own", "a class's marker is own"
    assert records["TestMarked::test_overrides"]["markers"] == [_spec("rp-f")], "method beats class"
    assert records["TestBare::test_default"]["markers"] == [_spec("rp-m")], "no class mark: module"
    assert records["TestBare::test_default"]["source"] == "module", "module source"


@pytest.mark.spec(
    "rp-developer-checks",
    "Every test is mapped to what it serves",
    "a test that serves several scenarios",
)
def test_several_markers_and_disagreeing_cases(pytester: pytest.Pytester) -> None:
    document = _collect(
        pytester,
        "import pytest\n"
        "@pytest.mark.spec('rp-a', 'R', 's1')\n"
        "@pytest.mark.spec('rp-a', 'R', 's2')\n"
        "def test_two(): pass\n"
        "@pytest.mark.spec('rp-a', 'R')\n"
        "@pytest.mark.spec('rp-a', 'R')\n"
        "def test_twice(): pass\n"
        "@pytest.mark.spec('rp-a', 'R')\n"
        "@pytest.mark.parametrize('x', [1, 2])\n"
        "def test_agree(x): pass\n"
        "@pytest.mark.parametrize('x', [1, pytest.param(2, marks=pytest.mark.spec('rp-b'))])\n"
        "def test_differ(x): pass\n"
        "def test_unmarked(): pass\n",
    )

    records = _by_function(document)
    assert len(records["test_two"]["markers"]) == 2, "two different markers give two"
    assert len(records["test_twice"]["markers"]) == 1, "identical markers give one"
    assert records["test_unmarked"]["source"] == "none", "no marker anywhere: none"
    assert records["test_unmarked"]["markers"] == [], "and no markers"
    assert [(p["kind"], p["nodeid"].split("::", 1)[1]) for p in document["problems"]] == [
        ("cases disagree", "test_differ")
    ], "only the function whose cases differ is reported, once"


FEATURE = "Feature: F\n  Scenario: Alpha\n    Given a step\n  Scenario: Beta\n    Given a step\n"
STEPS = (
    "import pytest\n"
    "from pytest_bdd import given, scenario, scenarios\n"
    "@given('a step')\n"
    "def _step(): pass\n"
)
APPLY_TABLE = (
    "from tests.audit.spec_markers import apply_scenario_table\n"
    "def pytest_collection_modifyitems(items):\n"
    "    for item in items:\n"
    "        apply_scenario_table(item)\n"
)


def _collect_feature(pytester: pytest.Pytester, source: str) -> dict:
    pytester.makefile(".feature", test_mod=FEATURE)
    pytester.makeconftest(APPLY_TABLE)
    return _collect(pytester, STEPS + source)


@pytest.mark.spec(
    "rp-developer-checks", "Every test is mapped to what it serves", "a generated feature test"
)
def test_scenario_table_marks_generated_tests_and_unknown_title_is_reported(
    pytester: pytest.Pytester,
) -> None:
    """TC-5."""
    document = _collect_feature(
        pytester,
        "scenarios('test_mod.feature')\n"
        "SPEC_SCENARIOS = {'Alpha': [pytest.mark.spec('rp-a', 'R')],"
        " 'Nope': pytest.mark.spec('rp-x')}\n",
    )

    records = {r["title"]: r for r in document["records"]}
    assert records["Alpha"]["markers"] == [_spec("rp-a", "R")], "the table's marker is on the test"
    assert records["Alpha"]["source"] == "own", "it sits on the function node"
    assert records["Beta"]["source"] == "none", "a title outside the table keeps no marker"
    assert [(p["kind"], p["detail"]) for p in document["problems"]] == [
        ("unknown scenario title", "Nope")
    ], "only the key matching no title is reported"


def test_a_title_held_by_two_tests_is_reported(pytester: pytest.Pytester) -> None:
    document = _collect_feature(
        pytester,
        "@scenario('test_mod.feature', 'Alpha')\ndef test_one(): pass\n"
        "@scenario('test_mod.feature', 'Alpha')\ndef test_two(): pass\n",
    )

    assert [(p["kind"], p["detail"]) for p in document["problems"]] == [
        ("duplicate title", "Alpha")
    ], "two tests of one module with one title are reported once"
