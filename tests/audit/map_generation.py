"""Generate the scenario map's rows from the plugin's records (scenario-map-from-markers D-6, D-9).

Pure: no file, no process. `read_document` turns the plugin's JSON (D-1) into records; `generate`
applies the stage 1 hybrid order; `lost_ids` and `exceeds_guard` are the removal guard. Stage 2
deletes the hand-row rule, the re-keying and `moves`.
"""

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from tests.audit.spec_markers import (
    MARKER_TOKEN,
    SOURCE_MODULE,
    SOURCE_OWN,
    MalformedMarkerError,
    MapRow,
    Problem,
    Record,
    SpecMarker,
    marker_to_row,
)

NODE_SEPARATOR = "::"
MARKER_EVIDENCE = re.compile(rf"(^|; ){MARKER_TOKEN}(;|$)")
MAX_LOST_SHARE = 0.2


@dataclass(frozen=True)
class Generated:
    """The generated rows and what the run has to tell: counts, replaced hand rows, unmapped tests."""

    rows: tuple[MapRow, ...]
    from_markers: int
    kept: int
    replaced: tuple[str, ...]
    unmapped: tuple[str, ...]
    rekeyed: tuple[tuple[str, str], ...]
    malformed: tuple[str, ...]


def read_document(text: str) -> tuple[list[Record], list[str]]:
    """The records and the problem lines of the plugin's JSON; `ValueError` or `KeyError` if it is not that."""
    document: dict[str, Any] = json.loads(text)
    records = [
        Record(
            item["nodeid"],
            item["function"],
            tuple(
                SpecMarker(tuple(marker["args"]), tuple(sorted(marker["kwargs"].items())))
                for marker in item["markers"]
            ),
            item["source"],
            item["title"],
        )
        for item in document["records"]
    ]
    problems = [_problem_line(Problem(**problem)) for problem in document["problems"]]
    return records, problems


def _problem_line(problem: Problem) -> str:
    detail = f" ({problem.detail})" if problem.detail else ""
    return f"{problem.nodeid}: {problem.kind}{detail}"


def moved_id(test_id: str, moves: dict[str, str]) -> str | None:
    """`test_id` at the path a move gives its file (a file or a folder prefix), if one does."""
    path, separator, rest = test_id.partition(NODE_SEPARATOR)
    for old, new in moves.items():
        if path == old or path.startswith(old + "/"):
            return new + path[len(old) :] + separator + rest
    return None


def _hand_rows(
    committed: Iterable[MapRow], collected: set[str], moves: dict[str, str]
) -> tuple[dict[str, list[MapRow]], dict[str, str]]:
    """The committed rows without the `marker` token, by collected test, and the re-keyed ids."""
    held = {row.test for row in committed}
    by_test: dict[str, list[MapRow]] = {}
    rekeyed: dict[str, str] = {}
    for row in committed:
        if MARKER_EVIDENCE.search(row.evidence):
            continue
        test = row.test
        if test not in collected:
            new = moved_id(test, moves)
            if new not in collected or new in held:
                continue
            rekeyed[test] = new
            test = new
        by_test.setdefault(test, []).append(replace(row, test=test))
    return {test: list(dict.fromkeys(rows)) for test, rows in by_test.items()}, rekeyed


def _marker_rows(function: str, markers: Sequence[SpecMarker]) -> tuple[list[MapRow], list[str]]:
    rows: list[MapRow] = []
    problems: list[str] = []
    for marker in markers:
        try:
            rows.append(marker_to_row(marker, function))
        except MalformedMarkerError as error:
            problems.append(f"{function}: {error}")
    return list(dict.fromkeys(rows)), problems


def generate(
    records: Iterable[Record], committed: Sequence[MapRow], moves: dict[str, str] | None = None
) -> Generated:
    """Each collected function's rows from the first rule that applies (D-6): its own markers, the
    committed hand rows, its module's markers; none leaves it unmapped."""
    functions: dict[str, Record] = {}
    for record in records:
        functions.setdefault(record.function, record)
    hand, rekeyed = _hand_rows(committed, set(functions), moves or {})
    rows: list[MapRow] = []
    malformed: list[str] = []
    replaced: list[str] = []
    unmapped: list[str] = []
    from_markers = kept = 0
    for function, record in sorted(functions.items(), key=lambda item: item[0]):
        if record.source == SOURCE_OWN or (record.source == SOURCE_MODULE and function not in hand):
            marked, problems = _marker_rows(function, record.markers)
            rows += marked
            malformed += problems
            from_markers += len(marked)
            if record.source == SOURCE_OWN and function in hand:
                replaced.append(function)
        elif function in hand:
            rows += hand[function]
            kept += len(hand[function])
        else:
            unmapped.append(function)
    return Generated(
        tuple(rows),
        from_markers,
        kept,
        tuple(replaced),
        tuple(unmapped),
        tuple(rekeyed.items()),
        tuple(malformed),
    )


def lost_ids(
    committed: Iterable[MapRow], generated: Iterable[MapRow], moves: dict[str, str]
) -> list[str]:
    """The committed test ids with no generated row, at their own or their moved path (D-9)."""
    present = {row.test for row in generated}
    return sorted(
        {
            row.test
            for row in committed
            if row.test not in present and moved_id(row.test, moves) not in present
        }
    )


def exceeds_guard(lost: Sequence[str], committed: Iterable[MapRow]) -> bool:
    """True when the lost ids are over a fifth of the ids the committed map holds (D-9)."""
    return len(lost) > MAX_LOST_SHARE * len({row.test for row in committed})
