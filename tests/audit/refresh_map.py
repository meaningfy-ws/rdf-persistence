"""Refresh `scenario-map.csv` against the collected tests (test-suite-grooming PD-16).

Standard library only. It reads the node ids of `pytest --collect-only --verbosity=-1` (from a
file, stdin or by running pytest), reduces each node id to its function id (the `[case]` suffix dropped), removes
the map rows whose function is gone, and lists the function ids that have no row yet, for a
person to map. A row whose test file was renamed (`git diff --name-status -M --base`, or an
explicit `--moved OLD=NEW` file or folder pair) is re-keyed to the new path when the same function
is collected there; such rows do not count as removed. Without git the run goes on with no moves
and a warning line. Exit status: 0 when no id is unmapped, 1 otherwise; the map is kept untouched
with 2 when the collection failed (pytest status other than 0 or 5, or no node ids), 3 when more
than 20 % of the rows would be removed, and 4 when the map itself is malformed (no `test` column,
or a row shorter than the header). The rewrite goes through a temporary file, so the map is
replaced whole or not at all.

`--check` writes nothing: it lists the stale rows, the unmapped ids (unless `--allow-unmapped`),
the names no spec holds and the rows whose level, columns and confidence disagree, each under its
heading, and exits 5 when any list is not empty (2 when the collection failed, 4 when the map is
malformed); a sound map prints one line and exits 0. The map is read and validated before the suite
is collected, and an option of the other mode (`--allow-unmapped` without `--check`, `--moved` or
`--base` with it) is a usage error (exit 2) before anything is read.
"""

import argparse
import csv
import io
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

EXIT_OK = 0
EXIT_NEW_IDS = 1
EXIT_COLLECTION_FAILED = 2
EXIT_REFUSED = 3
EXIT_MALFORMED_MAP = 4
EXIT_MAP_UNSOUND = 5
PYTEST_OK = 0
PYTEST_NO_TESTS = 5
COLLECT_STATUSES = (PYTEST_OK, PYTEST_NO_TESTS)
MAX_REMOVED_SHARE = 0.2

CRLF = "\r\n"
LF = "\n"
NODE_SEPARATOR = "::"
CASE_OPEN = "["
TAB = "\t"
RENAME_STATUS = "R"
DEFAULT_BASE = "develop"
TEST_COLUMN = "test"
TEMP_SUFFIX = ".tmp"
STDIN_MARKER = "-"
DEFAULT_MAP = Path(__file__).with_name("scenario-map.csv")
DEFAULT_OPENSPEC = Path(__file__).resolve().parents[2] / "openspec"
ARCHIVE_FOLDER = "archive"
REQUIREMENT_HEADING = "### Requirement:"
SCENARIO_HEADING = "#### Scenario:"
STALE_HEADING = "Stale rows"
UNMAPPED_HEADING = "Unmapped ids"
UNKNOWN_HEADING = "Unknown names"
INCONSISTENT_HEADING = "Inconsistent rows"
CHECK_HEADINGS = (STALE_HEADING, UNMAPPED_HEADING, UNKNOWN_HEADING, INCONSISTENT_HEADING)
LEVELS = ("scenario", "requirement", "capability", "none")
CONFIDENCES = ("high", "medium", "low", "none")
NONE_REASON = re.compile(r"^(tooling|test helper|no requirement yet|design decision \S+)(;.*)?$")
PASS_LINE = "scenario map in step: {rows} rows, {ids} collected tests"
CHECKED_COLUMNS = ("level", "capability", "requirement", "scenario", "confidence", "evidence")
# --verbosity sets the level outright, so the `-q` of pytest.ini's addopts cannot push it to the
# per-file counts a relative `-qq` gives (one node id per line needs exactly -1).
COLLECT_COMMAND = (
    "uv",
    "run",
    "pytest",
    "tests",
    "--collect-only",
    "--verbosity=-1",
    "-p",
    "no:randomly",
)


class MalformedMapError(ValueError):
    """The scenario map cannot be read as a table with a `test` column."""


class GitUnavailableError(RuntimeError):
    """The renames could not be read from git."""


@dataclass(frozen=True)
class Refresh:
    """The refreshed map text, the ids of removed and re-keyed rows and the ids with no row."""

    text: str
    removed: list[str]
    new: list[str]
    total: int
    rekeyed: list[tuple[str, str]] = field(default_factory=list)


def renames(name_status: str) -> dict[str, str]:
    """The `old -> new` file pairs of the `R<score>\\told\\tnew` lines of `git diff --name-status`."""
    moves: dict[str, str] = {}
    for line in name_status.splitlines():
        status, *paths = line.split(TAB)
        if status.startswith(RENAME_STATUS) and len(paths) == 2:
            moves[paths[0]] = paths[1]
    return moves


def git_renames(base: str) -> dict[str, str]:
    """The test files renamed since `base`; raises `GitUnavailableError` when git cannot say."""
    command = ["git", "diff", "--name-status", "-M", base, "--", "tests"]
    try:
        run = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as error:
        raise GitUnavailableError(str(error)) from error
    if run.returncode != 0:
        raise GitUnavailableError(run.stderr.strip() or f"git exited with {run.returncode}")
    return renames(run.stdout)


def _moved_pair(text: str) -> tuple[str, str]:
    """An `OLD=NEW` argument as a pair; anything else is a usage error."""
    old, separator, new = text.partition("=")
    if not (old and separator and new):
        raise argparse.ArgumentTypeError(f"expected OLD=NEW, got {text!r}")
    return old.rstrip("/"), new.rstrip("/")


def _moved_id(test_id: str, moves: dict[str, str]) -> str | None:
    """`test_id` at the path a move gives its file (a file or a folder prefix), if one does."""
    path, separator, rest = test_id.partition(NODE_SEPARATOR)
    for old, new in moves.items():
        if path == old or path.startswith(old + "/"):
            return new + path[len(old) :] + separator + rest
    return None


def function_ids(collect_output: str) -> set[str]:
    """The function ids of the collected node ids; non-node lines are ignored."""
    ids: set[str] = set()
    for line in collect_output.splitlines():
        node = line.strip()
        if NODE_SEPARATOR in node and " " not in node.split(CASE_OPEN, 1)[0]:
            ids.add(node.split(CASE_OPEN, 1)[0])
    return ids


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
    report[STALE_HEADING] = [test for test in sorted(held) if test not in collected]
    report[UNMAPPED_HEADING] = sorted(collected - held)
    for record in records:
        test = record[TEST_COLUMN]
        report[UNKNOWN_HEADING] += [f"{test}: {name}" for name in _unknown_names(record, names)]
        problem = _inconsistency(record)
        if problem:
            report[INCONSISTENT_HEADING].append(f"{test}: {problem}")
    return report, len(records)


def refresh(map_text: str, collected: set[str], moves: dict[str, str] | None = None) -> Refresh:
    """Re-key the rows of moved tests, drop those of functions not in `collected`, list new ids.

    A row whose id is gone is re-keyed when `moves` gives its file a new path at which the same
    function is collected (and no row holds that id already); otherwise it is dropped.
    """
    moves = moves or {}
    header, rows = read_map(map_text)
    column = header.index(TEST_COLUMN)
    held = {row[column] for row in rows}
    kept: list[list[str]] = []
    removed: list[str] = []
    rekeyed: list[tuple[str, str]] = []
    for row in rows:
        old = row[column]
        new = _moved_id(old, moves) if old not in collected else None
        if old in collected:
            kept.append(row)
        elif new in collected and new not in held:
            held.add(new)
            rekeyed.append((old, new))
            kept.append([*row[:column], new, *row[column + 1 :]])
        else:
            removed.append(old)
    mapped = {row[column] for row in kept}
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=CRLF if CRLF in map_text else LF)
    writer.writerow(header)
    writer.writerows(kept)
    return Refresh(out.getvalue(), removed, sorted(collected - mapped), len(rows), rekeyed)


def _collect(source: str | None) -> tuple[str, int]:
    """The collect output and the pytest exit status (OK when read from a file or stdin)."""
    if source == STDIN_MARKER:
        return sys.stdin.read(), PYTEST_OK
    if source:
        return Path(source).read_text(), PYTEST_OK
    run = subprocess.run(COLLECT_COMMAND, capture_output=True, text=True, check=False)
    return run.stdout, run.returncode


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


def _check_main(map_text: str, collected: set[str], args: argparse.Namespace) -> int:
    """`--check`: print what is wrong with the map under its headings; write nothing."""
    report, rows = checked(map_text, collected, spec_names(args.openspec))
    if args.allow_unmapped:
        report[UNMAPPED_HEADING] = []
    for heading, lines in report.items():
        if lines:
            print(f"{heading} ({len(lines)}):")
            print("\n".join(f"  {line}" for line in lines))
    if any(report.values()):
        return EXIT_MAP_UNSOUND
    print(PASS_LINE.format(rows=rows, ids=len(collected)))
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP, help="the scenario map CSV")
    parser.add_argument(
        "--collect",
        help=f"file with `pytest --collect-only --verbosity=-1` output, or {STDIN_MARKER} for stdin "
        "(default: run pytest)",
    )
    parser.add_argument(
        "--base",
        help=f"git ref the renamed test files are read against (default {DEFAULT_BASE}); not with --check",
    )
    parser.add_argument(
        "--moved",
        type=_moved_pair,
        action="append",
        default=[],
        metavar="OLD=NEW",
        help="a moved file or folder prefix, re-keying its rows; repeatable",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing; list stale, unmapped, unknown-name and inconsistent rows, exit 5 if any",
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
    args = parser.parse_args(argv)
    if args.allow_unmapped and not args.check:
        parser.error("--allow-unmapped applies only with --check")
    if args.check and (args.moved or args.base is not None):
        parser.error(f"{'--moved' if args.moved else '--base'} does not apply with --check")
    with args.map.open("r", newline="") as handle:
        map_text = handle.read()
    try:
        _records(map_text, CHECKED_COLUMNS if args.check else ())
    except MalformedMapError as error:
        print(f"The map {args.map} is malformed ({error}): map kept")
        return EXIT_MALFORMED_MAP
    base = args.base or DEFAULT_BASE
    collect_output, pytest_status = _collect(args.collect)
    collected = function_ids(collect_output)
    if pytest_status not in COLLECT_STATUSES or not collected:
        print(f"Collection failed (pytest status {pytest_status}, {len(collected)} ids): map kept")
        if args.check:
            print("Install the extras the tests need (make install), then run it again")
        return EXIT_COLLECTION_FAILED
    if args.check:
        return _check_main(map_text, collected, args)
    moves: dict[str, str] = {}
    try:
        moves.update(git_renames(base))
    except GitUnavailableError as error:
        print(f"Warning: no moves from git against {base} ({error})")
    moves.update(args.moved)
    result = refresh(map_text, collected, moves)
    if len(result.removed) > MAX_REMOVED_SHARE * result.total:
        print(f"Refused: {len(result.removed)} of {result.total} rows would go: map kept")
        return EXIT_REFUSED
    _write_whole(args.map, result.text)
    print(f"Re-keyed rows ({len(result.rekeyed)}):")
    print("\n".join(f"  {old} -> {new}" for old, new in result.rekeyed))
    print(f"Removed rows ({len(result.removed)}):")
    print("\n".join(f"  {test}" for test in result.removed))
    print(f"New ids with no row ({len(result.new)}):")
    print("\n".join(f"  {test}" for test in result.new))
    return EXIT_NEW_IDS if result.new else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
