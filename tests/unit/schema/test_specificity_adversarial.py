"""``most_specific`` over hostile families of one IRI: a declared extension, a third class, an unrelated class, two extensions.

Each row is tried in every order of its candidates: the answer never depends on the order given.
"""

from itertools import permutations
from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.specificity import most_specific

pytestmark = pytest.mark.spec(
    "rp-discussion",
    "A declared extension of the comment adds the consumer's slots",
    "a severity on a comment",
)

SCHEMA = """
id: https://example.org/ns/spec
name: spec
prefixes:
  ex: https://example.org/ns/spec#
default_prefix: ex
classes:
  Comment:
    class_uri: ex:Same
  Ext:
    is_a: Comment
    class_uri: ex:Same
    annotations: {rp_extends: Comment}
  Child:
    is_a: Comment
    class_uri: ex:Child
  ExtChild:
    is_a: Ext
    class_uri: ex:ExtChild
  Third:
    is_a: Ext
    class_uri: ex:Same
  Stranger:
    class_uri: ex:Same
  Zed:
    is_a: Comment
    class_uri: ex:Same
    annotations: {rp_extends: Comment}
  Ext2:
    is_a: Ext
    class_uri: ex:Same
    annotations: {rp_extends: Ext}
  Plain:
    class_uri: ex:Plain
  PlainChild:
    is_a: Plain
    class_uri: ex:PlainChild
"""


@pytest.fixture(scope="module")
def view(tmp_path_factory: pytest.TempPathFactory) -> SchemaView:
    path: Path = tmp_path_factory.mktemp("spec") / "spec.yaml"
    path.write_text(SCHEMA)
    return SchemaView(str(path))


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        pytest.param(["Comment"], "Comment", id="one"),
        pytest.param(["Comment", "Comment"], "Comment", id="a-name-twice"),
        pytest.param(["Comment", "Ext"], "Ext", id="the-pair"),
        pytest.param(["Comment", "Ext", "Child"], "Child", id="a-sibling-on-its-own-iri-wins"),
        pytest.param(
            ["Comment", "Ext", "ExtChild"], "ExtChild", id="a-descendant-of-the-extension"
        ),
        pytest.param(
            ["Comment", "Ext", "Child", "ExtChild"], "Child", id="two-leaves-first-by-name"
        ),
        pytest.param(["Plain", "PlainChild"], "PlainChild", id="no-extension-at-all"),
        pytest.param(["Comment", "Child"], "Child", id="no-extension-among-them"),
        pytest.param(["Comment", "Ext", "Third"], None, id="a-third-class-on-the-iri"),
        pytest.param(["Comment", "Ext", "Stranger"], None, id="an-unrelated-class-on-the-iri"),
        pytest.param(["Ext", "Stranger"], None, id="an-unrelated-class-and-the-extension"),
        pytest.param(["Comment", "Ext", "Zed"], None, id="two-extensions-of-the-comment"),
        pytest.param(["Comment", "Ext", "Ext2"], None, id="an-extension-of-an-extension"),
    ],
)
def test_the_answer_is_the_same_in_every_order(
    view: SchemaView, names: list[str], expected: str | None
) -> None:
    answers = {most_specific(view, order) for order in permutations(names)}
    assert answers == {expected}, f"most specific of {names}, in every order"


@pytest.mark.parametrize("names", [["Comment", "Ext", "Child"], ["Comment", "Ext", "Stranger"]])
def test_the_strict_mode_refuses_what_it_cannot_order(view: SchemaView, names: list[str]) -> None:
    answers = {most_specific(view, order, unrelated="none") for order in permutations(names)}
    assert answers == {None}, "no single leaf, none answered"
