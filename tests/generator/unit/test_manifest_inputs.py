"""The manifest's inputs follow the reading interface (generator-boundary, D-4, DEC-2)."""

from pathlib import Path

import pytest

from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.manifest import current_inputs, manifest_path, stale_targets

from .golden import TOY, TOY_TARGET, make_project

pytestmark = pytest.mark.spec(
    "rp-generation", "The manifest records the library's reading interface"
)

VOCABULARY = "rdf_persistence/schema/services/vocabulary.py"
READING_FILES = (
    VOCABULARY,
    "rdf_persistence/core/services/artifacts.py",
    "rdf_persistence/core/domain/sparql.py",
    "rdf_persistence/iris/domain/layout.py",
    "rdf_persistence/persistence/services/list_parameters.py",
)


def _paths() -> set[str]:
    return {entry.path for entry in current_inputs(TOY_TARGET, TOY)}


def test_the_reading_interface_modules_are_inputs() -> None:
    """TC-1.2-1."""
    missing = sorted(set(READING_FILES) - _paths())
    assert not missing, f"reading-interface modules missing from the inputs: {missing}"


def test_the_schema_readers_and_generator_stay_inputs_and_other_library_code_is_not() -> None:
    """TC-1.2-2."""
    paths = _paths()
    for kept in (
        "rdf_persistence/schema/services/schema.py",
        "rdf_persistence/schema/services/schema_structure.py",
        "rdf_persistence_generation/manifest.py",
    ):
        assert kept in paths, f"{kept} is no longer an input"
    stray = sorted(p for p in paths if p.endswith(".py") and ("/api/" in p or "/access/" in p))
    assert not stray, f"library code outside the interface is an input: {stray}"


@pytest.mark.spec(
    "rp-generation",
    "The manifest records the library's reading interface",
    "a module of the interface changes",
)
def test_a_changed_reading_interface_hash_makes_the_target_stale(tmp_path: Path) -> None:
    """TC-1.2-3."""
    project = make_project(tmp_path / "toy") / "pyproject.toml"
    targets = read_targets(project)
    manifest = manifest_path(targets[0], project.parent)
    text = manifest.read_text(encoding="utf-8")
    recorded = next(
        e.sha256 for e in current_inputs(targets[0], project.parent) if e.path == VOCABULARY
    )
    manifest.write_text(text.replace(recorded, "0" * 64), encoding="utf-8")

    messages = [
        p.message for _, problems in stale_targets(targets, project.parent) for p in problems
    ]

    assert any(VOCABULARY in m for m in messages), f"vocabulary.py not named as stale: {messages}"
