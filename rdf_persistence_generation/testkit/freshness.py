"""Pytest plugin: stop the session when generated code is stale or was edited by hand (PD-26).

Enable it in the root conftest with ``pytest_plugins = ["rdf_persistence_generation.testkit.freshness"]``. It
reads the ``pyproject.toml`` files named by the ini option ``rp_generate_projects`` (one per line,
relative to the rootdir; default: the rootdir's own) and compares each target's manifest with the
files now. It imports neither the ``generate`` extra nor testcontainers.
"""

import json
import os
from pathlib import Path

import pytest

from rdf_persistence.schema.services.schema import PACKAGE, PACKAGE_DIR
from rdf_persistence_generation.config import (
    GENERATOR_DIR,
    GENERATOR_PACKAGE,
    PYPROJECT,
    read_targets,
)
from rdf_persistence_generation.exceptions import ConfigError
from rdf_persistence_generation.generated.rp_generation import GenerationTarget
from rdf_persistence_generation.manifest import (
    fix_hint,
    freshness_report,
    linkml_version,
    manifest_path,
    read_manifest,
    stale_targets,
)
from rdf_persistence_generation.problems import format_problem

PROJECTS_OPTION = "rp_generate_projects"
SNAPSHOT = Path(".pytest_cache") / "rp-freshness.json"  # plain json: works with -p no:cacheprovider


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addini(
        PROJECTS_OPTION,
        type="linelist",
        default=[],
        help="pyproject.toml files whose rp-generate output must be fresh (default: the rootdir's)",
    )


def _project_report(project: Path) -> tuple[list[str], list[GenerationTarget]]:
    """The report lines of ``project`` and its stale targets (none when its configuration is wrong)."""
    try:
        stale = stale_targets(read_targets(project), project.parent)
    except ConfigError as error:
        return [str(error)], []
    lines = [format_problem(problem) for problem in freshness_report(stale)]
    return lines, [target for target, _ in stale]


def _stat_key(path: Path) -> list[int]:
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns]


def _recorded_file(recorded: str, base: Path) -> Path:
    """The file a manifest path names: under its package's folder, else from ``base`` (see ``recorded_path``)."""
    for package, folder in ((PACKAGE, PACKAGE_DIR), (GENERATOR_PACKAGE, GENERATOR_DIR)):
        if recorded.startswith(f"{package}/"):
            return folder / recorded.removeprefix(f"{package}/")
    return base / recorded


def _snapshot(rootpath: Path, projects: list[str]) -> dict[str, object] | None:
    """What the check reads, as stat data only (nothing hashed, no schema loaded); ``None`` when any of it is unreadable (PD-5)."""
    files: dict[str, list[int]] = {}
    folders: dict[str, int] = {}
    try:
        for project in projects:
            pyproject = rootpath / project
            base = pyproject.parent
            files[str(pyproject)] = _stat_key(pyproject)
            for target in read_targets(pyproject):
                files[str(manifest_path(target, base))] = _stat_key(manifest_path(target, base))
                recorded = read_manifest(target, base)
                if recorded is None:
                    return None
                for entry in recorded.outputs or []:
                    file = _recorded_file(entry.path, base)
                    files[str(file)] = _stat_key(file)
                for entry in recorded.inputs or []:
                    file = _recorded_file(entry.path, base)
                    files[str(file)] = _stat_key(file)
                    folders[str(file.parent)] = file.parent.stat().st_mtime_ns
    except (OSError, ConfigError):
        return None
    return {"linkml": linkml_version(), "files": files, "folders": folders}


def _stored_snapshot(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _store_snapshot(path: Path, snapshot: dict[str, object]) -> None:
    """Write through a temp file and ``os.replace``; a folder that cannot be written only costs the shortcut."""
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        path.parent.mkdir(exist_ok=True)
        temporary.write_text(json.dumps(snapshot), encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)


def pytest_sessionstart(session: pytest.Session) -> None:
    config = session.config
    if hasattr(config, "workerinput"):
        return  # an xdist worker: the controller checked before starting it (test-lanes PD-7)
    projects = config.getini(PROJECTS_OPTION) or [PYPROJECT]
    snapshot_file = config.rootpath / SNAPSHOT
    snapshot = _snapshot(
        config.rootpath, projects
    )  # taken before the check, so a change during it is seen next time
    if snapshot is not None and json.loads(json.dumps(snapshot)) == _stored_snapshot(snapshot_file):
        return  # nothing the check reads changed since its last clean run (DEC-7)
    lines: list[str] = []
    stale: list[GenerationTarget] = []
    for project in projects:
        project_lines, project_stale = _project_report(config.rootpath / project)
        lines += [f"{project}: {line}" for line in project_lines]
        stale += project_stale
    if lines:
        hint = [fix_hint(stale)] if stale else []  # a configuration error gets none (PD-6)
        pytest.exit("\n".join(["generated code is not fresh:", *lines, *hint]), returncode=1)
    if snapshot is not None:
        _store_snapshot(snapshot_file, snapshot)
