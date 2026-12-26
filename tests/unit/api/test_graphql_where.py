"""The input types of a page's conditions and order (graphql-read-write D-4)."""

import pytest
from graphql import (
    FieldNode,
    GraphQLEnumType,
    GraphQLInputObjectType,
    GraphQLSchema,
    OperationDefinitionNode,
    get_argument_values,
    get_named_type,
    parse,
    validate,
)

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.graphql_where import pairs_of
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.list_request import sort_keys
from rdf_persistence.schema.services.schema_families import listable_slots
from tests.toy_service import ToyService
from tests.unit.api.graphql_kit import named_kit

SERVES = "A read-only GraphQL endpoint serves the schema's aggregates"
pytestmark = pytest.mark.spec("rp-graphql-surface", SERVES)

STATED = "{annotations: {rp_graphql_name: edition}}"


@pytest.fixture(scope="module")
def kit() -> ServiceKit:
    return ToyService().kit


@pytest.fixture(scope="module")
def schema(kit: ServiceKit) -> GraphQLSchema:
    return build_schema(kit)


def input_type(schema: GraphQLSchema, name: str) -> GraphQLInputObjectType:
    found = schema.get_type(name)
    assert isinstance(found, GraphQLInputObjectType), f"{name}: {found!r}"
    return found


def operators(schema: GraphQLSchema, where: str, field: str) -> dict[str, str]:
    """The operators a condition on ``field`` of the type ``where`` takes, each with its type."""
    condition = get_named_type(input_type(schema, where).fields[field].type)
    return {name: str(f.type) for name, f in input_type(schema, condition.name).fields.items()}


@pytest.mark.parametrize(
    ("where", "field", "expected"),
    [
        ("BookWhere", "isbn", {"in": "[String!]", "contains": "[String!]", "absent": "Boolean"}),
        ("ScanWhere", "byte_size", {"in": "[BigInt!]", "absent": "Boolean"}),
        ("BookWhere", "genre", {"in": "[String!]", "absent": "Boolean"}),
        ("ShelfWhere", "nests", {"in": "[Boolean!]", "absent": "Boolean"}),
        ("BookWhere", "titles", {"absent": "Boolean"}),
        (
            "BookWhere",
            "written_by",
            {"in": "[ID!]", "absent": "Boolean", "where": "AuthorPathWhere"},
        ),
        ("BookPathWhere", "isbn", {"in": "[String!]", "contains": "[String!]"}),
        ("BookPathWhere", "written_by", {"in": "[ID!]", "where": "AuthorPathWhere"}),
        ("BookPathWhere", "sequel_of", {"in": "[ID!]", "where": "BookPathWhere"}),
    ],
)
def test_a_condition_takes_the_operators_of_its_slot(
    schema: GraphQLSchema, where: str, field: str, expected: dict[str, str]
) -> None:
    assert operators(schema, where, field) == expected, f"{where}.{field}"


def test_a_path_has_the_target_s_own_slots(kit: ServiceKit, schema: GraphQLSchema) -> None:
    own = set(listable_slots(kit.view, kit.view.get_class("Shelf")))
    assert set(input_type(schema, "ShelfPathWhere").fields) == own
    assert "theme" in input_type(schema, "MagazineWhere").fields, "a listing takes its family's"
    assert "titles" not in input_type(schema, "BookPathWhere").fields, "a path takes no absent"


def test_a_slot_the_query_string_cannot_reach_has_no_condition() -> None:
    schema = build_schema(named_kit("classes: {Thing: {attributes: {q: {}, sort: {}, kept: {}}}}"))
    assert set(input_type(schema, "ThingWhere").fields) == {"kept"}


def test_a_class_with_no_condition_has_no_where() -> None:
    schema = build_schema(named_kit("classes: {Thing: {}}"))
    assert "ThingWhere" not in schema.type_map, "GraphQL has no empty input type"
    assert "ThingOrder" in schema.type_map


def test_a_condition_and_an_order_keep_the_listing_s_name_of_a_slot() -> None:
    schema = build_schema(named_kit(f"classes: {{Thing: {{attributes: {{version: {STATED}}}}}}}"))
    assert {f: i.out_name for f, i in input_type(schema, "ThingWhere").fields.items()} == {
        "edition": "version"
    }
    order = schema.get_type("ThingOrder")
    assert isinstance(order, GraphQLEnumType)
    assert order.values["edition_desc"].value == "-version"


def test_an_order_has_two_values_for_each_name_a_listing_sorts_by(
    kit: ServiceKit, schema: GraphQLSchema
) -> None:
    order = schema.get_type("BookOrder")
    assert isinstance(order, GraphQLEnumType)
    keys = sort_keys(kit.view, kit.view.get_class("Book"))
    assert {name: value.value for name, value in order.values.items()} == {
        f"{key.removeprefix('-')}_{'desc' if key.startswith('-') else 'asc'}": key for key in keys
    }
    assert order.values["label_desc"].value == "-label", "what REST's sort takes"


def pairs(schema: GraphQLSchema, field: str, arguments: str) -> list[tuple[str, str]]:
    """What a page's ``arguments``, as a client writes them, ask of REST's listing."""
    document = parse(f"{{ {field}({arguments}) {{ total }} }}")
    assert validate(schema, document) == [], arguments
    operation = document.definitions[0]
    assert isinstance(operation, OperationDefinitionNode)
    node = operation.selection_set.selections[0]
    assert isinstance(node, FieldNode)
    assert schema.query_type is not None
    return pairs_of(get_argument_values(schema.query_type.fields[field], node))


@pytest.mark.parametrize(
    ("field", "arguments", "expected"),
    [
        ("bookPage", 'where: {isbn: {in: ["1", "2"]}}', [("isbn", "1"), ("isbn", "2")]),
        ("bookPage", 'where: {isbn: {in: "1"}}', [("isbn", "1")]),
        ("bookPage", 'where: {isbn: {contains: ["a", "b"]}}', [("isbn~", "a"), ("isbn~", "b")]),
        ("bookPage", "where: {isbn: {absent: true}}", [("absent", "isbn")]),
        ("bookPage", "where: {titles: {absent: true}}", [("absent", "titles")]),
        ("bookPage", 'where: {written_by: {in: "lib:a"}}', [("written_by", "lib:a")]),
        (
            "bookPage",
            'where: {written_by: {where: {label: {in: "Ada", contains: "d"}}}}',
            [("written_by.label", "Ada"), ("written_by.label~", "d")],
        ),
        (
            "bookPage",
            'where: {sequel_of: {where: {sequel_of: {where: {written_by: {where: {label: {in: "A"}}}}}}}}',
            [("sequel_of.sequel_of.written_by.label", "A")],
        ),
        (
            "scanPage",
            "where: {byte_size: {in: [7, 3000000000]}}",
            [("byte_size", "7"), ("byte_size", "3000000000")],
        ),
        (
            "shelfPage",
            "where: {nests: {in: [true, false]}}",
            [("nests", "true"), ("nests", "false")],
        ),
        ("bookPage", 'ids: ["lib:a", "lib:b"]', [("id", "lib:a"), ("id", "lib:b")]),
        (
            "bookPage",
            'held_by: "lib:s", not_held_by: "lib:t", deep: false',
            [("held_by", "lib:s"), ("not_held_by", "lib:t"), ("deep", "false")],
        ),
        (
            "bookPage",
            'q: "dune", q_in: ["label", "isbn"]',
            [("q", "dune"), ("q_in", "label"), ("q_in", "isbn")],
        ),
        ("bookPage", "orderBy: label_desc", [("sort", "-label")]),
        ("bookPage", "orderBy: label_asc", [("sort", "label")]),
        (
            "bookPage",
            'limit: 2, offset: 0, cursor: "c"',
            [("limit", "2"), ("offset", "0"), ("cursor", "c")],
        ),
        ("bookPage", "where: null, ids: null, orderBy: null, offset: null, deep: null", []),
        ("bookPage", "where: {isbn: null, genre: {in: null, absent: null}, titles: {}}", []),
    ],
)
def test_arguments_are_the_pairs_of_rest_s_query_string(
    schema: GraphQLSchema, field: str, arguments: str, expected: list[tuple[str, str]]
) -> None:
    assert sorted(pairs(schema, field, arguments)) == sorted(expected)


@pytest.mark.spec("rp-graphql-surface", SERVES, "an empty list of values")
@pytest.mark.parametrize(
    ("arguments", "named"),
    [
        ("where: {isbn: {in: []}}", "isbn"),
        ("where: {isbn: {contains: []}}", "isbn"),
        ("where: {written_by: {where: {label: {in: []}}}}", "written_by.label"),
        ("ids: []", "id"),
        ("q_in: []", "q_in"),
    ],
)
def test_an_empty_list_is_refused_not_dropped(
    schema: GraphQLSchema, arguments: str, named: str
) -> None:
    with pytest.raises(BadQuery, match=f"^{named} takes at least one value"):
        pairs(schema, "bookPage", arguments)


def test_absent_false_is_refused(schema: GraphQLSchema) -> None:
    with pytest.raises(BadQuery, match="^absent on isbn is true or not given"):
        pairs(schema, "bookPage", "where: {isbn: {absent: false}}")


@pytest.mark.spec(
    "rp-graphql-surface", "The model can state a GraphQL name", "a clash stops the start-up"
)
@pytest.mark.parametrize("served", [["Career", "CareerPath"], ["CareerPath", "Career"]])
def test_a_page_and_a_path_that_would_share_a_type_stop_the_build(served: list[str]) -> None:
    career = "Career: {is_a: AggregateRoot, attributes: {next: {range: Career}}}"
    path = "CareerPath: {is_a: AggregateRoot, attributes: {of: {range: Career}}}"
    kit = named_kit(f"classes: {{AggregateRoot: {{}}, {career}, {path}}}")
    kit.documents.aggregates = {name: kit.view.get_class(name) for name in served}
    with pytest.raises(ValueError, match="'CareerPathWhere', the name of"):
        build_schema(kit)


@pytest.mark.spec(
    "rp-graphql-surface", "The model can state a GraphQL name", "a clash stops the start-up"
)
@pytest.mark.parametrize("name", ["BookWhere", "BookOrder", "RpTextCondition"])
def test_a_class_named_like_an_input_type_stops_the_build(name: str) -> None:
    with pytest.raises(ValueError, match="set `rp_graphql_name` on it") as refused:
        build_schema(named_kit(f"classes: {{Book: {{attributes: {{x: {{}}}}}}, {name}: {{}}}}"))
    assert f"the class {name}" in str(refused.value)
