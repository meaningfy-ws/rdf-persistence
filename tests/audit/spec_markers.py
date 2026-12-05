"""Read the ``spec`` markers of the collected tests, for the scenario map (D-1 to D-3).

A pytest plugin, loaded only by the map tool with ``-p tests.audit.spec_markers``. With
``--spec-markers-out PATH`` it writes, once the collection is done, a JSON document::

    {"records": [{"nodeid", "function", "markers": [{"args", "kwargs"}], "source", "title"}],
     "problems": [{"kind", "nodeid", "detail"}]}

The plugin hooks only compose and delegate: ``closest_markers`` (D-2) and ``find_problems`` are pure.
The data it writes (records, problems, ``marker_to_row``, the JSON) is ``tests.audit.map_model``'s.
"""

import json
from collections.abc import Iterable, Sequence
from itertools import groupby
from pathlib import Path
from typing import Any

import pytest

from tests.audit.map_model import (
    SOURCE_MODULE,
    SOURCE_NONE,
    SOURCE_OWN,
    Problem,
    Record,
    SpecMarker,
    to_document,
)

OPTION = "--spec-markers-out"
MARKER_NAME = "spec"
CASE_OPEN = "["
CASES_DISAGREE = "cases disagree"
UNKNOWN_TITLE = "unknown scenario title"
DUPLICATE_TITLE = "duplicate title"
TABLE_NAME = "SPEC_SCENARIOS"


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
    """The problems the records show: cases that disagree and the D-5 title checks."""
    records = list(records)
    return _cases_disagree(records) + _title_problems(records)


def _title_problems(records: Sequence[Record]) -> list[Problem]:
    problems = []
    for module, group in groupby(sorted(records, key=lambda r: r.module), key=lambda r: r.module):
        cases = list(group)
        functions_by_title: dict[str, set[str]] = {}
        for record in cases:
            if record.title is not None:
                functions_by_title.setdefault(record.title, set()).add(record.function)
        keys = {key for record in cases for key in record.table}
        problems += [
            Problem(UNKNOWN_TITLE, module, title)
            for title in sorted(keys - functions_by_title.keys())
        ]
        problems += [
            Problem(DUPLICATE_TITLE, module, title)
            for title, functions in sorted(functions_by_title.items())
            if len(functions) > 1
        ]
    return problems


def _as_list(marks: Any) -> list[Any]:
    return list(marks) if isinstance(marks, list | tuple) else [marks]


def _table_of(item: pytest.Item) -> dict[str, Any]:
    return getattr(getattr(item, "module", None), TABLE_NAME, None) or {}


def _title_of(item: pytest.Item) -> str | None:
    scenario = getattr(getattr(item, "obj", None), "__scenario__", None)
    return getattr(scenario, "name", None)


def apply_scenario_table(item: pytest.Item) -> None:
    """D-5: put the markers of the item's module table, under its scenario title, on the item."""
    table = _table_of(item)
    title = _title_of(item)
    if title in table:
        for mark in _as_list(table[title]):
            item.add_marker(mark)


def _cases_disagree(records: Iterable[Record]) -> list[Problem]:
    problems = []
    for function, cases in groupby(
        sorted(records, key=lambda r: r.function), key=lambda r: r.function
    ):
        sets = {frozenset(case.markers) for case in cases}
        if len(sets) > 1:
            problems.append(Problem(CASES_DISAGREE, function, f"{len(sets)} different marker sets"))
    return problems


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
    return Record(
        item.nodeid,
        function_of(item.nodeid),
        markers,
        source,
        _title_of(item),
        tuple(_table_of(item)),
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
