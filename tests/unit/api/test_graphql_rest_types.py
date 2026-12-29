"""The GraphQL types of what REST answers, built from REST's models (graphql-rest-coverage D-10)."""

from datetime import date, datetime
from typing import Any, cast

import pytest
from graphql import (
    GraphQLArgument,
    GraphQLField,
    GraphQLInputObjectType,
    GraphQLInt,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLSchema,
    graphql_sync,
    validate_schema,
)
from pydantic import Field

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    AssignmentPage,
    CollectionPage,
    CommentRequest,
    HistoryPage,
    LookupPage,
    MemberPage,
    ReferrerPage,
    SearchPage,
    ThreadPage,
    TransitionPage,
)
from rdf_persistence.api.entrypoints.graphql_names import Names
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.discussion.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    Motivation,
    TextPositionSelector,
    TextQuoteSelector,
)
from tests.fixtures.library.domain.generated.library import ReviewComment, Severity
from tests.unit.api.graphql_kit import named_kit

pytestmark = pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL reads what hangs on an aggregate",
    "the same lists as the HTTP API",
)
sent_as_rest = pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL writes comments and assignments",
    "a comment is the HTTP API's comment",
)

BOOK = "https://example.org/books/1"
COMMENT: dict[str, Any] = {
    "id": "https://example.org/comments/1",
    "has_target": BOOK,
    "body_value": "Cite this",
    "motivated_by": Motivation.COMMENTING,
}


class Nested(RpModel):
    text: str


class EveryRow(RpModel):
    """A field per row of D-10's table, and one that no row fits."""

    text: str
    enum: Motivation
    day: date
    time: datetime
    number: int
    flag: bool
    many: list[str]
    nested: Nested
    several: list[Nested]
    anything: Any
    any_list: list[Any]
    union: TextQuoteSelector | TextPositionSelector
    unfit: dict[str, str]
    optional: str | None = None
    optional_many: list[int] | None = None
    renamed: str = Field(alias="shownAs")


ROWS = {
    "text": "String!",
    "enum": "String!",
    "day": "String!",
    "time": "String!",
    "number": "Int!",
    "flag": "Boolean!",
    "many": "[String!]!",
    "nested": "RpNested!",
    "several": "[RpNested!]!",
    "anything": "RpJson!",
    "any_list": "[RpJson!]!",
    "union": "RpJson!",
    "unfit": "RpJson!",
    "optional": "String",
    "optional_many": "[Int!]",
    "shownAs": "String!",
}


def shown(of: GraphQLObjectType | GraphQLInputObjectType) -> dict[str, str]:
    return {name: str(field.type) for name, field in of.fields.items()}


def test_each_row_of_the_table_gives_its_type() -> None:
    assert shown(RestTypes(Names()).object_of(EveryRow)) == ROWS, "as an answer"


@sent_as_rest
def test_each_row_of_the_table_gives_its_input() -> None:
    nested = {key: kind.replace("RpNested", "RpNestedInput") for key, kind in ROWS.items()}
    assert shown(RestTypes(Names()).input_of(EveryRow)) == nested, "as an input"


def test_a_type_takes_fields_in_place_of_its_own_and_beside_them() -> None:
    types = RestTypes(Names())
    given = {"text": GraphQLField(GraphQLInt), "beside": GraphQLField(GraphQLInt)}
    nested = types.object_of(Nested, given)
    assert shown(nested) == {"text": "Int", "beside": "Int"}, "one replaced, one added"
    assert types.object_of(EveryRow).fields["several"].type.of_type.of_type.of_type is nested, (
        "a model that holds it has the same type"
    )
    with pytest.raises(ValueError, match="'RpNested'"):
        types.object_of(Nested, given)


def test_a_model_given_a_type_answers_that_type() -> None:
    given = GraphQLObjectType("RpGiven", {"text": GraphQLField(GraphQLInt)})
    types = RestTypes(Names(), {Nested: given})
    assert types.object_of(Nested) is given, "not a second type of the model"


@pytest.mark.parametrize(
    ("model", "beside"),
    [
        (TransitionPage, set()),
        (AssignmentPage, set()),
        (HistoryPage, set()),
        (ReferrerPage, set()),
        (CollectionPage, set()),
        (MemberPage, set()),
        (ThreadPage, set()),
        (AssignablePage, set()),
        (LookupPage, set()),
        (SearchPage, set()),
        (Comment, {"fields"}),
    ],
)
def test_a_type_has_every_key_of_its_model(model: type[RpModel], beside: set[str]) -> None:
    made = RestTypes(Names()).object_of(model)
    form = model.model_json_schema(mode="serialization")
    needed = {key for key, kind in shown(made).items() if kind.endswith("!")}
    assert made.name == f"Rp{model.__name__}", "named as the model"
    assert set(made.fields) == set(form["properties"]) | beside, "the keys of REST's JSON"
    assert needed == set(form["required"]), "non-null as the model requires"


@pytest.mark.spec(
    "rp-graphql-surface", "The model can state a GraphQL name", "a clash stops the start-up"
)
@pytest.mark.parametrize("name", ["RpComment", "RpJson"])
def test_a_class_named_as_a_type_of_the_toolkit_stops_the_build(name: str) -> None:
    kit = named_kit(f"classes: {{{name}: {{}}}}")
    names = Types(kit.view, kit.documents.aggregates.values()).names
    with pytest.raises(ValueError, match=f"'{name}', the name of the class {name}"):
        RestTypes(names).object_of(Comment)


@pytest.mark.parametrize(
    ("comment", "fields"),
    [
        (ReviewComment(**COMMENT, severity=Severity.MAJOR), {"severity": "major"}),
        (Comment(**COMMENT), None),
    ],
    ids=["an extension", "a plain comment"],
)
def test_a_comment_answers_its_own_slots_under_fields(
    comment: Comment, fields: dict[str, str] | None
) -> None:
    made = RestTypes(Names()).object_of(Comment)
    schema = GraphQLSchema(GraphQLObjectType("Query", {"comment": GraphQLField(made)}))
    dumped = comment.model_dump(mode="json", exclude_none=True)
    result = graphql_sync(schema, "{ comment { body_value fields } }", {"comment": dumped})
    expected = {"comment": {"body_value": "Cite this", "fields": fields}}
    assert result.data == expected, result.errors


@sent_as_rest
def test_a_comment_sent_is_the_body_rest_takes() -> None:
    """In one schema with the type it answers, since ``Anchor`` is nested in both."""
    types = RestTypes(Names())
    got: list[Any] = []
    field = GraphQLField(
        types.object_of(Comment),
        args={"input": GraphQLArgument(GraphQLNonNull(types.input_of(CommentRequest)))},
        resolve=lambda *_, **arguments: got.append(arguments["input"]),
    )
    schema = GraphQLSchema(GraphQLObjectType("Query", {"f": field}))
    assert not validate_schema(schema), "the object and the input of one model stand together"
    body = {
        "body_value": "Cite this",
        "anchor": {
            "has_source": BOOK,
            "has_selector": {"type": "TextQuoteSelector", "exact_text": "Cite"},
        },
        "fields": {"severity": "major"},
    }
    query = "query($v: RpCommentRequest!) { f(input: $v) { id } }"
    result = graphql_sync(schema, query, variable_values={"v": body})
    assert (result.errors, got) == (None, [body]), "keyed as REST's body"
    anchor = cast(Anchor, CommentRequest(**got[0]).anchor)
    assert isinstance(anchor.has_selector, TextQuoteSelector), "which REST's model reads"
