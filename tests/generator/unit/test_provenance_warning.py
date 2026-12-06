"""The warning for an application schema with aggregate roots that does not import ``rp_provenance`` (#781, D-19)."""

from pathlib import Path

import pytest

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.provenance import provenance_warnings
from rdf_persistence_generation.problems import format_problem

pytestmark = pytest.mark.spec("rp-generation", confidence="medium")

FIXTURES = Path(__file__).parents[1] / "fixtures"
WITHOUT = FIXTURES / "dependence" / "ok_chain.yaml"  # aggregate roots, no rp_provenance
# books.yaml reaches rp_provenance through rp_workflow
WITH = Path(__file__).parents[2] / "fixtures" / "library" / "books.yaml"


def _warnings(path: Path) -> list[str]:
    return [format_problem(p) for p in provenance_warnings(load_schema(path), path.parent)]


def test_a_schema_with_roots_and_no_provenance_import_is_warned_about() -> None:
    found = [w for w in _warnings(WITHOUT) if "rp_provenance" in w]
    assert len(found) == 1, f"one warning, naming the import to add: {found}"
    assert "rdf_persistence/model/rp_provenance" in found[0], f"the import is named: {found}"
    assert "activity" in found[0], f"and the reason: {found}"


def test_a_schema_that_reaches_provenance_is_not_warned_about() -> None:
    assert not [w for w in _warnings(WITH) if "rp_provenance" in w], "the import is there"
