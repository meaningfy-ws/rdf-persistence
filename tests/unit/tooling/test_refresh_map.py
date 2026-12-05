"""The scenario-map tool generates the map from the plugin's records (scenario-map-from-markers)."""

import json
import subprocess
from pathlib import Path

import pytest

from tests.audit import refresh_map
from tests.audit.map_generation import generate
from tests.audit.refresh_map import (
    EXIT_COLLECTION_FAILED,
    EXIT_MALFORMED_MAP,
    EXIT_MAP_UNSOUND,
    EXIT_NEW_IDS,
    EXIT_OK,
    EXIT_REFUSED,
    main,
    renames,
)
from tests.audit.spec_markers import MapRow, Record, SpecMarker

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


def _hand(test: str, capability: str = "hand", evidence: str = "name") -> MapRow:
    return MapRow(test, "capability", capability, "", "", "high", evidence)


def _marked_record(function: str, source: str) -> Record:
    markers = () if source == "none" else (SpecMarker(("mk",)),)
    return Record(function, function, markers, source, None)


TEST_X = "tests/unit/test_x.py::test_x"
# the plugin's source, the committed hand row's evidence (None: no row) -> rows' capabilities
HYBRID_CASES = [
    pytest.param("own", "name", {"mk"}, True, False, id="own-marker-beats-a-hand-row"),
    pytest.param("module", "name", {"hand"}, False, False, id="hand-row-beats-the-module-default"),
    pytest.param(
        "module", "see the marker here", {"hand"}, False, False, id="marker-in-a-sentence"
    ),
    pytest.param("module", None, {"mk"}, False, False, id="module-default-without-a-hand-row"),
    pytest.param("none", "name", {"hand"}, False, False, id="hand-row-of-an-unmarked-test"),
    pytest.param("none", None, set(), False, True, id="unmarked-without-a-row-is-unmapped"),
    pytest.param("own", "marker; part", {"mk"}, False, False, id="a-generated-row-is-no-hand-row"),
]


@pytest.mark.parametrize(
    ("source", "evidence", "capabilities", "replaced", "unmapped"), HYBRID_CASES
)
@pytest.mark.spec("rp-developer-checks", "Every test is mapped to what it serves")
def test_the_hybrid_order_picks_markers_hand_rows_module_default_then_nothing(
    source: str, evidence: str | None, capabilities: set[str], replaced: bool, unmapped: bool
) -> None:
    committed = [] if evidence is None else [_hand(TEST_X, evidence=evidence)]

    result = generate([_marked_record(TEST_X, source)], committed)

    assert {row.capability for row in result.rows} == capabilities, (
        "the first rule that applies wins"
    )
    assert (TEST_X in result.replaced) is replaced, "a hand row an own marker replaces is listed"
    assert (TEST_X in result.unmapped) is unmapped, (
        "only a test with no marker and no row is unmapped"
    )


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
    assert "rows from markers: 4, rows kept from the map: 0" in capsys.readouterr().out, (
        "the counts"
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


@pytest.mark.spec("rp-developer-checks", "Every test is mapped to what it serves")
def test_a_marked_test_with_a_hand_row_lists_it_as_replaced(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    row = f"{TEST_X},capability,hand,,,high,name"

    status, csv_path, _ = _run(
        tmp_path, (row, *PADDING_ROWS), _document(_record(TEST_X, _mark("cap")), *PADDING_RECORDS)
    )

    out = capsys.readouterr().out
    assert status == EXIT_OK, "a replaced hand row is no failure"
    assert f"Hand rows replaced (1):\n  {TEST_X}" in out, "the replaced row's test is listed"
    assert "hand" not in csv_path.read_text(), "the marker's row stands alone"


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
    records = _document(_record(KEPT_FIRST.split(",")[0]), *_unmarked(NEW_ID), *PADDING_RECORDS)

    status, csv_path, _ = _run(tmp_path, (KEPT_FIRST, GONE, *PADDING_ROWS), records)

    out = capsys.readouterr().out
    assert status == EXIT_NEW_IDS, "an unmapped test is exit 1"
    assert csv_path.read_text() == _map_text(KEPT_FIRST, *PADDING_ROWS), "the vanished row is gone"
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


OLD_FILE = "tests/unit/old/test_m.py"
NEW_FILE = "tests/unit/new/test_m.py"
MOVED_ROW = f"{OLD_FILE}::test_moved,scenario,cap,Req M,sc,high,name"
MOVED_GONE_ROW = f"{OLD_FILE}::test_dropped,requirement,cap,Req N,,high,name"


def _git_stdout(monkeypatch: pytest.MonkeyPatch, stdout: str, returncode: int = 0) -> list[list]:
    """Make the refresher's `git diff` answer `stdout`; return the commands it ran."""
    calls: list[list] = []

    def fake_run(command: list, **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(list(command))
        return subprocess.CompletedProcess(command, returncode, stdout, "fatal: bad revision")

    monkeypatch.setattr(refresh_map.subprocess, "run", fake_run)
    return calls


@pytest.fixture(autouse=True)
def _no_renames(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unless a test says otherwise, git reports no renames, whatever the checkout holds."""
    _git_stdout(monkeypatch, "")


def _unmarked_records(*ids: str) -> list[Record]:
    return [Record(test_id, test_id, (), "none", None) for test_id in ids]


NESTED_OLD = "tests/unit/old/sub/test_n.py::test_deep"
NESTED_NEW = "tests/unit/new/sub/test_n.py::test_deep"
FOLDER = {"tests/unit/old": "tests/unit/new"}
MOVE_CASES = [
    pytest.param(
        [f"{OLD_FILE}::test_moved"],
        {OLD_FILE: NEW_FILE},
        [f"{NEW_FILE}::test_moved"],
        [(f"{OLD_FILE}::test_moved", f"{NEW_FILE}::test_moved")],
        id="renamed-file",
    ),
    pytest.param(
        [f"{OLD_FILE}::test_moved", f"{OLD_FILE}::test_dropped"],
        {OLD_FILE: NEW_FILE},
        [f"{NEW_FILE}::test_moved"],
        [(f"{OLD_FILE}::test_moved", f"{NEW_FILE}::test_moved")],
        id="function-gone-at-the-new-path",
    ),
    pytest.param(
        [f"{OLD_FILE}::test_moved", NESTED_OLD],
        FOLDER,
        [f"{NEW_FILE}::test_moved", NESTED_NEW],
        [(f"{OLD_FILE}::test_moved", f"{NEW_FILE}::test_moved"), (NESTED_OLD, NESTED_NEW)],
        id="folder-prefix",
    ),
    pytest.param(
        ["tests/unit/older/test_s.py::test_s"],
        FOLDER,
        ["tests/unit/newer/test_s.py::test_s"],
        [],
        id="sibling-sharing-the-text",
    ),
]


@pytest.mark.parametrize(("committed", "moves", "collected", "rekeyed"), MOVE_CASES)
@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_a_hand_row_follows_its_renamed_file_to_the_new_path(
    committed: list[str],
    moves: dict[str, str],
    collected: list[str],
    rekeyed: list[tuple[str, str]],
) -> None:
    result = generate(
        _unmarked_records(*collected), [_hand(test_id) for test_id in committed], moves
    )

    assert list(result.rekeyed) == rekeyed, "the re-keyed rows are reported old to new"
    assert {row.test for row in result.rows} == {new for _, new in rekeyed}, (
        "the row keeps its fields and takes the new path; the others are dropped"
    )


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_rows_re_keyed_by_a_move_do_not_count_towards_the_removal_guard(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    records = _document(*_unmarked(f"{NEW_FILE}::test_moved"), *PADDING_RECORDS)

    status, csv_path, _ = _run(
        tmp_path, (MOVED_ROW, *PADDING_ROWS), records, "--moved", f"{OLD_FILE}={NEW_FILE}"
    )

    out = capsys.readouterr().out
    assert status == EXIT_OK, "one of five ids moving is no refusal"
    assert csv_path.read_text() == _map_text(MOVED_ROW.replace(OLD_FILE, NEW_FILE), *PADDING_ROWS)
    assert f"{OLD_FILE}::test_moved -> {NEW_FILE}::test_moved" in out, "re-keyed old -> new"


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_without_the_move_the_same_ids_are_refused(tmp_path: Path) -> None:
    records = _document(*_unmarked(f"{NEW_FILE}::test_moved"), *PADDING_RECORDS)

    status, _, _ = _run(tmp_path, (MOVED_ROW, MOVED_GONE_ROW, *PADDING_ROWS[:1]), records)

    assert status == EXIT_REFUSED, "control: ids that lose every row still count towards the guard"


def test_git_renames_re_key_rows_and_the_base_is_passed_to_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _git_stdout(
        monkeypatch,
        f"R100\t{OLD_FILE}\t{NEW_FILE}\nM\ttests/unit/other.py\nA\ttests/unit/added.py\n",
    )
    records = _document(*_unmarked(f"{NEW_FILE}::test_moved"), *PADDING_RECORDS)

    status, csv_path, _ = _run(
        tmp_path, (MOVED_ROW, *PADDING_ROWS), records, "--base", "origin/develop"
    )

    assert status == EXIT_OK, "the rename read from git moves the row"
    assert csv_path.read_text() == _map_text(MOVED_ROW.replace(OLD_FILE, NEW_FILE), *PADDING_ROWS)
    assert calls == [["git", "diff", "--name-status", "-M", "origin/develop", "--", "tests"]], (
        "git is asked for the renames under tests against the base"
    )


def test_renames_parses_only_rename_lines_with_a_score() -> None:
    output = f"R087\t{OLD_FILE}\t{NEW_FILE}\nM\ta.py\nD\tb.py\nC100\tc.py\td.py\n"

    assert renames(output) == {OLD_FILE: NEW_FILE}, "only R<score> lines are moves"


@pytest.mark.parametrize("failure", ["missing", "bad-ref"])
def test_git_unavailable_behaves_as_before_with_a_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    failure: str,
) -> None:
    if failure == "missing":

        def no_git(command: list, **_: object) -> None:
            raise FileNotFoundError("git")

        monkeypatch.setattr(refresh_map.subprocess, "run", no_git)
    else:
        _git_stdout(monkeypatch, "", returncode=128)
    status, csv_path, _ = _run(tmp_path, (MOVED_ROW, *PADDING_ROWS), _document(*PADDING_RECORDS))

    out = capsys.readouterr().out
    assert "Warning: no moves from git" in out, "the warning line says moves were not read"
    assert status == EXIT_OK, "the run goes on as it did before moves"
    assert csv_path.read_text() == _map_text(*PADDING_ROWS), "the vanished rows are dropped"


def test_a_moved_argument_without_an_equals_sign_is_a_usage_error() -> None:
    with pytest.raises(SystemExit):
        main(["--moved", "no-equals-sign"])


def test_a_failed_replace_leaves_the_map_whole_and_no_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    csv_path = tmp_path / "map.csv"
    original = _map_text(KEPT_FIRST, GONE, *PADDING_ROWS)
    csv_path.write_text(original)
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(*_unmarked(KEPT_FIRST.split(",")[0]), *PADDING_RECORDS))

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
STALE = "Stale rows"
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


def _check(
    tmp_path: Path,
    openspec_dir: Path,
    rows: tuple[str, ...],
    collected: str,
    *flags: str,
) -> int:
    """Run `--check` on unmarked tests `collected` (ids, one per line) and return its status,
    after asserting the map's bytes did not change."""
    csv_path = tmp_path / "map.csv"
    original = _map_text(*rows)
    csv_path.write_bytes(original.encode())
    records_path = tmp_path / "records.json"
    records_path.write_text(_document(*_unmarked(*collected.split())))
    args = ["--check", "--map", str(csv_path), "--records", str(records_path)]
    args += ["--openspec", str(openspec_dir), *flags]
    status = main(args)
    assert csv_path.read_bytes() == original.encode(), "--check writes nothing"
    assert not (tmp_path / "map.csv.tmp").exists(), "--check leaves no temporary file"
    return status


def _one_row(*fields: str) -> tuple[str, ...]:
    return (",".join([CHECKED_TEST, *fields]),)


# level, capability, requirement, scenario, confidence, evidence -> the heading it is listed under
SOUND_SCENARIO = ("scenario", "cap", "Req A", "sc", "high", "name")
ROW_CASES = [
    pytest.param(SOUND_SCENARIO, None, id="sound-scenario"),
    pytest.param(("requirement", "cap", "Req A", "", "high", "name"), None, id="sound-requirement"),
    pytest.param(("capability", "cap", "", "", "medium", "name"), None, id="sound-capability"),
    pytest.param(("none", "", "", "", "none", "tooling"), None, id="sound-none"),
    pytest.param(
        ("none", "", "", "", "none", "design decision PD-9; x"), None, id="sound-none-decision"
    ),
    pytest.param(("none", "", "", "", "none", "none"), INCONSISTENT, id="none-without-reason"),
    pytest.param(("scenario", "cap", "Req A", "sc added", "high", "n"), None, id="delta-scenario"),
    pytest.param(
        ("requirement", "cap", "Req Gone", "", "high", "n"), None, id="removed-stays-known"
    ),
    pytest.param(
        ("scenario", "cap", "Req A", "sc b", "high", "n"), UNKNOWN, id="scenario-of-other-req"
    ),
    pytest.param(("scenario", "cap2", "Req Open", "sc open", "high", "n"), None, id="open-change"),
    pytest.param(("scenario", "cap", "Req A", "", "high", "name"), INCONSISTENT, id="no-scenario"),
    pytest.param(("requirement", "cap", "", "", "high", "name"), INCONSISTENT, id="no-requirement"),
    pytest.param(
        ("requirement", "cap", "Req A", "sc", "high", "name"), INCONSISTENT, id="req-with-scenario"
    ),
    pytest.param(
        ("capability", "cap", "Req A", "", "high", "name"), INCONSISTENT, id="cap-with-requirement"
    ),
    pytest.param(
        ("capability", "cap", "", "sc", "high", "name"), INCONSISTENT, id="cap-with-scenario"
    ),
    pytest.param(("none", "cap", "", "", "none", "tooling"), INCONSISTENT, id="none-with-cap"),
    pytest.param(("none", "", "", "", "high", "tooling"), INCONSISTENT, id="none-with-confidence"),
    pytest.param(
        ("scenario", "cap", "Req A", "sc", "none", "name"), INCONSISTENT, id="mapped-no-confidence"
    ),
    pytest.param(
        ("scenario", "cap", "Req A", "sc", "high", ""), INCONSISTENT, id="mapped-no-evidence"
    ),
    pytest.param(
        ("scenaro", "cap", "Req A", "sc", "high", "name"), INCONSISTENT, id="misspelt-level"
    ),
    pytest.param(("", "cap", "Req A", "sc", "high", "name"), INCONSISTENT, id="empty-level"),
    pytest.param(
        ("scenario", "cap", "Req A", "sc", "hgh", "name"), INCONSISTENT, id="misspelt-confidence"
    ),
    pytest.param(
        ("scenario", "cap", "Req Z", "sc", "high", "name"), UNKNOWN, id="unknown-requirement"
    ),
    pytest.param(
        ("scenario", "cap", "Req A", "nope", "high", "name"), UNKNOWN, id="unknown-scenario"
    ),
    pytest.param(("capability", "cap9", "", "", "high", "name"), UNKNOWN, id="unknown-capability"),
    pytest.param(
        ("requirement", "cap3", "Req Old", "", "high", "name"), UNKNOWN, id="archive-excluded"
    ),
]


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "a row names a requirement the specs do not hold",
    part=True,
)
@pytest.mark.parametrize(("fields", "heading"), ROW_CASES)
def test_check_judges_each_row_and_writes_nothing(
    tmp_path: Path,
    openspec_dir: Path,
    capsys: pytest.CaptureFixture[str],
    fields: tuple[str, ...],
    heading: str | None,
) -> None:
    status = _check(tmp_path, openspec_dir, _one_row(*fields), f"{CHECKED_TEST}\n")

    out = capsys.readouterr().out
    assert status == (EXIT_OK if heading is None else EXIT_MAP_UNSOUND), "exit follows soundness"
    for name in (STALE, UNMAPPED, UNKNOWN, INCONSISTENT):
        assert (f"{name} (" in out) is (name == heading), (
            f"{name!r} is listed only for its own failure"
        )
    if heading:
        assert CHECKED_TEST in out, "the row is named"


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_check_names_a_renamed_test_as_not_generated_and_as_unmapped(
    tmp_path: Path, openspec_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = "tests/unit/test_c.py::test_x"
    rows = (f"{old},{','.join(SOUND_SCENARIO)}",)

    status = _check(tmp_path, openspec_dir, rows, "tests/unit/test_c.py::test_y\n")

    out = capsys.readouterr().out
    assert status == EXIT_MAP_UNSOUND, "a row of a vanished test fails the check"
    assert old in out.split(NOT_GENERATED, 1)[1], "the old id's row is only in the file"
    assert "make scenario-map" in out, "the message names the command that regenerates the map"
    assert "test_y" in out.split(UNMAPPED, 1)[1].split(NOT_GENERATED, 1)[0], (
        "the new id is unmapped"
    )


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


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
@pytest.mark.parametrize(
    ("rows", "allow", "code"),
    [
        (_one_row(*SOUND_SCENARIO), True, EXIT_OK),
        (_one_row(*SOUND_SCENARIO), False, EXIT_MAP_UNSOUND),
        ((f"tests/unit/test_c.py::test_gone,{','.join(SOUND_SCENARIO)}",), True, EXIT_MAP_UNSOUND),
    ],
    ids=["unmapped-allowed", "unmapped-refused", "stale-still-fails"],
)
def test_allow_unmapped_passes_an_unmapped_id_and_nothing_else(
    tmp_path: Path, openspec_dir: Path, rows: tuple[str, ...], allow: bool, code: int
) -> None:
    collected = f"{CHECKED_TEST}\ntests/unit/test_c.py::test_extra\n"
    flags = ("--allow-unmapped",) if allow else ()

    status = _check(tmp_path, openspec_dir, rows, collected, *flags)

    assert status == code, "the flag excuses unmapped ids only"


@pytest.mark.spec(
    "rp-developer-checks",
    "The scenario map is in step with the suite and the specs",
    "an option of the other mode",
)
@pytest.mark.parametrize(
    ("flags", "named"),
    [
        (["--allow-unmapped"], "--allow-unmapped"),
        (["--check", "--moved", "a=b"], "--moved"),
        (["--check", "--base", "origin/develop"], "--base"),
    ],
    ids=["allow-unmapped-alone", "moved-with-check", "base-with-check"],
)
def test_an_option_of_the_other_mode_is_refused_before_collecting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], flags: list[str], named: str
) -> None:
    # neither file exists: a run that read the map or the collection would not end in a usage error
    args = ["--map", str(tmp_path / "no-map.csv"), "--records", str(tmp_path / "no-records.json")]

    with pytest.raises(SystemExit) as stop:
        main([*args, *flags])

    assert stop.value.code == 2, "a usage error exits 2"
    assert named in capsys.readouterr().err, "the message names the option"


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
    status = _check(tmp_path, openspec_dir, _one_row(*SOUND_SCENARIO), f"{CHECKED_TEST}\n")

    assert status == EXIT_OK, "a sound map passes"
    assert capsys.readouterr().out == "scenario map in step: 1 rows, 1 collected tests\n", (
        "the pass line counts the rows and the collected tests"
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
    assert STALE not in out, "no row is judged"
    assert csv_path.read_text() == original, "the map is unchanged"
