"""``comment_class`` and ``with_fields``: the class a comment is built as and the values it takes (model-extension D-9, TC-3.4-5, -6)."""

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence import generated_models
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment, Motivation
from rdf_persistence.collaboration.services.comment_fields import comment_class, with_fields
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.library import ReviewComment, Severity
from tests.toy import MODULES, TOY_SCHEMA

pytestmark = pytest.mark.spec(
    "rp-discussion",
    "A declared extension of the comment adds the consumer's slots",
    "a toolkit field sent as an extension value",
)

MODELS = generated_models(*MODULES)
SLOTS = {
    "id": "urn:c",
    "has_target": "urn:t",
    "body_value": "x",
    "motivated_by": Motivation.COMMENTING,
}


@pytest.fixture
def view() -> SchemaView:
    return load_schema(TOY_SCHEMA)


@pytest.fixture
def unextended(view: SchemaView) -> SchemaView:
    """The toy with ``ReviewComment``'s declaration removed."""
    del view.schema.classes["ReviewComment"].annotations["rp_extends"]
    view.set_modified()
    return view


def test_the_class_is_the_declared_extension_else_comment(
    view: SchemaView, unextended: SchemaView
) -> None:
    assert comment_class(unextended, MODELS) is Comment, "no declaration, no extension"
    assert comment_class(load_schema(TOY_SCHEMA), MODELS) is ReviewComment, "declared"


def test_a_value_of_the_extension_is_built(view: SchemaView) -> None:
    built = with_fields(ReviewComment, {"severity": "major"}, **SLOTS)
    assert built == ReviewComment(severity=Severity.MAJOR, **SLOTS), "the extension, with the value"


@pytest.mark.parametrize(
    ("fields", "named"),
    [({"body_value": "y"}, "body_value"), ({"nope": 1}, "nope")],
    ids=["toolkit-slot", "unknown-key"],
)
def test_a_key_that_is_not_an_own_slot_is_refused_by_name(
    fields: dict, named: str
) -> None:  # TC-3.4-5
    with pytest.raises(InvalidBody, match=named):
        with_fields(ReviewComment, fields, **SLOTS)


def test_a_bad_value_is_refused_with_its_location() -> None:  # TC-3.4-5
    with pytest.raises(InvalidBody, match=r"fields\.severity"):
        with_fields(ReviewComment, {"severity": "bogus"}, **SLOTS)


def test_fields_without_an_extension_are_refused() -> None:  # TC-3.4-6
    with pytest.raises(InvalidBody, match="the schema declares no extension of Comment"):
        with_fields(Comment, {"severity": "major"}, **SLOTS)


@pytest.mark.parametrize("fields", [None, {}], ids=["none", "empty"])
def test_no_fields_build_the_plain_class(fields: dict | None) -> None:
    assert with_fields(Comment, fields, **SLOTS) == Comment(**SLOTS), "nothing to refuse"
