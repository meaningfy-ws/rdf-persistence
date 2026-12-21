"""T17: one rule for the most specific class, over the toy view and two inline schemas."""

from pathlib import Path
from typing import Literal

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.specificity import (
    family_root,
    most_specific,
    served_elsewhere,
)
from tests.toy import TOY_SCHEMA

pytestmark = pytest.mark.spec(
    "rp-service-api", "The router serves the collections that hold an aggregate"
)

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
  AggregateRoot:
    mixin: true
  RootB:
    mixins: [AggregateRoot]
    annotations: {rp_path: bs}
  RootA:
    mixins: [AggregateRoot]
    annotations: {rp_path: as}
  Both:
    is_a: RootB
    mixins: [RootA]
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


@pytest.mark.spec("rp-discussion", "A declared extension of the comment adds the consumer's slots")
def test_a_declared_extension_is_the_leaf_of_its_toolkit_class(toy: SchemaView) -> None:  # TC-3.4-2
    assert most_specific(toy, ["Comment", "ReviewComment"]) == "ReviewComment", "the extension wins"
    assert most_specific(toy, ["ReviewComment", "Comment"]) == "ReviewComment", "whatever the order"


@pytest.mark.spec(none="design decision D-8")
@pytest.mark.parametrize(
    ("unrelated", "expected"),
    [("first", "BookCollection"), ("none", None)],
    ids=["first-by-name-by-default", "none-in-the-strict-mode"],
)
def test_two_unrelated_types_answer_by_the_unrelated_mode(
    toy: SchemaView, unrelated: Literal["first", "none"], expected: str | None
) -> None:
    assert most_specific(toy, ["Shelf", "BookCollection"], unrelated=unrelated) == expected, (
        f"unrelated={unrelated}"
    )


@pytest.mark.spec("rp-service-api", "A referrer says where to read it")
@pytest.mark.parametrize(
    ("schema", "name", "expected"),
    [
        ("toy", "SpecialShelf", "Shelf"),
        ("toy", "StudyShelf", "StudyShelf"),
        ("toy", "Shelf", "Shelf"),
        ("toy", "Chapter", None),
        ("inline", "Both", "RootA"),
    ],
    ids=[
        "no-path-takes-ancestor-root",
        "own-path",
        "root-itself",
        "part-class",
        "unrelated-roots-first-by-name",
    ],
)
def test_family_root_of_the_toy(
    request: pytest.FixtureRequest, schema: str, name: str, expected: str | None
) -> None:
    root = family_root(request.getfixturevalue(schema), name)
    assert (root.name if root else None) == expected, f"served root of {name}"


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a subclass with a path of its own created through its parent's path",
)
@pytest.mark.parametrize(
    ("route", "types", "expected"),
    [
        ("Shelf", ["StudyShelf"], "study-shelves"),
        ("Shelf", ["Shelf"], None),
        ("Shelf", ["SpecialShelf"], None),
        ("Shelf", ["SpecialShelf", "StudyShelf"], "study-shelves"),
        ("StudyShelf", ["StudyShelf"], None),
    ],
    ids=[
        "served-descendant",
        "the-routes-own-class",
        "descendant-with-no-path",
        "two-root-types-one-served-elsewhere",
        "own-route-of-the-descendant",
    ],
)
def test_served_elsewhere_names_the_path_of_a_root_type_the_route_does_not_serve(
    toy: SchemaView, route: str, types: list[str], expected: str | None
) -> None:
    assert served_elsewhere(toy, toy.get_class(route), types) == expected, (
        f"{types} through the route of {route}"
    )
