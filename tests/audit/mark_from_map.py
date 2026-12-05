"""Write the committed scenario map into the test files as ``spec`` markers (D-7).

A one-shot migration script, run once by the lead in stage 1 and deleted in stage 2. It reads the
committed map CSV and the records JSON of ``spec_markers`` and edits the test files with the
standard library only (``ast`` for positions, text insertion)::

    uv run python -m tests.audit.mark_from_map tests/audit/scenario-map.csv records.json .

The third argument is the folder the map's test paths are relative to. It prints what the lead
reads before the equivalence check: duplicates dropped, rows flagged ``part``, rows holding the
word ``part`` without the token, the tests it could not place, and counts.
"""

import ast
import csv
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from tests.audit.spec_markers import (
    DEFAULT_CONFIDENCE,
    LEVEL_BY_ARGUMENTS,
    NODE_SEPARATOR,
    TABLE_NAME,
    MapRow,
    function_of,
)

EXIT_OK = 0
SEPARATOR = "; "
PART_TOKEN = re.compile(r"(^|; )part(:|;|$| \()")
PART_WORD = re.compile(r"\bpart\b")
PYTEST_MARK = "pytest.mark.spec"
MARK_FRAGMENT = "mark.spec"
PYTESTMARK = "pytestmark"
IMPORT_PYTEST = "import pytest\n"
NONE_LEVEL = "none"
NEWLINE = "\n"


@dataclass(frozen=True, order=True)
class Mark:
    """What one row says, as one marker: the identity D-7 counts for the default."""

    level: str
    capability: str
    requirement: str
    scenario: str
    confidence: str
    part: bool
    reason: str


@dataclass
class Edits:
    """Line edits, by 1-based source line; applied in one pass by ``apply_edits``."""

    before: dict[int, list[str]] = field(default_factory=dict)
    after: dict[int, list[str]] = field(default_factory=dict)
    replace: dict[int, tuple[int, str]] = field(default_factory=dict)

    def insert_before(self, line: int, text: str) -> None:
        self.before.setdefault(line, []).append(text)

    def insert_after(self, line: int, text: str) -> None:
        self.after.setdefault(line, []).append(text)

    def replace_lines(self, first: int, last: int, text: str) -> None:
        self.replace[first] = (last, text)


@dataclass
class Report:
    """What the lead reads, over the whole run."""

    duplicates: int = 0
    flagged: list[str] = field(default_factory=list)
    unflagged: list[str] = field(default_factory=list)
    unplaced: list[str] = field(default_factory=list)
    files: int = 0
    functions: int = 0
    table_entries: int = 0


# --- reading the rows (the CSV edge) -------------------------------------------------------------


def read_rows(map_text: str) -> list[MapRow]:
    """The map's rows, in file order."""
    reader = csv.DictReader(map_text.splitlines())
    return [MapRow(**{name: row[name] for name in MapRow.__dataclass_fields__}) for row in reader]


def is_part(row: MapRow) -> bool:
    return PART_TOKEN.search(row.evidence) is not None


def mark_of(row: MapRow) -> Mark:
    reason = row.evidence.split(SEPARATOR, 1)[0] if row.level == NONE_LEVEL else ""
    return Mark(
        row.level,
        row.capability,
        row.requirement,
        row.scenario,
        row.confidence,
        is_part(row),
        reason,
    )


def choose_default(marks_by_function: dict[str, list[Mark]]) -> Mark | None:
    """The most common mark among functions with one row; ties go to the smallest (D-7 step 1)."""
    counts = Counter(marks[0] for marks in marks_by_function.values() if len(marks) == 1)
    if not counts:
        return None
    return min(counts, key=lambda mark: (-counts[mark], mark))


# --- writing markers (pure text) -----------------------------------------------------------------


def expression(mark: Mark) -> str:
    """``pytest.mark.spec(...)`` for one mark; ``repr`` for strings, keywords only where D-7 says."""
    if mark.level == NONE_LEVEL:
        return f"{PYTEST_MARK}(none={mark.reason!r})"
    count = LEVEL_BY_ARGUMENTS.index(mark.level) + 1
    arguments = [repr(v) for v in (mark.capability, mark.requirement, mark.scenario)[:count]]
    if mark.confidence != DEFAULT_CONFIDENCE:
        arguments.append(f"confidence={mark.confidence!r}")
    if mark.part:
        arguments.append("part=True")
    return f"{PYTEST_MARK}({', '.join(arguments)})"


def _list_of(expressions: list[str]) -> str:
    return expressions[0] if len(expressions) == 1 else f"[{', '.join(expressions)}]"


def table_text(entries: dict[str, list[Mark]]) -> str:
    items = ", ".join(
        f"{title!r}: {_list_of([expression(m) for m in marks])}" for title, marks in entries.items()
    )
    return f"{TABLE_NAME} = {{{items}}}"


# --- reading positions (ast) ---------------------------------------------------------------------


def find_function(
    tree: ast.Module, parts: Sequence[str]
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """The function at a qualified path (``Class``, ``test``), never by bare name."""
    body: list[ast.stmt] = tree.body
    for name in parts[:-1]:
        classes = [n for n in body if isinstance(n, ast.ClassDef) and n.name == name]
        if not classes:
            return None
        body = classes[0].body
    for node in body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == parts[-1]:
            return node
    return None


def _top_level(tree: ast.Module, kinds: tuple[type, ...]) -> list[ast.stmt]:
    return [node for node in tree.body if isinstance(node, kinds)]


def _is_assignment_of(node: ast.stmt, name: str) -> bool:
    return isinstance(node, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == name for t in node.targets
    )


def _assignment(tree: ast.Module, name: str) -> ast.Assign | None:
    found = [n for n in tree.body if _is_assignment_of(n, name)]
    return found[0] if found else None  # type: ignore[return-value]


def _has_pytest_import(tree: ast.Module) -> bool:
    return any(
        isinstance(n, ast.Import) and any(a.name == "pytest" and a.asname is None for a in n.names)
        for n in tree.body
    )


def _head_end(tree: ast.Module) -> int:
    """The last line of the docstring and of any ``from __future__`` import (0 when neither)."""
    end = 0
    for index, node in enumerate(tree.body):
        is_docstring = (
            index == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        )
        is_future = isinstance(node, ast.ImportFrom) and node.module == "__future__"
        if is_docstring or is_future:
            end = node.end_lineno or end
        else:
            break
    return end


def _imports_end(tree: ast.Module) -> int:
    ends = [n.end_lineno or 0 for n in _top_level(tree, (ast.Import, ast.ImportFrom))]
    return max(ends, default=_head_end(tree))


def _carries_spec(node: ast.AST) -> bool:
    return MARK_FRAGMENT in ast.unparse(node)


# --- planning the edits of one file --------------------------------------------------------------


def _module_mark_value(source: str, assign: ast.Assign, new: str) -> str:
    """The new right-hand side of an existing ``pytestmark``: a list holding old and new."""
    old = ast.get_source_segment(source, assign.value) or ""
    if isinstance(assign.value, ast.List):
        inner = old[1:-1].rstrip()
        glue = " " if inner.endswith(",") else ", "
        return f"[{inner}{glue}{new}]" if inner else f"[{new}]"
    if isinstance(assign.value, ast.Tuple):
        return f"[*{old}, {new}]"
    return f"[{old}, {new}]"


def _plan_module(
    source: str,
    tree: ast.Module,
    edits: Edits,
    default: Mark | None,
    table: dict[str, list[Mark]],
) -> None:
    """Steps 2 and 4: ``import pytest``, the default ``pytestmark`` and the scenario table."""
    existing = _assignment(tree, PYTESTMARK)
    marked = existing is not None and _carries_spec(existing.value)
    wants_default = default is not None and not marked
    wants_table = bool(table) and _assignment(tree, TABLE_NAME) is None
    if not (wants_default or wants_table):
        return
    if not _has_pytest_import(tree):
        edits.insert_after(_head_end(tree), f"\n{IMPORT_PYTEST}")
    anchor = _imports_end(tree)
    if wants_default and default is not None:
        new = expression(default)
        if existing is not None:
            value = _module_mark_value(source, existing, new)
            edits.replace_lines(
                existing.lineno, existing.end_lineno or existing.lineno, f"{PYTESTMARK} = {value}\n"
            )
            anchor = existing.end_lineno or existing.lineno
        else:
            edits.insert_after(anchor, f"\n{PYTESTMARK} = {new}\n")
    elif existing is not None:
        anchor = existing.end_lineno or anchor
    if wants_table:
        lead = "" if wants_default and existing is None else NEWLINE
        edits.insert_after(anchor, f"{lead}{table_text(table)}\n")


def _plan_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef, marks: list[Mark], edits: Edits
) -> bool:
    """Step 3: one decorator line per mark above the first decorator; False when skipped (step 5)."""
    if any(_carries_spec(d) for d in node.decorator_list):
        return False
    first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
    indent = " " * node.col_offset
    for mark in marks:
        edits.insert_before(first, f"{indent}@{expression(mark)}\n")
    return True


def plan_file(
    source: str,
    marks_by_function: dict[str, list[Mark]],
    titles: dict[str, str],
) -> tuple[Edits, list[str], int, int]:
    """The edits for one file, the unplaced ids, the functions decorated, the table entries."""
    tree = ast.parse(source)
    placed: dict[str, ast.FunctionDef | ast.AsyncFunctionDef | None] = {}
    unplaced = []
    for function in marks_by_function:
        node = find_function(tree, function.split(NODE_SEPARATOR)[1:])
        if node is None and function not in titles:
            unplaced.append(function)
        else:
            placed[function] = node
    placed_marks = {f: marks_by_function[f] for f in placed}
    default = choose_default(placed_marks)
    edits = Edits()
    decorated = 0
    table: dict[str, list[Mark]] = {}
    for function, node in placed.items():
        marks = placed_marks[function]
        if marks == [default]:
            continue
        if node is None:
            table.setdefault(titles[function], marks)
        elif _plan_function(node, marks, edits):
            decorated += 1
    _plan_module(source, tree, edits, default, table)
    return edits, unplaced, decorated, len(table)


def apply_edits(source: str, edits: Edits) -> str:
    """One pass over the lines: insertions before, replacements, insertions after."""
    lines = source.splitlines(keepends=True)
    out: list[str] = list(edits.after.get(0, []))
    index = 1
    while index <= len(lines):
        out.extend(edits.before.get(index, []))
        last = index
        if index in edits.replace:
            last, text = edits.replace[index]
            out.append(text)
        else:
            out.append(lines[index - 1])
        if not out[-1].endswith(NEWLINE) and last in edits.after:
            out[-1] += NEWLINE
        out.extend(edits.after.get(last, []))
        index = last + 1
    return "".join(out)


# --- the run (I/O shell) -------------------------------------------------------------------------


def read_titles(records_text: str) -> dict[str, str]:
    """Collected function id to scenario title, for the generated tests that have one."""
    records = json.loads(records_text)["records"]
    return {function_of(r["nodeid"]): r["title"] for r in records if r["title"] is not None}


def _group(rows: Iterable[MapRow]) -> dict[str, dict[str, list[Mark]]]:
    """File path, then function id, then its marks in row order."""
    by_file: dict[str, dict[str, list[Mark]]] = {}
    for row in rows:
        function = function_of(row.test)
        path = function.split(NODE_SEPARATOR, 1)[0]
        by_file.setdefault(path, {}).setdefault(function, []).append(mark_of(row))
    return by_file


def _note_part_rows(rows: Iterable[MapRow], report: Report) -> None:
    for row in rows:
        line = f"{row.test} | {row.evidence}"
        if is_part(row):
            report.flagged.append(line)
        elif PART_WORD.search(row.evidence):
            report.unflagged.append(line)


def mark_file(
    root: Path, path: str, marks: dict[str, list[Mark]], titles: dict[str, str], report: Report
) -> None:
    target = root / path
    if not target.is_file():
        report.unplaced.extend(marks)
        return
    source = target.read_text(encoding="utf-8")
    edits, unplaced, decorated, entries = plan_file(source, marks, titles)
    report.unplaced.extend(unplaced)
    result = apply_edits(source, edits)
    if result != source:
        target.write_text(result, encoding="utf-8")
        report.files += 1
    report.functions += decorated
    report.table_entries += entries


def print_report(report: Report) -> None:
    print(f"duplicates dropped: {report.duplicates}")
    for line in report.flagged:
        print(f"part flagged: {line}")
    for line in report.unflagged:
        print(f"part not flagged: {line}")
    for test in report.unplaced:
        print(f"unplaced: {test}")
    print(
        f"files marked: {report.files}, functions marked: {report.functions}, "
        f"table entries: {report.table_entries}, unplaced: {len(report.unplaced)}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3:
        print("usage: mark_from_map MAP_CSV RECORDS_JSON ROOT", file=sys.stderr)
        return 2
    map_path, records_path, root = Path(args[0]), Path(args[1]), Path(args[2])
    all_rows = read_rows(map_path.read_text(encoding="utf-8"))
    rows = list(dict.fromkeys(all_rows))
    titles = read_titles(records_path.read_text(encoding="utf-8"))
    report = Report(duplicates=len(all_rows) - len(rows))
    _note_part_rows(rows, report)
    for path, marks in _group(rows).items():
        mark_file(root, path, marks, titles, report)
    print_report(report)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
