"""Generate `scenario-map.csv` from the tests' `spec` markers (scenario-map-from-markers).

Standard library only, apart from the plugin it runs. It collects the suite with the plugin
`tests.audit.spec_markers` (or reads that plugin's JSON from `--records FILE`), generates the map
rows (`map_generation`: a test's own markers, else its module's) and writes them in the fixed form of
`map_form`. Every run prints `rows from markers: N`. Exit status: 0 when every test has a row, 1 otherwise; the map is kept untouched with 2 when the
collection failed (pytest status other than 0 or 5, or no records), 3 when the test ids that would
lose every row exceed 20 % of the committed map's ids, 4 when the map itself is malformed (a column
missing, or a row shorter than the header) and 5 when a marker is malformed. The rewrite goes
through a temporary file, so the map is replaced whole or not at all.

`--check` writes nothing: it generates the map in memory and lists the unmapped ids (unless
`--allow-unmapped`), the malformed markers, the names no spec holds, the rows whose level, columns
and confidence disagree and the rows the committed file and the generated map do not share, each
under its heading, and exits 5 when any list is not empty (2 when the collection failed, 4 when the
map is malformed); a sound map prints one line and exits 0. It also warns, per open change, how many
ADDED scenarios no scenario-level row marks; `--change <id>` lists that change's and fails on them. The map is read and validated before
the suite is collected, and `--allow-unmapped` without `--check` is a usage error (exit 2) before
anything is read.
"""

import argparse
import csv
import io
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import astuple
from pathlib import Path
from typing import NamedTuple

from tests.audit.map_form import committed_rows, render
from tests.audit.map_generation import Generated, exceeds_guard, generate, lost_ids
from tests.audit.map_model import MapRow, Problem, Record, read_document

EXIT_OK = 0
EXIT_NEW_IDS = 1
EXIT_COLLECTION_FAILED = 2
EXIT_REFUSED = 3
EXIT_MALFORMED_MAP = 4
EXIT_MAP_UNSOUND = 5
PYTEST_OK = 0
PYTEST_NO_TESTS = 5
COLLECT_STATUSES = (PYTEST_OK, PYTEST_NO_TESTS)

TEST_COLUMN = "test"
TEMP_SUFFIX = ".tmp"
RECORDS_OUT = Path("temp/spec-markers.json")
DEFAULT_MAP = Path(__file__).with_name("scenario-map.csv")
DEFAULT_OPENSPEC = Path(__file__).resolve().parents[2] / "openspec"
ARCHIVE_FOLDER = "archive"
REQUIREMENT_HEADING = "### Requirement:"
SCENARIO_HEADING = "#### Scenario:"
UNMAPPED_HEADING = "Unmapped ids"
UNKNOWN_HEADING = "Unknown names"
INCONSISTENT_HEADING = "Inconsistent rows"
MALFORMED_HEADING = "Malformed markers"
NOT_GENERATED_HEADING = "Not generated"
ADDED_HEADING = "## ADDED Requirements"
UNTESTED_HEADING = "ADDED scenarios with no test"
UNTESTED_WARNING_HEADING = f"{UNTESTED_HEADING} (warning)"
CHECK_HEADINGS = (
    UNMAPPED_HEADING,
    UNKNOWN_HEADING,
    INCONSISTENT_HEADING,
    MALFORMED_HEADING,
    NOT_GENERATED_HEADING,
)
LEVELS = ("scenario", "requirement", "capability", "none")
CONFIDENCES = ("high", "medium", "low", "none")
NONE_REASON = re.compile(r"^(tooling|test helper|no requirement yet|design decision \S+)(;.*)?$")
PASS_LINE = "scenario map in step: {rows} rows, {ids} collected tests"
CHECKED_COLUMNS = ("level", "capability", "requirement", "scenario", "confidence", "evidence")
COLLECT_COMMAND = [
    "uv",
    "run",
    "pytest",
    "tests",
    "--collect-only",
    "-q",
    "-p",
    "no:randomly",
    "-p",
    "tests.audit.spec_markers",
    "--spec-markers-out",
    str(RECORDS_OUT),
]
MAKE_SCENARIO_MAP = "make scenario-map"


class MalformedMapError(ValueError):
    """The scenario map cannot be read as a table with a `test` column."""


def read_map(map_text: str) -> tuple[list[str], list[list[str]]]:
    """The header and the non-empty rows of the map; raises `MalformedMapError` when it is no table."""
    reader = csv.reader(io.StringIO(map_text))
    header = next(reader, None)
    if header is None or TEST_COLUMN not in header:
        raise MalformedMapError(f"no `{TEST_COLUMN}` column in the header")
    rows = [row for row in reader if row]
    for number, row in enumerate(rows, start=2):
        if len(row) < len(header):
            raise MalformedMapError(f"row {number} has {len(row)} of {len(header)} columns")
    return header, rows


class SpecNames(NamedTuple):
    """One capability's requirement names and, per requirement, its scenario names."""

    requirements: set[str]
    scenarios: dict[str, set[str]]


def _records(map_text: str, required: Sequence[str] = ()) -> tuple[list[str], list[dict[str, str]]]:
    """The header and the rows as dicts; raises `MalformedMapError` when the map is no table or
    lacks a `required` column."""
    header, rows = read_map(map_text)
    missing = [column for column in required if column not in header]
    if missing:
        raise MalformedMapError(f"no {', '.join(f'`{column}`' for column in missing)} column")
    return header, [dict(zip(header, row, strict=False)) for row in rows]


def spec_names(openspec: Path) -> dict[str, SpecNames]:
    """Per capability, the requirements and the scenarios of each, of the living specs and open changes.

    Read from the `### Requirement:` and `#### Scenario:` lines of `specs/<cap>/spec.md` and of
    `changes/<id>/specs/<cap>/spec.md`; a scenario belongs to the requirement above it, and a
    requirement's scenarios are the union over every file. A requirement a delta removes stays known
    (design D-2); the archive is not read.
    """
    files = [*openspec.glob("specs/*/spec.md"), *openspec.glob("changes/*/specs/*/spec.md")]
    names: dict[str, SpecNames] = {}
    for path in files:
        if path.relative_to(openspec).parts[:2] == ("changes", ARCHIVE_FOLDER):
            continue
        capability = names.setdefault(path.parent.name, SpecNames(set(), {}))
        requirement: str | None = None
        for line in path.read_text().splitlines():
            if line.startswith(REQUIREMENT_HEADING):
                requirement = line.removeprefix(REQUIREMENT_HEADING).strip()
                capability.requirements.add(requirement)
                capability.scenarios.setdefault(requirement, set())
            elif line.startswith(SCENARIO_HEADING) and requirement is not None:
                capability.scenarios[requirement].add(line.removeprefix(SCENARIO_HEADING).strip())
    return names


def open_changes(openspec: Path) -> list[str]:
    """The ids of the open changes: the folders of `changes/` but the archive."""
    changes = openspec / "changes"
    if not changes.is_dir():
        return []
    return sorted(p.name for p in changes.iterdir() if p.is_dir() and p.name != ARCHIVE_FOLDER)


def unmarked_added(openspec: Path, change: str, rows: Sequence[MapRow]) -> list[str]:
    """`<capability>: <requirement>: <scenario>` of each scenario the open `change` adds, under
    `## ADDED Requirements`, that no scenario-level row of `rows` names; MODIFIED, REMOVED and
    RENAMED sections do not count, a requirement- or capability-level row does not cover one."""
    marked = {
        (row.capability, row.requirement, row.scenario) for row in rows if row.level == "scenario"
    }
    lines: list[str] = []
    for path in sorted((openspec / "changes" / change).glob("specs/*/spec.md")):
        added, requirement = False, None
        for line in path.read_text().splitlines():
            if line.startswith("## "):
                added, requirement = line.strip() == ADDED_HEADING, None
            elif line.startswith(REQUIREMENT_HEADING):
                requirement = line.removeprefix(REQUIREMENT_HEADING).strip()
            elif added and requirement is not None and line.startswith(SCENARIO_HEADING):
                scenario = line.removeprefix(SCENARIO_HEADING).strip()
                if (path.parent.name, requirement, scenario) not in marked:
                    lines.append(f"{path.parent.name}: {requirement}: {scenario}")
    return lines


def _inconsistency(row: dict[str, str]) -> str | None:
    """What is wrong with a row's level, named columns and confidence, or None when it is sound."""
    level, requirement, scenario = row["level"], row["requirement"], row["scenario"]
    if level not in LEVELS:
        return f"level {level!r} is not scenario, requirement, capability or none"
    # `low` is not in the mapping method, but 28 earlier rows hold it; not re-graded (D-11)
    if row["confidence"] not in CONFIDENCES:
        return f"confidence {row['confidence']!r} is not high, medium, low or none"
    if level == "scenario" and not scenario:
        return "level scenario without a scenario"
    if level == "requirement" and (not requirement or scenario):
        return "level requirement without a requirement or with a scenario"
    if level == "capability" and (requirement or scenario):
        return "level capability with a requirement or a scenario"
    if level == "none":
        if row["capability"] or row["confidence"] != "none":
            return "level none with a capability or a confidence other than none"
        if not NONE_REASON.match(row["evidence"]):
            return "level none without one of the four reasons"
    elif row["confidence"] == "none" or not row["evidence"]:
        return "a mapped row with confidence none or no evidence"
    return None


def _unknown_names(row: dict[str, str], names: dict[str, SpecNames]) -> list[str]:
    """The capability, requirement or scenario of a row that no spec holds, or that the row's
    requirement does not hold."""
    capability = row["capability"]
    if not capability:
        return []
    if capability not in names:
        return [f"capability {capability!r}"]
    spec = names[capability]
    requirement, scenario = row["requirement"], row["scenario"]
    unknown = []
    if requirement and requirement not in spec.requirements:
        unknown.append(f"requirement {requirement!r} of {capability}")
    belonging = (
        spec.scenarios.get(requirement, set())
        if requirement
        else set().union(*spec.scenarios.values())
    )
    if scenario and scenario not in belonging:
        unknown.append(f"scenario {scenario!r} of {capability}")
    return unknown


def check(map_text: str, collected: set[str], names: dict[str, SpecNames]) -> dict[str, list[str]]:
    """What is wrong with the map, listed under CHECK_HEADINGS; an empty list is a sound aspect."""
    return checked(map_text, collected, names)[0]


def checked(
    map_text: str, collected: set[str], names: dict[str, SpecNames]
) -> tuple[dict[str, list[str]], int]:
    """`check`'s report and the number of rows of the map it parsed."""
    _, records = _records(map_text, CHECKED_COLUMNS)
    report: dict[str, list[str]] = {heading: [] for heading in CHECK_HEADINGS}
    held = {record[TEST_COLUMN] for record in records}
    report[UNMAPPED_HEADING] = sorted(collected - held)
    for record in records:
        test = record[TEST_COLUMN]
        report[UNKNOWN_HEADING] += [f"{test}: {name}" for name in _unknown_names(record, names)]
        problem = _inconsistency(record)
        if problem:
            report[INCONSISTENT_HEADING].append(f"{test}: {problem}")
    return report, len(records)


def _collect(records_file: str | None) -> tuple[str, int]:
    """The plugin's JSON text and the pytest exit status (OK when read from `records_file`)."""
    if records_file:
        return Path(records_file).read_text(), PYTEST_OK
    RECORDS_OUT.unlink(missing_ok=True)
    RECORDS_OUT.parent.mkdir(parents=True, exist_ok=True)
    run = subprocess.run(COLLECT_COMMAND, capture_output=True, text=True, check=False)
    return (RECORDS_OUT.read_text() if RECORDS_OUT.exists() else ""), run.returncode


def _load(records_file: str | None) -> tuple[list[Record], list[str]] | None:
    """The records and plugin problems, or None when the collection failed or gave no record."""
    text, status = _collect(records_file)
    if status not in COLLECT_STATUSES:
        return None
    try:
        records, problems = read_document(text)
    except (ValueError, KeyError, TypeError):
        return None
    return (records, [_problem_line(problem) for problem in problems]) if records else None


def _problem_line(problem: Problem) -> str:
    detail = f" ({problem.detail})" if problem.detail else ""
    return f"{problem.nodeid}: {problem.kind}{detail}"


def _write_whole(path: Path, text: str) -> None:
    """Write `text` to a temporary file beside `path`, then replace `path` with it."""
    temporary = path.with_name(path.name + TEMP_SUFFIX)
    try:
        with temporary.open("w", newline="") as handle:
            handle.write(text)
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _print_list(heading: str, lines: Sequence[str]) -> None:
    print(f"{heading} ({len(lines)}):")
    if lines:
        print("\n".join(f"  {line}" for line in lines))


def _row_line(row: MapRow) -> str:
    return ", ".join(astuple(row))


def _not_generated(
    map_text: str, committed: Sequence[MapRow], generated: Sequence[MapRow]
) -> list[str]:
    """The rows only in the committed file and only in the generated map; empty when the texts agree."""
    if map_text == render(generated):
        return []
    in_file, made = set(committed), set(generated)
    lines = [f"only in the file: {_row_line(row)}" for row in sorted(in_file - made, key=astuple)]
    lines += [f"only generated: {_row_line(row)}" for row in sorted(made - in_file, key=astuple)]
    return lines or ["the file's order or form differs from the generated one"]


def _check_main(
    map_text: str,
    committed: Sequence[MapRow],
    collected: set[str],
    result: Generated,
    problems: Sequence[str],
    args: argparse.Namespace,
) -> int:
    """`--check`: generate the map in memory, print what is wrong under its headings; write nothing."""
    report, rows = checked(render(result.rows), collected, spec_names(args.openspec))
    report[MALFORMED_HEADING] = [*problems, *result.malformed]
    report[NOT_GENERATED_HEADING] = _not_generated(map_text, committed, result.rows)
    if args.allow_unmapped:
        report[UNMAPPED_HEADING] = []
    for heading, lines in report.items():
        if lines:
            _print_list(heading, lines)
    if report[NOT_GENERATED_HEADING]:
        print(f"Run `{MAKE_SCENARIO_MAP}` to write the generated map")
    unsound = any(report.values())
    if args.change:
        untested = unmarked_added(args.openspec, args.change, result.rows)
        if untested:
            _print_list(UNTESTED_HEADING, untested)
        unsound = unsound or bool(untested)
    else:
        counts = {
            c: len(unmarked_added(args.openspec, c, result.rows))
            for c in open_changes(args.openspec)
        }
        counts = {change: count for change, count in counts.items() if count}
        if counts:
            _print_list(UNTESTED_WARNING_HEADING, [f"{c}: {n}" for c, n in counts.items()])
            print("`make check-map CHANGE=<id>` lists them")
    if unsound:
        return EXIT_MAP_UNSOUND
    print(PASS_LINE.format(rows=rows, ids=len(collected)))
    return EXIT_OK


def _generate_main(
    args: argparse.Namespace,
    committed: Sequence[MapRow],
    result: Generated,
    problems: Sequence[str],
) -> int:
    """`make scenario-map`: write the generated map unless a marker is malformed or too many ids go."""
    if problems or result.malformed:
        _print_list(MALFORMED_HEADING, [*problems, *result.malformed])
        print("Map not written")
        return EXIT_MAP_UNSOUND
    lost = lost_ids(committed, result.rows)
    if exceeds_guard(lost, committed):
        print(f"Refused: {len(lost)} test ids would lose every row: map kept")
        return EXIT_REFUSED
    _write_whole(args.map, render(result.rows))
    _print_list("Removed ids", lost)
    _print_list("New ids with no row", result.unmapped)
    print(f"rows from markers: {result.from_markers}")
    return EXIT_NEW_IDS if result.unmapped else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP, help="the scenario map CSV")
    parser.add_argument(
        "--records",
        help="file with the JSON of the spec_markers plugin (default: collect the suite with it)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing; list unmapped ids, malformed markers, unknown names, inconsistent "
        "rows and what is not generated, exit 5 if any",
    )
    parser.add_argument(
        "--allow-unmapped",
        action="store_true",
        help="with --check, do not fail on collected ids that have no row yet",
    )
    parser.add_argument(
        "--openspec",
        type=Path,
        default=DEFAULT_OPENSPEC,
        help="the openspec folder whose specs name the capabilities, requirements and scenarios",
    )
    parser.add_argument(
        "--change",
        help="with --check, also fail on the ADDED scenarios of this open change that no test marks",
    )
    args = parser.parse_args(argv)
    if args.allow_unmapped and not args.check:
        parser.error("--allow-unmapped applies only with --check")
    if args.change and not args.check:
        parser.error("--change applies only with --check")
    if args.change and args.change not in open_changes(args.openspec):
        parser.error(f"--change {args.change!r} is not an open change folder under changes/")
    with args.map.open("r", newline="") as handle:
        map_text = handle.read()
    try:
        _, map_records = _records(map_text, CHECKED_COLUMNS)
    except MalformedMapError as error:
        print(f"The map {args.map} is malformed ({error}): map kept")
        return EXIT_MALFORMED_MAP
    loaded = _load(args.records)
    if loaded is None:
        print("Collection failed (pytest status, or no usable records): map kept")
        if args.check:
            print("Install the extras the tests need (make install), then run it again")
        return EXIT_COLLECTION_FAILED
    records, problems = loaded
    committed = committed_rows(map_records)
    result = generate(records)
    if args.check:
        collected = {record.function for record in records}
        return _check_main(map_text, committed, collected, result, problems, args)
    return _generate_main(args, committed, result, problems)


if __name__ == "__main__":
    sys.exit(main())
