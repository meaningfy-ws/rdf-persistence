"""Scenario 'a derived slot needs a write transformer' (generic-api-client-types D-8, T9)."""

import shutil
from pathlib import Path

import pytest

from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService
from tests.unit.api.write_transformer_scene import label_from_author

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A create or replace body asks only what the client sends",
    "a derived slot with no transformer",
)


@pytest.fixture(scope="module")
def derived_schema(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A copy of the toy library whose ``Book`` declares that its ``label`` is derived."""
    project = tmp_path_factory.mktemp("derived") / "library"  # a copy: the fixture is never edited
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = project / "books.yaml"
    text = books.read_text()
    marker = "      rp_path: books\n"
    assert marker in text, "the copy names the books' path"
    books.write_text(text.replace(marker, marker + "      rp_derived: label\n", 1))
    return project / "library.yaml"


@pytest.mark.parametrize(
    ("transformers", "refused"),
    [
        ({}, True),  # a derived slot, nothing derives it
        ({"Book": [label_from_author]}, False),  # a transformer derives it
    ],
)
def test_a_derived_slot_with_no_write_transformer_stops_the_start_up_naming_it(
    derived_schema: Path, transformers: dict, refused: bool
) -> None:
    if refused:
        with pytest.raises(ValueError, match="Book: no write transformer derives label"):
            ToyService(schema=derived_schema, write_transformers=transformers)
    else:
        ToyService(schema=derived_schema, write_transformers=transformers)
