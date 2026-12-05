"""Generate the scenario map's rows from the plugin's records (scenario-map-from-markers D-6, D-9).

Pure: no file, no process. `generate` gives each collected function the rows of its closest markers
(its own, else its module's), none leaves it unmapped; `lost_ids` and `exceeds_guard` are the removal
guard.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from tests.audit.map_model import (
    SOURCE_MODULE,
    SOURCE_OWN,
    MalformedMarkerError,
    MapRow,
    Record,
    SpecMarker,
    marker_to_row,
)

MAX_LOST_SHARE = 0.2


@dataclass(frozen=True)
class Generated:
    """The generated rows and what the run has to tell: the count, unmapped tests, bad markers."""

    rows: tuple[MapRow, ...]
    from_markers: int
    unmapped: tuple[str, ...]
    malformed: tuple[str, ...]


def _marker_rows(function: str, markers: Sequence[SpecMarker]) -> tuple[list[MapRow], list[str]]:
    rows: list[MapRow] = []
    problems: list[str] = []
    for marker in markers:
        try:
            rows.append(marker_to_row(marker, function))
        except MalformedMarkerError as error:
            problems.append(f"{function}: {error}")
    return list(dict.fromkeys(rows)), problems


def generate(records: Iterable[Record]) -> Generated:
    """Each collected function's marker rows (D-6): its own markers or its module's; none leaves it
    unmapped."""
    functions: dict[str, Record] = {}
    for record in records:
        functions.setdefault(record.function, record)
    rows: list[MapRow] = []
    malformed: list[str] = []
    unmapped: list[str] = []
    for function, record in sorted(functions.items(), key=lambda item: item[0]):
        if record.source in (SOURCE_OWN, SOURCE_MODULE):
            marked, problems = _marker_rows(function, record.markers)
            rows += marked
            malformed += problems
        else:
            unmapped.append(function)
    return Generated(tuple(rows), len(rows), tuple(unmapped), tuple(malformed))


def lost_ids(committed: Iterable[MapRow], generated: Iterable[MapRow]) -> list[str]:
    """The committed test ids with no generated row (D-9)."""
    present = {row.test for row in generated}
    return sorted({row.test for row in committed if row.test not in present})


def exceeds_guard(lost: Sequence[str], committed: Iterable[MapRow]) -> bool:
    """True when the lost ids are over a fifth of the ids the committed map holds (D-9)."""
    return len(lost) > MAX_LOST_SHARE * len({row.test for row in committed})
