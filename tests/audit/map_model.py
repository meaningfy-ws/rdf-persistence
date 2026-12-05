"""The scenario map's model: markers, rows, records and the JSON between the plugin and the tool.

Plain data and pure functions, no pytest: the plugin (`spec_markers`) writes `to_document`, the map
tool reads `read_document`, `marker_to_row` is the D-3 table. The one reason to change here is the
shape of the map's data (scenario-map-from-markers L3-1, L3-2).
"""

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any

NODE_SEPARATOR = "::"
SOURCE_OWN = "own"
SOURCE_MODULE = "module"
SOURCE_NONE = "none"
MAX_POSITIONAL = 3
CONFIDENCES = ("high", "medium", "low")
KEYWORDS = ("confidence", "part", "none")
DEFAULT_CONFIDENCE = "high"
MARKER_TOKEN = "marker"
PART_TOKEN = "part"
LEVEL_BY_ARGUMENTS = ("capability", "requirement", "scenario")


class MalformedMarkerError(ValueError):
    """A ``spec`` marker the D-3 table does not know; it gives no row."""


@dataclass(frozen=True)
class SpecMarker:
    """One ``spec`` mark: its positional arguments and its keywords (sorted pairs, so it hashes)."""

    args: tuple[Any, ...]
    kwargs: tuple[tuple[str, Any], ...] = ()


@dataclass(frozen=True)
class MapRow:
    """One row of the scenario map, in the order of its seven columns."""

    test: str
    level: str
    capability: str
    requirement: str
    scenario: str
    confidence: str
    evidence: str


@dataclass(frozen=True)
class Record:
    """What the plugin knows of one collected item."""

    nodeid: str
    function: str
    markers: tuple[SpecMarker, ...]
    source: str
    title: str | None
    table: tuple[str, ...] = ()  # the keys of the module's ``SPEC_SCENARIOS`` (D-5)

    @property
    def module(self) -> str:
        return self.nodeid.split(NODE_SEPARATOR, 1)[0]


@dataclass(frozen=True)
class Problem:
    """A finding at collection time; the map tool lists it and refuses to write."""

    kind: str
    nodeid: str
    detail: str = ""


def marker_to_row(marker: SpecMarker, test: str) -> MapRow:
    """The row of one marker for ``test`` (D-3); ``MalformedMarkerError`` when it has none."""
    options = dict(marker.kwargs)
    unknown = sorted(set(options) - set(KEYWORDS))
    if unknown:
        raise MalformedMarkerError(f"unknown keyword {', '.join(unknown)}")
    if len(marker.args) > MAX_POSITIONAL:
        raise MalformedMarkerError(f"more than three positional arguments, got {len(marker.args)}")
    if "none" in options:
        if marker.args or set(options) != {"none"}:
            raise MalformedMarkerError("none takes no other argument")
        return MapRow(test, "none", "", "", "", "none", f"{options['none']}; {MARKER_TOKEN}")
    if not marker.args:
        raise MalformedMarkerError("no capability and no none")
    confidence = options.get("confidence", DEFAULT_CONFIDENCE)
    if confidence not in CONFIDENCES:
        raise MalformedMarkerError(
            f"confidence {confidence!r} is not one of {', '.join(CONFIDENCES)}"
        )
    capability, requirement, scenario = (*marker.args, "", "")[:MAX_POSITIONAL]
    evidence = f"{MARKER_TOKEN}; {PART_TOKEN}" if options.get("part") else MARKER_TOKEN
    level = LEVEL_BY_ARGUMENTS[len(marker.args) - 1]
    return MapRow(test, level, capability, requirement, scenario, confidence, evidence)


def to_document(records: Sequence[Record], problems: Sequence[Problem]) -> dict[str, Any]:
    """The JSON document (D-1); the one place where the dataclasses become plain data."""
    return {
        "records": [
            {
                "nodeid": r.nodeid,
                "function": r.function,
                "markers": [{"args": list(m.args), "kwargs": dict(m.kwargs)} for m in r.markers],
                "source": r.source,
                "title": r.title,
            }
            for r in records
        ],
        "problems": [asdict(p) for p in problems],
    }


def read_document(text: str) -> tuple[list[Record], list[Problem]]:
    """The records and the problems of the plugin's JSON; `ValueError` or `KeyError` if it is not that."""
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
    return records, [Problem(**problem) for problem in document["problems"]]
