"""The module of the names only the served library reads is no input of the generator (generator-boundary D-2, 1.4)."""

from pathlib import Path

import pytest

from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.manifest import current_inputs

pytestmark = pytest.mark.spec(
    "rp-generation",
    "The manifest records the library's reading interface",
    "a library-only schema helper changes",
)

TOY = Path(__file__).resolve().parents[2] / "fixtures" / "library"


def test_the_served_module_is_no_manifest_input():  # TC-1.4-4
    target = read_targets(TOY / "pyproject.toml")[0]
    names = {Path(entry.path).name for entry in current_inputs(target, TOY)}
    assert "served_structure.py" not in names, "the generator never reads it"
    assert "schema_structure.py" in names, "the control: a reading module is listed"
