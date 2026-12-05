"""The names only the served library reads live in ``served_structure`` (generator-boundary D-2, 1.4)."""

import ast
from pathlib import Path

import pytest

import rdf_persistence
from rdf_persistence.schema.services import schema_structure, served_structure
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.manifest import current_inputs

TOY = Path(__file__).resolve().parents[2] / "fixtures" / "library"
MOVED = ("iri_types", "aggregate_keys")


def test_the_facade_gives_the_functions_of_served_structure():  # TC-1.4-1
    for name in MOVED:
        assert getattr(rdf_persistence, name) is getattr(served_structure, name), name
        assert name in rdf_persistence.__all__, f"{name} is public"


def test_the_old_import_still_works_and_names_the_new_one():  # TC-1.4-2
    with pytest.warns(DeprecationWarning) as caught:
        function = schema_structure.iri_types
    assert function is served_structure.iri_types, "the same function"
    assert len(caught) == 1, "one warning"
    assert "from rdf_persistence import iri_types" in str(caught[0].message), "names the new import"
    assert caught[0].filename == __file__, "stacklevel points at the importer"


def test_another_moved_name_is_an_import_error():  # TC-1.4-3
    with pytest.raises(ImportError):
        exec("from rdf_persistence.schema.services.schema_structure import summary_slots", {})


def test_the_served_module_is_no_manifest_input():  # TC-1.4-4
    target = read_targets(TOY / "pyproject.toml")[0]
    names = {Path(entry.path).name for entry in current_inputs(target, TOY)}
    assert "served_structure.py" not in names, "the generator never reads it"
    assert "schema_structure.py" in names, "the control: a reading module is listed"


def test_the_structure_module_imports_the_served_one_only_inside_getattr():  # TC-1.4-5
    tree = ast.parse(Path(schema_structure.__file__).read_text())
    top = [
        node
        for node in tree.body
        if isinstance(node, ast.Import | ast.ImportFrom) and "served_structure" in ast.dump(node)
    ]
    assert top == [], "no top-level import of served_structure"
