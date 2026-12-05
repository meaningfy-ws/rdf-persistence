"""Read the ``spec`` markers of the collected tests, for the scenario map (D-1 to D-3).

A pytest plugin, loaded only by the map tool with ``-p tests.audit.spec_markers``. With
``--spec-markers-out PATH`` it writes, once the collection is done, a JSON document::

    {"records": [{"nodeid", "function", "markers": [{"args", "kwargs"}], "source", "title"}],
     "problems": [{"kind", "nodeid", "detail"}]}

The plugin hooks only compose and delegate: ``closest_markers`` (D-2), ``find_problems`` and
``marker_to_row`` (D-3) are pure and importable by the map tool.
"""

import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from itertools import groupby
from pathlib import Path
from typing import Any

import pytest

OPTION = "--spec-markers-out"
MARKER_NAME = "spec"
CASE_OPEN = "["
NODE_SEPARATOR = "::"
SOURCE_OWN = "own"
SOURCE_MODULE = "module"
SOURCE_NONE = "none"
CASES_DISAGREE = "cases disagree"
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


def closest_markers(
    chain: Iterable[tuple[str, Sequence[SpecMarker]]],
) -> tuple[tuple[SpecMarker, ...], str]:
    """D-2: the markers of the first node that holds any, and where they sit.

    ``chain`` runs from the innermost node (function) outwards, each node as ``(kind, markers)``
    with kind ``own`` (function, class) or ``module``. Identical markers count once.
    """
    for kind, markers in chain:
        if markers:
            return tuple(dict.fromkeys(markers)), kind
    return (), SOURCE_NONE


def function_of(nodeid: str) -> str:
    """The node id without its ``[case]`` suffix."""
    return nodeid.split(CASE_OPEN, 1)[0]


def find_problems(records: Iterable[Record]) -> list[Problem]:
    """The problems the records show; task 1.2 adds the scenario-title checks here."""
    return _cases_disagree(records)


def _cases_disagree(records: Iterable[Record]) -> list[Problem]:
    problems = []
    for function, cases in groupby(
        sorted(records, key=lambda r: r.function), key=lambda r: r.function
    ):
        sets = {frozenset(case.markers) for case in cases}
        if len(sets) > 1:
            problems.append(Problem(CASES_DISAGREE, function, f"{len(sets)} different marker sets"))
    return problems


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


def _spec_markers(node: pytest.Item | pytest.Collector) -> tuple[SpecMarker, ...]:
    return tuple(
        SpecMarker(tuple(m.args), tuple(sorted(m.kwargs.items())))
        for m in node.own_markers
        if m.name == MARKER_NAME
    )


def _chain(item: pytest.Item) -> list[tuple[str, tuple[SpecMarker, ...]]]:
    """Function, class, module with their own ``spec`` markers; never pytest's merged view."""
    chain = []
    for node in reversed(item.listchain()):
        if isinstance(node, pytest.Module):
            chain.append((SOURCE_MODULE, _spec_markers(node)))
        elif isinstance(node, pytest.Class | pytest.Function):
            chain.append((SOURCE_OWN, _spec_markers(node)))
    return chain


def record_of(item: pytest.Item) -> Record:
    markers, source = closest_markers(_chain(item))
    scenario = getattr(getattr(item, "obj", None), "__scenario__", None)
    return Record(
        item.nodeid, function_of(item.nodeid), markers, source, getattr(scenario, "name", None)
    )


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        OPTION, default=None, help="write the spec markers of the collected tests here"
    )


def pytest_collection_finish(session: pytest.Session) -> None:
    out = session.config.getoption(OPTION)
    if out is None:
        return
    records = [record_of(item) for item in session.items]
    document = to_document(records, find_problems(records))
    Path(out).write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
