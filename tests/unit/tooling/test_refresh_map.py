"""The scenario-map tool generates the map from the plugin's records (scenario-map-from-markers)."""

import json
import subprocess
from pathlib import Path

import pytest

from tests.audit import refresh_map
from tests.audit.map_form import render
from tests.audit.map_generation import generate
from tests.audit.map_model import read_document
from tests.audit.refresh_map import (
    EXIT_COLLECTION_FAILED,
    EXIT_MALFORMED_MAP,
    EXIT_MAP_UNSOUND,
    EXIT_NEW_IDS,
    EXIT_OK,
    EXIT_REFUSED,
    main,
)

pytestmark = pytest.mark.spec("rp-developer-checks", confidence="medium")

HEADER = "test,level,capability,requirement,scenario,confidence,evidence"
KEPT_FIRST = "tests/unit/test_a.py::test_kept_first,scenario,cap,Req A,sc,high,name"
GONE = "tests/unit/test_a.py::test_gone,requirement,cap,Req B,,high,name"
NEW_ID = "tests/unit/test_b.py::TestKlass::test_new"
MARKED = ("cap", "Req P", "sc")


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_the_collect_command_runs_the_plugin_and_keeps_the_ids_in_their_order() -> None:
    command = " ".join(refresh_map.COLLECT_COMMAND)

    assert command == (
        "uv run pytest tests --collect-only -q -p no:randomly -p tests.audit.spec_markers "
        "--spec-markers-out temp/spec-markers.json"
    ), "D-1: the tool's own collection, writing the plugin's JSON under temp/"


def _map_text(*rows: str) -> str:
    return "\n".join((HEADER, *rows)) + "\n"


def _mark(*args: str, **kwargs: object) -> dict:
    return {"args": list(args), "kwargs": kwargs}


def _record(function: str, *markers: dict, source: str | None = None) -> dict:
    kind = source or ("own" if markers else "none")
    return {
        "nodeid": function,
        "function": function,
        "markers": list(markers),
        "source": kind,
        "title": None,
    }


def _document(*records: dict, problems: tuple[dict, ...] = ()) -> str:
    return json.dumps({"records": list(records), "problems": list(problems)})


def _unmarked(*ids: str) -> list[dict]:
    return [_record(test_id) for test_id in ids]


PADDING_IDS = tuple(f"tests/unit/test_pad.py::test_pad_{n}" for n in range(4))
PADDING_ROWS = tuple(f"{test_id},scenario,cap,Req P,sc,high,marker" for test_id in PADDING_IDS)
PADDING_RECORDS = [_record(test_id, _mark(*MARKED)) for test_id in PADDING_IDS]


def _run(
    tmp_path: Path, rows: tuple[str, ...], document: str, *flags: str
) -> tuple[int, Path, str]:
    """Run the tool on a map of `rows` and the records `document`; return status, map path, map text."""
    csv_path = tmp_path / "map.csv"
    original = _map_text(*rows)
    csv_path.write_text(original)
    records_path = tmp_path / "records.json"
    records_path.write_text(document)
    status = main(["--map", str(csv_path), "--records", str(records_path), *flags])
    return status, csv_path, original


TEST_X = "tests/unit/test_x.py::test_x"


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_main_writes_the_rows_of_the_markers_sorted_with_lf_endings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    records = [
        _record(
            "tests/unit/test_z.py::test_two", _mark("cap", "Req B", "s2"), _mark("cap", "Req A")
        ),
        _record("tests/unit/test_a.py::test_tool", _mark(none="tooling")),
        _record("tests/unit/test_a.py::test_module", _mark("cap"), source="module"),
    ]

    status, csv_path, _ = _run(tmp_path, (), _document(*records))

    assert status == EXIT_OK, "every test is mapped"
    assert (
        csv_path.read_bytes()
        == _map_text(
            "tests/unit/test_a.py::test_module,capability,cap,,,high,marker",
            "tests/unit/test_a.py::test_tool,none,,,,none,tooling; marker",
            "tests/unit/test_z.py::test_two,requirement,cap,Req A,,high,marker",
            "tests/unit/test_z.py::test_two,scenario,cap,Req B,s2,high,marker",
        ).encode()
    ), "rows of the delta spec's scenarios, sorted, one per marker, LF endings"
    assert capsys.readouterr().out.endswith("rows from markers: 4\n"), (
        "the run line counts the rows"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a test renamed inside its file",
)
def test_a_renamed_marked_test_keeps_its_mapping(tmp_path: Path) -> None:
    old = "tests/unit/test_r.py::test_x"
    new = "tests/unit/test_r.py::test_y"

    status, csv_path, _ = _run(
        tmp_path,
        (f"{old},scenario,cap,Req P,sc,high,marker", *PADDING_ROWS),
        _document(_record(new, _mark(*MARKED)), *PADDING_RECORDS),
    )

    assert status == EXIT_OK, "one id of five moving is under the guard"
    assert csv_path.read_text() == _map_text(
        *PADDING_ROWS, f"{new},scenario,cap,Req P,sc,high,marker"
    ), "the row follows the test, none is left for the old name"


@pytest.mark.spec(
    "rp-developer-checks", "Every test is mapped to what it serves", "refreshing a map in step"
)
def test_a_map_in_step_changes_no_byte_and_a_second_run_gives_the_same_bytes(
    tmp_path: Path,
) -> None:
    records = _document(*PADDING_RECORDS)
    unsorted_with_duplicate = (PADDING_ROWS[1], PADDING_ROWS[0], PADDING_ROWS[0], *PADDING_ROWS[2:])

    _, csv_path, _ = _run(tmp_path, unsorted_with_duplicate, records)
    first = csv_path.read_bytes()
    status = main(["--map", str(csv_path), "--records", str(tmp_path / "records.json")])

    assert status == EXIT_OK, "a map in step exits zero"
    assert csv_path.read_bytes() == first == _map_text(*PADDING_ROWS).encode(), (
        "sorted, duplicates dropped, and the second run changes no byte"
    )


@pytest.mark.spec(
    "rp-developer-checks", "Every test is mapped to what it serves", "two branches add tests"
)
def test_two_branches_regenerated_from_either_side_hold_the_rows_of_both(tmp_path: Path) -> None:
    first = _record("tests/unit/test_one.py::test_one", _mark("cap", "Req 1"))
    second = _record("tests/unit/test_two.py::test_two", _mark("cap", "Req 2"))
    side_one = (f"{first['function']},requirement,cap,Req 1,,high,marker", *PADDING_ROWS)
    side_two = (f"{second['function']},requirement,cap,Req 2,,high,marker", *PADDING_ROWS)

    texts = []
    for side in (side_one, side_two):
        status, csv_path, _ = _run(tmp_path, side, _document(first, second, *PADDING_RECORDS))
        assert status == EXIT_OK, "the union of the records is mapped"
        texts.append(csv_path.read_text())

    assert texts[0] == texts[1], "either side gives the same map"
    assert first["function"] in texts[0], "the first branch's test has a row"
    assert second["function"] in texts[0], "the second branch's test has a row"


@pytest.mark.parametrize(
    ("rows", "records", "code", "rewritten"),
    [
        pytest.param(
            (*PADDING_ROWS, f"{PADDING_IDS[0]},scenario,cap,Req Q,sc2,high,marker"),
            PADDING_RECORDS,
            EXIT_OK,
            True,
            id="rows-lost-but-no-id",
        ),
        pytest.param(
            tuple(row.replace("Req P", "Req Z") for row in PADDING_ROWS),
            PADDING_RECORDS,
            EXIT_OK,
            True,
            id="every-row-changed-no-id-lost",
        ),
        pytest.param(
            (*PADDING_ROWS, KEPT_FIRST, GONE),
            PADDING_RECORDS,
            EXIT_REFUSED,
            False,
            id="two-of-six-ids-lost",
        ),
    ],
)
@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_the_removal_guard_counts_ids_that_lose_every_row_not_changed_rows(
    tmp_path: Path, rows: tuple[str, ...], records: list[dict], code: int, rewritten: bool
) -> None:
    status, csv_path, original = _run(tmp_path, rows, _document(*records))

    assert status == code, "D-9: over a fifth of the committed ids gone is refused"
    assert (csv_path.read_text() != original) is rewritten, "a refused run leaves the map as it was"


PROBLEM = {"kind": "cases disagree", "nodeid": TEST_X, "detail": "2 different marker sets"}
MALFORMED_CASES = [
    pytest.param(_record(TEST_X, _mark()), (), id="marker-without-capability"),
    pytest.param(_record(TEST_X, _mark("cap", extra=1)), (), id="unknown-keyword"),
    pytest.param(_record(TEST_X, _mark("cap")), (PROBLEM,), id="problem-from-the-plugin"),
]


@pytest.mark.parametrize("check", [False, True], ids=["scenario-map", "check-map"])
@pytest.mark.parametrize(("record", "problems"), MALFORMED_CASES)
@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a malformed marker",
)
def test_a_malformed_marker_is_listed_and_fails_without_writing(
    tmp_path: Path,
    openspec_dir: Path,
    capsys: pytest.CaptureFixture[str],
    record: dict,
    problems: tuple[dict, ...],
    check: bool,
) -> None:
    flags = ("--check", "--openspec", str(openspec_dir)) if check else ()

    status, csv_path, original = _run(tmp_path, (), _document(record, problems=problems), *flags)

    out = capsys.readouterr().out
    assert status == EXIT_MAP_UNSOUND, "malformed markers fail both modes with exit 5"
    assert f"Malformed markers (1):\n  {TEST_X}" in out, "the test is listed under its heading"
    assert csv_path.read_text() == original, "nothing is written"


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_the_exit_is_one_only_when_a_test_has_no_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    records = _document(*_unmarked(NEW_ID), *PADDING_RECORDS)

    status, csv_path, _ = _run(tmp_path, (GONE, *PADDING_ROWS), records)

    out = capsys.readouterr().out
    assert status == EXIT_NEW_IDS, "an unmapped test is exit 1"
    assert csv_path.read_text() == _map_text(*PADDING_ROWS), "the vanished row is gone"
    assert "test_gone" in out, "removed ids are printed"
    assert f"New ids with no row (1):\n  {NEW_ID}" in out, "the unmapped test is printed"


@pytest.mark.parametrize(
    "document",
    [_document(), "not json", json.dumps({"records": [{"nodeid": "x"}], "problems": []})],
    ids=["no-records", "not-json", "record-without-fields"],
)
@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "the collection fails",
)
def test_a_collection_that_gives_no_usable_records_leaves_the_map_untouched(
    tmp_path: Path, document: str
) -> None:
    status, csv_path, original = _run(tmp_path, (KEPT_FIRST, GONE), document)

    assert status == EXIT_COLLECTION_FAILED, "a failed collection must exit non-zero"
    assert csv_path.read_text() == original, "a failed collection must not erase the map"


def test_the_two_ways_to_keep_the_map_have_their_own_exit_codes() -> None:
    codes = {
        EXIT_OK,
        EXIT_NEW_IDS,
        EXIT_COLLECTION_FAILED,
        EXIT_REFUSED,
        EXIT_MALFORMED_MAP,
        EXIT_MAP_UNSOUND,
    }

    assert len(codes) == 6, "each outcome needs its own status for the caller to tell them apart"


@pytest.mark.parametrize(
    "map_text",
    [
        "",
        "level,capability\nscenario,cap\n",
        f"{HEADER}\ntests/unit/test_a.py::test_kept_first,scenario\n",
    ],
    ids=["empty", "no-test-column", "short-row"],
)
def test_a_malformed_map_exits_with_a_message_and_stays_as_it_was(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], map_text: str
) -> None:
    csv_path = tmp_path / "map.csv"
    csv_path.write_text(map_text)
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(*_unmarked(NEW_ID)))

    status = main(["--map", str(csv_path), "--records", str(records_path)])

    assert status == EXIT_MALFORMED_MAP, "a malformed map must not end in a traceback"
    assert "malformed" in capsys.readouterr().out, "the message says what is wrong"
    assert csv_path.read_text() == map_text, "a malformed map is left as it was"


def test_a_failed_replace_leaves_the_map_whole_and_no_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    csv_path = tmp_path / "map.csv"
    original = _map_text(GONE, *PADDING_ROWS)
    csv_path.write_text(original)
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(*PADDING_RECORDS))

    def refuse(self: Path, target: Path) -> Path:
        raise OSError("disk gone")

    monkeypatch.setattr(Path, "replace", refuse)

    with pytest.raises(OSError, match="disk gone"):
        main(["--map", str(csv_path), "--records", str(records_path)])

    assert csv_path.read_text() == original, "the map is replaced whole or not at all"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["map.csv", "records.json"], (
        "the temporary file is removed when the replace fails"
    )


# --- `--check` (delivery-tooling-fixes D-1, T1, T2) ---------------------------------------------

CHECKED_TEST = "tests/unit/test_c.py::test_c"
UNMAPPED = "Unmapped ids"
UNKNOWN = "Unknown names"
INCONSISTENT = "Inconsistent rows"
NOT_GENERATED = "Not generated"


def _spec(requirements: dict[str, tuple[str, ...]], section: str = "ADDED") -> str:
    """A spec (or a delta, under its `## <section> Requirements` heading): each requirement, then its scenarios."""
    lines = [f"## {section} Requirements"]
    for name, scenarios in requirements.items():
        lines.append(f"### Requirement: {name}")
        lines += [f"#### Scenario: {scenario}" for scenario in scenarios]
    return "\n\n".join(lines) + "\n"


@pytest.fixture
def openspec_dir(tmp_path: Path) -> Path:
    """A living spec, an open change's deltas (one adding a scenario, one removing a requirement) and an archived one."""
    root = tmp_path / "openspec"
    files = {
        "specs/cap/spec.md": _spec({"Req A": ("sc",), "Req B": ("sc b",), "Req Gone": ()}),
        "changes/open-change/specs/cap/spec.md": _spec({"Req A": ("sc added",)}, "MODIFIED")
        + _spec({"Req Gone": ()}, "REMOVED"),
        "changes/open-change/specs/cap2/spec.md": _spec({"Req Open": ("sc open",)}),
        "changes/archive/2025-old/specs/cap3/spec.md": _spec({"Req Old": ()}),
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def _generated_map(records: tuple[dict, ...]) -> str:
    """The map `make scenario-map` writes from `records`: what a committed map in step holds."""
    return render(generate(read_document(_document(*records))[0]).rows)


def _check(
    tmp_path: Path,
    openspec_dir: Path,
    records: tuple[dict, ...],
    *flags: str,
    committed: tuple[dict, ...] | None = None,
) -> int:
    """Run `--check` on the marked `records` and return its status, after asserting the map's
    bytes did not change. The committed map is generated from `committed` (default: `records`)."""
    csv_path = tmp_path / "map.csv"
    original = _generated_map(records if committed is None else committed).encode()
    csv_path.write_bytes(original)
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(*records))
    args = ["--check", "--map", str(csv_path), "--records", str(records_path)]
    args += ["--openspec", str(openspec_dir), *flags]
    status = main(args)
    assert csv_path.read_bytes() == original, "--check writes nothing"
    assert not (tmp_path / "map.csv.tmp").exists(), "--check leaves no temporary file"
    return status


def _one_row(*fields: str) -> tuple[str, ...]:
    return (",".join([CHECKED_TEST, *fields]),)


SOUND_SCENARIO = ("scenario", "cap", "Req A", "sc", "high", "name")
# the test's marker (positional arguments, keywords) -> the heading its row is listed under
MARKER_CASES = [
    pytest.param(("cap", "Req A", "sc"), {}, None, id="sound-scenario"),
    pytest.param(("cap", "Req A"), {}, None, id="sound-requirement"),
    pytest.param(("cap",), {"confidence": "medium"}, None, id="sound-capability"),
    pytest.param((), {"none": "tooling"}, None, id="sound-none"),
    pytest.param((), {"none": "design decision PD-9"}, None, id="sound-none-decision"),
    pytest.param((), {"none": "none"}, INCONSISTENT, id="none-without-reason"),
    pytest.param(("cap", "Req A", "sc added"), {}, None, id="delta-scenario"),
    pytest.param(("cap", "Req Gone"), {}, None, id="removed-stays-known"),
    pytest.param(("cap", "Req A", "sc b"), {}, UNKNOWN, id="scenario-of-other-req"),
    pytest.param(("cap2", "Req Open", "sc open"), {}, None, id="open-change"),
    pytest.param(("cap", "Req Z", "sc"), {}, UNKNOWN, id="unknown-requirement"),
    pytest.param(("cap", "Req A", "nope"), {}, UNKNOWN, id="unknown-scenario"),
    pytest.param(("cap9",), {}, UNKNOWN, id="unknown-capability"),
    pytest.param(("cap3", "Req Old"), {}, UNKNOWN, id="archive-excluded"),
]


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a row names a requirement the specs do not hold",
    part=True,
)
@pytest.mark.parametrize(("args", "kwargs", "heading"), MARKER_CASES)
def test_check_judges_the_row_of_each_marker_and_writes_nothing(
    tmp_path: Path,
    openspec_dir: Path,
    capsys: pytest.CaptureFixture[str],
    args: tuple[str, ...],
    kwargs: dict[str, str],
    heading: str | None,
) -> None:
    record = _record(CHECKED_TEST, _mark(*args, **kwargs))

    status = _check(tmp_path, openspec_dir, (record,))

    out = capsys.readouterr().out
    assert status == (EXIT_OK if heading is None else EXIT_MAP_UNSOUND), "exit follows soundness"
    for name in (UNMAPPED, UNKNOWN, INCONSISTENT, NOT_GENERATED):
        assert (f"{name} (" in out) is (name == heading), (
            f"{name!r} is listed only for its own failure"
        )
    if heading:
        assert CHECKED_TEST in out, "the row is named"


# level, capability, requirement, scenario, confidence, evidence: rows no marker can give
DISAGREEING_ROWS = [
    pytest.param(("scenario", "cap", "Req A", "", "high", "name"), id="no-scenario"),
    pytest.param(("requirement", "cap", "", "", "high", "name"), id="no-requirement"),
    pytest.param(("requirement", "cap", "Req A", "sc", "high", "name"), id="req-with-scenario"),
    pytest.param(("capability", "cap", "Req A", "", "high", "name"), id="cap-with-requirement"),
    pytest.param(("capability", "cap", "", "sc", "high", "name"), id="cap-with-scenario"),
    pytest.param(("none", "cap", "", "", "none", "tooling"), id="none-with-cap"),
    pytest.param(("none", "", "", "", "high", "tooling"), id="none-with-confidence"),
    pytest.param(("scenario", "cap", "Req A", "sc", "none", "name"), id="mapped-no-confidence"),
    pytest.param(("scenario", "cap", "Req A", "sc", "high", ""), id="mapped-no-evidence"),
    pytest.param(("scenaro", "cap", "Req A", "sc", "high", "name"), id="misspelt-level"),
    pytest.param(("", "cap", "Req A", "sc", "high", "name"), id="empty-level"),
    pytest.param(("scenario", "cap", "Req A", "sc", "hgh", "name"), id="misspelt-confidence"),
]


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a none row without a reason",
    part=True,
)
@pytest.mark.parametrize("fields", DISAGREEING_ROWS)
def test_check_names_a_row_whose_columns_disagree(
    openspec_dir: Path, fields: tuple[str, ...]
) -> None:
    names = refresh_map.spec_names(openspec_dir)

    report = refresh_map.check(_map_text(*_one_row(*fields)), {CHECKED_TEST}, names)

    assert len(report[INCONSISTENT]) == 1, "the row is listed once, as inconsistent"
    assert report[INCONSISTENT][0].startswith(CHECKED_TEST), "the row is named"


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a test renamed inside its file",
)
def test_check_names_a_renamed_test_as_not_generated(
    tmp_path: Path, openspec_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = _record("tests/unit/test_c.py::test_x", _mark("cap", "Req A", "sc"))
    new = _record("tests/unit/test_c.py::test_y", _mark("cap", "Req A", "sc"))

    status = _check(tmp_path, openspec_dir, (new,), committed=(old,))

    out = capsys.readouterr().out
    assert status == EXIT_MAP_UNSOUND, "a map not regenerated after a rename fails the check"
    assert "only in the file: tests/unit/test_c.py::test_x" in out, "the old id's row"
    assert "only generated: tests/unit/test_c.py::test_y" in out, "the new id's row"
    assert "make scenario-map" in out, "the message names the command that regenerates the map"
    assert f"{UNMAPPED} (" not in out, "the renamed test carries its marker, so it is mapped"


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a committed map that was not regenerated",
)
@pytest.mark.parametrize(
    "record",
    [_record(TEST_X, _mark("cap"), source="module"), _record(TEST_X)],
    ids=["module-default-only", "unmarked"],
)
def test_a_hand_row_is_not_generated_and_the_check_lists_it_as_not_generated(
    tmp_path: Path, openspec_dir: Path, capsys: pytest.CaptureFixture[str], record: dict
) -> None:
    hand = f"{TEST_X},capability,hand,,,high,name"
    csv_path = tmp_path / "map.csv"
    csv_path.write_text(_map_text(hand))
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(record))

    status = main(
        ["--check", "--map", str(csv_path), "--records", str(records_path)]
        + ["--openspec", str(openspec_dir)]
    )

    out = capsys.readouterr().out
    assert status == EXIT_MAP_UNSOUND, "a hand row of a test with no own marker fails the check"
    assert f"only in the file: {TEST_X}, capability, hand" in out.split(NOT_GENERATED, 1)[1], (
        "TC-9b: the hand row is listed under Not generated"
    )
    assert csv_path.read_text() == _map_text(hand), "--check writes nothing"


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a committed map that was not regenerated",
)
def test_a_committed_map_that_was_not_regenerated_lists_both_rows_and_is_unchanged(
    tmp_path: Path, openspec_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    committed = f"{CHECKED_TEST},scenario,cap,Req A,sc,high,marker"
    record = _record(CHECKED_TEST, _mark("cap", "Req A", "sc", confidence="medium"))
    csv_path = tmp_path / "map.csv"
    csv_path.write_text(_map_text(committed))
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(record))

    status = main(
        ["--check", "--map", str(csv_path), "--records", str(records_path)]
        + ["--openspec", str(openspec_dir)]
    )

    out = capsys.readouterr().out
    assert status == EXIT_MAP_UNSOUND, "a map not regenerated since a marker changed fails"
    assert f"{CHECKED_TEST}, scenario, cap, Req A, sc, high, marker" in out, "the committed row"
    assert f"{CHECKED_TEST}, scenario, cap, Req A, sc, medium, marker" in out, "the generated row"
    assert "make scenario-map" in out, "the command that regenerates it"
    assert csv_path.read_text() == _map_text(committed), "--check writes nothing"


VANISHED = "tests/unit/test_c.py::test_gone"


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
@pytest.mark.parametrize(
    ("allow", "committed", "code"),
    [
        (True, None, EXIT_OK),
        (False, None, EXIT_MAP_UNSOUND),
        (True, (_record(VANISHED, _mark("cap", "Req A", "sc")),), EXIT_MAP_UNSOUND),
    ],
    ids=["unmapped-allowed", "unmapped-refused", "vanished-test-still-fails"],
)
def test_allow_unmapped_passes_an_unmapped_id_and_nothing_else(
    tmp_path: Path,
    openspec_dir: Path,
    allow: bool,
    committed: tuple[dict, ...] | None,
    code: int,
) -> None:
    records = (
        _record(CHECKED_TEST, _mark("cap", "Req A", "sc")),
        _record("tests/unit/test_c.py::test_extra"),
    )
    flags = ("--allow-unmapped",) if allow else ()
    # the committed map holds the marked test; a vanished test's row is added to it
    held = (records[0], *(committed or ()))

    status = _check(tmp_path, openspec_dir, records, *flags, committed=held)

    assert status == code, "the flag excuses unmapped ids only"


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "an option of the other mode",
)
def test_an_option_of_the_other_mode_is_refused_before_collecting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # neither file exists: a run that read the map or the collection would not end in a usage error
    args = ["--map", str(tmp_path / "no-map.csv"), "--records", str(tmp_path / "no-records.json")]

    with pytest.raises(SystemExit) as stop:
        main([*args, "--allow-unmapped"])

    assert stop.value.code == 2, "a usage error exits 2"
    assert "--allow-unmapped" in capsys.readouterr().err, "the message names the option"


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
@pytest.mark.parametrize("flags", [[], ["--check"]], ids=["refresh", "check"])
def test_a_malformed_map_is_refused_before_collecting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], flags: list[str]
) -> None:
    csv_path = tmp_path / "map.csv"
    csv_path.write_text("")

    # the records file does not exist: reading it would raise, not exit 4
    status = main(["--map", str(csv_path), "--records", str(tmp_path / "no-records.json"), *flags])

    assert status == EXIT_MALFORMED_MAP, "the map is judged before the suite is collected"
    assert "malformed" in capsys.readouterr().out, "the message says what is wrong"


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_check_on_a_map_without_the_evidence_column_exits_four(
    tmp_path: Path, openspec_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = tmp_path / "map.csv"
    csv_path.write_text("test,level,capability,requirement,scenario,confidence\n")
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(*_unmarked(CHECKED_TEST)))

    status = main(
        ["--check", "--map", str(csv_path), "--records", str(records_path)]
        + ["--openspec", str(openspec_dir)]
    )

    assert status == EXIT_MALFORMED_MAP, "a map missing a checked column is malformed"
    assert "evidence" in capsys.readouterr().out, "the message names the missing column"


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a map in step with the suite",
)
def test_check_of_a_sound_map_prints_one_pass_line(
    tmp_path: Path, openspec_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    record = _record(CHECKED_TEST, _mark("cap", "Req A", "sc"))

    status = _check(tmp_path, openspec_dir, (record,))

    assert status == EXIT_OK, "a sound map passes"
    assert capsys.readouterr().out.endswith("scenario map in step: 1 rows, 1 collected tests\n"), (
        "the pass line, after any warning, counts the rows and the collected tests"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a map in step with the suite",
    part=True,
)
def test_checked_returns_the_report_and_the_row_count_it_parsed(
    tmp_path: Path, openspec_dir: Path
) -> None:
    other = "tests/unit/test_c.py::test_other"
    map_text = _map_text(*_one_row(*SOUND_SCENARIO), f"{other},{','.join(SOUND_SCENARIO)}")

    report, rows = refresh_map.checked(
        map_text, {CHECKED_TEST, other}, refresh_map.spec_names(openspec_dir)
    )

    assert rows == 2, "the count is that of the map it parsed"
    assert report == refresh_map.check(
        map_text, {CHECKED_TEST, other}, refresh_map.spec_names(openspec_dir)
    ), "check returns the same report"


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "the collection fails",
)
def test_check_on_an_interrupted_collection_exits_two_naming_make_install(
    tmp_path: Path,
    openspec_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    csv_path = tmp_path / "map.csv"
    original = _map_text(*_one_row(*SOUND_SCENARIO))
    csv_path.write_text(original)

    def interrupted(command: list, **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 2, f"{CHECKED_TEST}\n", "ImportError")

    monkeypatch.setattr(refresh_map.subprocess, "run", interrupted)

    status = main(["--check", "--map", str(csv_path), "--openspec", str(openspec_dir)])

    out = capsys.readouterr().out
    assert status == EXIT_COLLECTION_FAILED, "a failed collection is not a bad row"
    assert "make install" in out, "the message says how to get the extras"
    assert NOT_GENERATED not in out, "no row is judged"
    assert csv_path.read_text() == original, "the map is unchanged"


# --- ADDED scenarios no test marks (#867) ---------------------------------------------------------

REQUIREMENT_SPEC = "The scenario map is in step with the suite and the specs"
CHANGE_ID = "open-change"
UNMARKED_LINE = "cap: Req A: sc added"


@pytest.fixture
def added_dir(tmp_path: Path) -> Path:
    """An open change adding one scenario and modifying one, a second open change adding none, and
    an archived change adding one."""
    root = tmp_path / "openspec"
    files = {
        f"changes/{CHANGE_ID}/specs/cap/spec.md": _spec({"Req A": ("sc added",)})
        + _spec({"Req A": ("sc modified",)}, "MODIFIED"),
        "changes/quiet-change/specs/cap/spec.md": _spec({"Req A": ("sc kept",)}, "MODIFIED"),
        "changes/archive/2025-old/specs/cap/spec.md": _spec({"Req A": ("sc archived",)}),
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def _added(tmp_path: Path, root: Path, marks: tuple[tuple[str, ...], ...], *flags: str) -> int:
    records = tuple(
        _record(f"tests/unit/test_c.py::test_{n}", _mark(*mark)) for n, mark in enumerate(marks)
    )
    return _check(tmp_path, root, records or (_record(CHECKED_TEST),), *flags, "--allow-unmapped")


@pytest.mark.spec("rp-developer-checks", REQUIREMENT_SPEC)
def test_plain_check_warns_with_the_count_per_open_change_and_passes(
    tmp_path: Path, added_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = _added(tmp_path, added_dir, ())

    out = capsys.readouterr().out
    assert status == EXIT_OK, "a warning never fails the plain check"
    assert "ADDED scenarios with no test (warning)" in out, "the warning section"
    assert f"{CHANGE_ID}: 1" in out, "the open change and its count"
    assert "quiet-change" not in out, "a change with no unmarked ADDED scenario is not listed"
    assert "archived" not in out, "the archive is never read"
    assert "make check-map CHANGE=<id>" in out, "the hint names the command that lists them"
    assert out.endswith("1 collected tests\n"), "the pass line still closes the output"


@pytest.mark.spec("rp-developer-checks", REQUIREMENT_SPEC)
def test_check_of_a_change_lists_its_unmarked_added_scenarios_and_fails(
    tmp_path: Path, added_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = _added(tmp_path, added_dir, (), "--change", CHANGE_ID)

    out = capsys.readouterr().out
    assert status == EXIT_MAP_UNSOUND, "an unmarked ADDED scenario fails the change's check"
    assert f"  {UNMARKED_LINE}\n" in out, "one line: capability, requirement, scenario"
    assert "sc modified" not in out, "a MODIFIED scenario is ignored"


@pytest.mark.spec("rp-developer-checks", REQUIREMENT_SPEC)
def test_check_of_a_change_passes_when_a_scenario_row_marks_each_added_scenario(
    tmp_path: Path, added_dir: Path
) -> None:
    status = _added(tmp_path, added_dir, (("cap", "Req A", "sc added"),), "--change", CHANGE_ID)

    assert status == EXIT_OK, "a scenario-level row covers the scenario"


@pytest.mark.spec("rp-developer-checks", REQUIREMENT_SPEC)
@pytest.mark.parametrize(
    "mark", [("cap", "Req A"), ("cap",)], ids=["requirement-level", "capability-level"]
)
def test_a_row_above_scenario_level_does_not_cover_an_added_scenario(
    tmp_path: Path, added_dir: Path, mark: tuple[str, ...]
) -> None:
    status = _added(tmp_path, added_dir, (mark,), "--change", CHANGE_ID)

    assert status == EXIT_MAP_UNSOUND, "only a scenario row covers a scenario"


@pytest.mark.spec("rp-developer-checks", REQUIREMENT_SPEC)
def test_check_of_a_change_with_only_modified_scenarios_passes(
    tmp_path: Path, added_dir: Path
) -> None:
    status = _added(tmp_path, added_dir, (), "--change", "quiet-change")

    assert status == EXIT_OK, "MODIFIED sections are not counted"


@pytest.mark.spec("rp-developer-checks", REQUIREMENT_SPEC)
@pytest.mark.parametrize("change", ["no-such-change", "archive", "2025-old"])
def test_a_change_that_is_not_open_is_a_usage_error(
    tmp_path: Path, added_dir: Path, capsys: pytest.CaptureFixture[str], change: str
) -> None:
    with pytest.raises(SystemExit) as stop:
        _added(tmp_path, added_dir, (), "--change", change)

    assert stop.value.code == 2, "an unknown or archived change is refused"
    assert change in capsys.readouterr().err, "the message names the id"
