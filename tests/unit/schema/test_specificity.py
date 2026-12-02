"""T17: one rule for the most specific class, over the toy view and two inline schemas."""

from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.specificity import most_specific, served_root
from tests.toy import TOY_SCHEMA

# A class that takes a served class as a mixin is in its family; two classes may share a class_uri.
INLINE = """
id: https://example.org/ns/specificity
name: specificity
prefixes:
  ex: https://example.org/ns/specificity#
default_prefix: ex
classes:
  Base:
    mixin: true
  Taker:
    mixins: [Base]
  A:
    class_uri: ex:Same
  B:
    is_a: A
    class_uri: ex:Same
"""


@pytest.fixture(scope="module")
def toy() -> SchemaView:
    return load_schema(TOY_SCHEMA)


@pytest.fixture
def inline(tmp_path: Path) -> SchemaView:
    (tmp_path / "specificity.yaml").write_text(INLINE)
    return SchemaView(str(tmp_path / "specificity.yaml"))


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["Shelf", "SpecialShelf"], "SpecialShelf"),
        (["Shelf", "StudyShelf"], "StudyShelf"),
        (["Shelf", "BookCollection"], "BookCollection"),
        ([], None),
    ],
    ids=["descendant-no-path", "descendant-with-path", "unrelated-first-by-name", "none"],
)
def test_most_specific_of_the_toy(toy: SchemaView, names: list[str], expected: str | None) -> None:
    assert most_specific(toy, names) == expected, f"most specific of {names}"


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["Base", "Taker"], "Taker"),
        (["A", "B"], None),
    ],
    ids=["mixin-descendant-counted", "shared-class-uri-has-no-leaf"],
)
def test_most_specific_inline(inline: SchemaView, names: list[str], expected: str | None) -> None:
    assert most_specific(inline, names) == expected, f"most specific of {names}"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("SpecialShelf", "Shelf"),
        ("StudyShelf", "StudyShelf"),
        ("Shelf", "Shelf"),
        ("Chapter", None),
    ],
    ids=["no-path-takes-ancestor-root", "own-path", "root-itself", "part-class"],
)
def test_served_root_of_the_toy(toy: SchemaView, name: str, expected: str | None) -> None:
    root = served_root(toy, name)
    assert (root.name if root else None) == expected, f"served root of {name}"
