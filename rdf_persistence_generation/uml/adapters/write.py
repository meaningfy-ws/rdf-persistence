"""Writing the converted schemas and the report beside them (PD-22, I-2).

The files are dumped into a temporary folder inside ``out`` and moved into place, the report
last (PD-3). The only file deleted is the previous report. A ``<root>_*.yaml`` this run did not
write, and a staging folder a killed run left, are reported as ``stale-file``, never deleted. The other files the conversion draws (PD-8) are staged with them. The
root schema's ``rp_policy`` and ``rp_workflows`` are dumped as the documents the library loads, into a
temporary folder inside the staging folder, and checked by the library's loaders before anything is
moved (PD-4, D-8); a document it refuses moves nothing. Every roles and workflow file an earlier
conversion left under ``out`` is reported as ``stale-file``, unless ``out``'s manifest records it.
"""

import os
import tempfile
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path

from linkml_runtime.dumpers import yaml_dumper
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.config import ROLES_SUFFIX, WORKFLOWS_FOLDER, WORKFLOWS_SUFFIX
from rdf_persistence_generation.exceptions import OutputError
from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    ReportLine,
)
from rdf_persistence_generation.manifest import MANIFEST_NAME, recorded_outputs_of
from rdf_persistence_generation.uml.adapters.staged_behaviour import (
    behaviour_root,
    check_behaviour,
)

REPORT_SUFFIX = ".uml-report.txt"
SCHEMA_SUFFIX = ".yaml"
STAGING_PREFIX = ".uml-write-"
KEPT = "kept: this run did not write it"
REPLACED = "written by an earlier conversion; the schema's annotations replace it: delete it"
FIELD_SEPARATOR = "\t"


def report_text(report: Sequence[ReportLine]) -> str:
    """One ``<kind>\\t<element>\\t<message>`` line per item, sorted, kinds with ``-`` for ``_``."""
    lines = sorted(
        FIELD_SEPARATOR.join(
            (ReportKind(line.report_kind).value.replace("_", "-"), line.element, line.message)
        )
        for line in report
    )
    return "".join(f"{line}\n" for line in lines)


def schema_text(schema: SchemaDefinition) -> str:
    """The text of a schema file: what ``write`` writes and ``compare`` compares, one renderer (D-9)."""
    return str(yaml_dumper.dumps(schema))


def compare(schemas: Sequence[SchemaDefinition], root_name: str, folder: Path) -> list[str]:
    """The drift of ``folder`` from a fresh conversion: ``missing``, ``changed`` and ``extra`` lines, sorted by path.

    Only the schema files are compared (not the report or the diagrams); a file in ``folder`` that
    is not ``<root_name>_*.yaml`` and not produced is not reported (D-9).
    """
    texts = {f"{schema.name}{SCHEMA_SUFFIX}": schema_text(schema) for schema in schemas}
    drift: dict[str, str] = {}
    for name, text in texts.items():
        path = folder / name
        if not path.is_file():
            drift[name] = "missing"
        elif path.read_text(encoding="utf-8") != text:
            drift[name] = "changed"
    for line in _stale_in(folder, f"{root_name}_*{SCHEMA_SUFFIX}", texts):
        drift[line.element] = "extra"
    return [f"{kind} {name}" for name, kind in sorted(drift.items())]


def _stale_in(
    out: Path, pattern: str, written: Collection[str], message: str = KEPT
) -> list[ReportLine]:
    """The files matching ``pattern`` that ``written`` does not name, by their path relative to ``out``."""
    found = (
        file.relative_to(out).as_posix() for file in sorted(out.glob(pattern)) if file.is_file()
    )
    return [
        ReportLine(report_kind=ReportKind.STALE_FILE, element=name, message=message)
        for name in found
        if name not in written
    ]


def _recorded(out: Path) -> set[str]:
    """The files under ``out`` that an ``rp-manifest.json`` in ``out`` records as outputs; none without a readable one."""
    folder = out.resolve()
    paths = recorded_outputs_of(out / MANIFEST_NAME)
    return {path.relative_to(folder).as_posix() for path in paths if path.is_relative_to(folder)}


def _stale_files(out: Path, root_name: str, written: set[str]) -> list[ReportLine]:
    """The schemas this run did not write, and every roles and workflow file an earlier conversion left (D-8).

    The roles and the workflows are annotations now, so a file of either kind is old, unless the
    manifest in ``out`` records it as the generator's own output (PD-4: reported, never deleted).
    """
    recorded = _recorded(out)
    return [
        *_stale_in(out, f"{root_name}_*{SCHEMA_SUFFIX}", written),
        *_stale_in(out, f"*{ROLES_SUFFIX}", recorded, REPLACED),
        *_stale_in(out, f"{WORKFLOWS_FOLDER}*{WORKFLOWS_SUFFIX}", recorded, REPLACED),
    ]


def _stage(staging: Path, files: Mapping[str, str]) -> None:
    for name, text in files.items():
        target = staging / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def _left_staging(out: Path) -> list[ReportLine]:
    """The staging folders a killed run left in ``out``: reported, never deleted (another run may own one)."""
    return [
        ReportLine(
            report_kind=ReportKind.STALE_FILE,
            element=folder.name,
            message="left by an interrupted run; delete it",
        )
        for folder in sorted(out.glob(f"{STAGING_PREFIX}*"))
        if folder.is_dir()
    ]


def _move(staging: Path, out: Path, report_name: str, move: Callable[[Path, Path], None]) -> None:
    """Move every staged file into ``out`` in path order, the report last.

    A folder in ``out`` may hold the consumer's other files, so files move one by one. An
    ``OSError`` is re-raised naming the target, as the real move names the staged source.
    """
    report = staging / report_name
    files = (file for file in staging.rglob("*") if file.is_file())
    for staged in sorted(files, key=lambda file: (file == report, file)):  # the report last
        target = out / staged.relative_to(staging)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            move(staged, target)
        except OSError as error:
            raise OSError(error.errno, error.strerror, str(target)) from error


def write(  # noqa: PLR0913 - the injected move (PD-3) and schema loader (PD-4) are the last inputs; the others are the run's
    schemas: Sequence[SchemaDefinition],
    report: Sequence[ReportLine],
    out: Path,
    root_name: str,
    files: Mapping[str, str] | None = None,
    move: Callable[[Path, Path], None] = os.replace,
    load_view: Callable[[Path], SchemaView] = load_schema,
) -> list[ReportLine]:
    """Write each schema as ``<out>/<name>.yaml`` and the report; return the report lines added.

    Args:
        schemas: The converted schemas; each is written under its ``name``.
        report: The conversion's report lines.
        out: The output folder, created if missing.
        root_name: The root module's name: the report is ``<root_name>.uml-report.txt`` and the
            files ``<root_name>_*.yaml`` this run did not write are reported, not deleted.
        files: The other files, a path relative to ``out`` to its text (PD-8); the files are moved
            one by one, so a folder in ``out`` keeps its other files.
        move: Moves one staged file to its target; injected so a test can fail a move.
        load_view: Opens the staged root schema for the start-up check of the workflows; it is
            called only when the root schema carries ``rp_workflows``.

    Returns:
        The lines this function added to the report (``stale-file``), already in the written file.

    Raises:
        StagedFileRefused: The loader refuses a staged file, or the library's start-up check
            (``Workflows.from_files`` over the staged root schema and roles) refuses the
            workflows; nothing was moved.
        OutputError: A disk or folder error anywhere; ``path`` is the file it named, else ``out``.
            The staging folder is removed; the old report is deleted before the moves and the
            new one moved last, so an interrupted write leaves no report in ``out``.

    The staging folder is made inside ``out`` (the same filesystem as the targets). A folder a
    killed run left there is reported as ``stale-file``, never deleted.
    """
    files = files or {}
    names = {f"{schema.name}{SCHEMA_SUFFIX}" for schema in schemas}
    report_name = f"{root_name}{REPORT_SUFFIX}"
    try:
        out.mkdir(parents=True, exist_ok=True)
        added = [*_stale_files(out, root_name, names), *_left_staging(out)]
        with tempfile.TemporaryDirectory(dir=out, prefix=STAGING_PREFIX) as folder:
            staging = Path(folder)
            for schema in schemas:
                (staging / f"{schema.name}{SCHEMA_SUFFIX}").write_text(
                    schema_text(schema), encoding="utf-8"
                )
            _stage(staging, files)
            if root := behaviour_root(schemas, root_name):
                check_behaviour(staging, out, root, load_view)
            (staging / report_name).write_text(report_text([*report, *added]), encoding="utf-8")
            (out / report_name).unlink(missing_ok=True)
            _move(staging, out, report_name, move)
    except OSError as error:
        named = Path(error.filename) if error.filename else out
        if named.parent == out and named.name.startswith(STAGING_PREFIX):
            named = out  # the staging folder could not be made: it does not exist (F-T1)
        raise OutputError(named, error.strerror or str(error)) from error
    return added
