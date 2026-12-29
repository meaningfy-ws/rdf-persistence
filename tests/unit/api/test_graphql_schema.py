"""The GraphQL schema built from the model (gated-sparql-graphql D-7, TC-2.3-1 to -7)."""

import asyncio
import json
from types import SimpleNamespace
from typing import cast

import pytest
from graphql import (
    GraphQLInputObjectType,
    GraphQLInterfaceType,
    GraphQLObjectType,
    GraphQLSchema,
    graphql_sync,
    print_schema,
    validate_schema,
)

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints import graphql_schema
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.api.entrypoints.graphql_around import FIELDS
from rdf_persistence.api.entrypoints.graphql_mutations import mutation_type
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.route_checks import Declined
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services.schema import load_schema
from tests.measures import MEASURE, generate_measures
from tests.toy_service import ToyService
from tests.unit.api.graphql_kit import NO_WORKFLOWS, named_kit

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates"
)


@pytest.fixture(scope="module")
def kit() -> ServiceKit:
    return ToyService().kit


@pytest.fixture(scope="module")
def schema(kit: ServiceKit) -> GraphQLSchema:
    return build_schema(kit)


@pytest.fixture(scope="module")
def measures(tmp_path_factory: pytest.TempPathFactory) -> tuple[ServiceKit, Documents]:
    """The measures schema, as a stand-in for the parts of a kit ``build_schema`` reads."""
    path, folder = generate_measures(tmp_path_factory.mktemp("graphql_measures"))
    documents = Documents(load_schema(path), folder)
    stand_in = SimpleNamespace(
        view=load_schema(path),
        documents=documents,
        toolkit=ToolkitSettings(),
        workflows=NO_WORKFLOWS,
    )
    return cast(ServiceKit, stand_in), documents


def field_type(schema: GraphQLSchema, type_name: str, field: str) -> str:
    return str(schema.get_type(type_name).fields[field].type)  # type: ignore[union-attr]


def test_query_reads_each_served_class_and_nothing_writes(
    kit: ServiceKit, schema: GraphQLSchema
) -> None:
    assert schema.query_type is not None
    fields = schema.query_type.fields
    served = [c.name[0].lower() + c.name[1:] for c in kit.documents.aggregates.values()]
    of_classes = set(fields) - set(FIELDS)
    assert of_classes == {*served, *(f"{n}Page" for n in served)}, "two fields per served class"
    assert {k: str(a.type) for k, a in fields["book"].args.items()} == {"id": "ID!"}, "by IRI"
    assert {k: str(a.type) for k, a in fields["bookPage"].args.items()} == {
        "where": "BookWhere",
        "ids": "[ID!]",
        "held_by": "ID",
        "not_held_by": "ID",
        "deep": "Boolean",
        "q": "String",
        "q_in": "[String!]",
        "orderBy": "BookOrder",
        "limit": "Int",
        "offset": "Int",
        "cursor": "String",
    }, "the listing's parameters"
    assert schema.mutation_type is None, "read only"
    assert validate_schema(schema) == [], "a schema graphql-core accepts"


NOTHING = Declined(frozenset(), frozenset())
SOME = Declined(frozenset({"comments"}), frozenset({"Scan"}))


@pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL reads what hangs on an aggregate",
    "a family the consumer declined",
)
@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ({}, NOTHING),
        ({"declined": SOME}, SOME),
    ],
    ids=["none given", "given"],
)
def test_what_the_consumer_declined_reaches_the_builders_of_fields(
    kit: ServiceKit,
    monkeypatch: pytest.MonkeyPatch,
    given: dict,
    kept: object,
) -> None:
    seen: list[Types] = []

    def spy(kit: ServiceKit, types: Types, rest: RestTypes) -> GraphQLObjectType | None:
        seen.append(types)
        return mutation_type(kit, types, rest)

    monkeypatch.setattr(graphql_schema, "mutation_type", spy)  # X2
    build_schema(kit, **given)
    assert seen[0].declined == kept, "the pair, on the Types the builders receive"


def test_a_schema_with_nothing_declined_is_the_default_one(
    kit: ServiceKit, schema: GraphQLSchema
) -> None:
    assert print_schema(build_schema(kit, declined=NOTHING)) == print_schema(schema)


@pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL reads what hangs on an aggregate",
    "a family the consumer declined",
)
@pytest.mark.parametrize(
    ("given", "handed"),
    [
        ({}, NOTHING),
        ({"declined_routes": ["comments"]}, (SOME[0], frozenset())),
        ({"declined_file_classes": ["Scan"]}, (frozenset(), SOME[1])),
    ],
    ids=["nothing", "a family", "a file class"],
)
def test_the_router_hands_the_schema_what_the_consumer_declined(
    monkeypatch: pytest.MonkeyPatch, given: dict, handed: object
) -> None:
    seen: list[object] = []

    def spy(kit: ServiceKit, **keywords: object) -> GraphQLSchema:
        seen.append(keywords.get("declined"))
        return build_schema(kit)

    monkeypatch.setattr(graphql_schema, "build_schema", spy)  # X2
    ToyService(toolkit=ToolkitSettings(graphql=GraphqlSettings(enabled=True)), **given)
    assert seen == [handed], "the pair build_router checked"


@pytest.mark.parametrize(
    ("type_name", "field", "expected"),
    [
        ("Book", "id", "ID!"),
        ("Book", "version", "String!"),
        ("Book", "sequel_of", "Book"),
        ("Book", "written_by", "Author"),
        ("Book", "chapters", "[Chapter!]"),
        ("Display", "features", "[Book]"),
        ("Book", "genre", "String"),
        ("Book", "authors", "[String!]"),
        ("Book", "titles", "[LangString!]"),
        ("Scan", "byte_size", "BigInt"),
        ("Chapter", "number", "BigInt"),
        ("BookPage", "total", "Int!"),
        ("Shelf", "nests", "Boolean"),
    ],
)
def test_a_slot_has_the_type_of_its_json(
    schema: GraphQLSchema, type_name: str, field: str, expected: str
) -> None:
    assert field_type(schema, type_name, field) == expected, f"{type_name}.{field}"


TRACKING = {"created", "modified", "creator", "contributor"}
_KEPT_BY_THE_SERVICE = ", ".join(
    f"{name}: {{annotations: {{bookkeeping: true}}}}" for name in sorted(TRACKING)
)


@pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL has no field for what the service records about an aggregate",
    "the fields that had no value",
)
@pytest.mark.parametrize(
    ("slots", "served"),
    [
        (_KEPT_BY_THE_SERVICE, set()),
        (", ".join(f"{name}: {{}}" for name in sorted(TRACKING)), TRACKING),
    ],
    ids=["the service's records", "the model's own slots"],
)
def test_only_a_slot_of_the_model_has_a_field(slots: str, served: set[str]) -> None:
    kit = named_kit(f"classes: {{Thing: {{attributes: {{label: {{}}, {slots}}}}}}}")
    schema = build_schema(kit)
    every = {"id", "version", "allowed_actions", "held_roles", "label"}
    thing = cast(GraphQLObjectType, schema.get_type("Thing"))
    assert set(thing.fields) == every | served, "the type"
    where = cast(GraphQLInputObjectType, schema.get_type("ThingWhere"))
    assert set(where.fields) == {"label"} | served, "the conditions of a page"


PARENTS = "A parent class is served with each item's own fields"
STATED_NAMES = "The model can state a GraphQL name"


@pytest.mark.spec("rp-graphql-surface", PARENTS)
def test_a_concrete_parent_class_is_an_object_and_an_interface(schema: GraphQLSchema) -> None:
    interface = schema.get_type("MagazineInterface")
    assert isinstance(interface, GraphQLInterfaceType), "the family of the served class"
    for name in ("Magazine", "SpecialIssue"):
        kind = schema.get_type(name)
        assert isinstance(kind, GraphQLObjectType), name
        assert interface in kind.interfaces, name
    assert field_type(schema, "SpecialIssue", "version") == "String!", "an aggregate too"
    assert "theme" not in interface.fields, "the special issue's own"
    assert field_type(schema, "MagazinePage", "items") == "[MagazineInterface!]!"
    assert field_type(schema, "Query", "magazine") == "MagazineInterface"
    assert field_type(schema, "Book", "shelf") == "ShelfInterface", "a reference too"


@pytest.mark.spec("rp-graphql-surface", PARENTS)
def test_an_abstract_part_class_is_the_interface_of_its_kinds(schema: GraphQLSchema) -> None:
    interface = schema.get_type("Format")
    assert isinstance(interface, GraphQLInterfaceType), "abstract: the name goes to the interface"
    kinds = {str(kind) for kind in schema.get_possible_types(interface)}
    assert kinds == {"PrintFormat", "DigitalFormat"}
    assert field_type(schema, "Book", "formats") == "[Format!]"


@pytest.mark.spec("rp-graphql-surface", PARENTS)
def test_a_reference_to_an_abstract_class_that_is_not_served_is_its_iri(
    schema: GraphQLSchema,
) -> None:
    assert field_type(schema, "Loan", "lends") == "String"
    assert "LendingItem" not in schema.type_map, "no type of its own"


@pytest.mark.spec("rp-graphql-surface", PARENTS)
def test_a_slot_a_member_retypes_is_left_off_the_interface() -> None:
    schema = build_schema(
        named_kit(
            "classes: {Other: {},"
            " Thing: {attributes: {kept: {}, retyped: {}, narrowed: {range: Thing}}},"
            " Kind: {is_a: Thing, slot_usage: {retyped: {range: Other}, narrowed: {range: Kind}}}}"
        )
    )
    interface = cast(GraphQLInterfaceType, schema.get_type("ThingInterface"))
    every = {"id", "version", "allowed_actions", "held_roles"}  # what each aggregate has
    assert set(interface.fields) == {*every, "kept", "narrowed"}
    assert field_type(schema, "Thing", "retyped") == "String", "it stays on the objects"
    assert field_type(schema, "Kind", "retyped") == "Other"
    assert field_type(schema, "Kind", "narrowed") == "Kind", "an object of the interface fits"


@pytest.mark.spec("rp-graphql-surface", PARENTS)
def test_an_interface_implements_the_interfaces_of_the_families_that_hold_it() -> None:
    schema = build_schema(
        named_kit(
            "classes: {A: {attributes: {x: {}}}, B: {is_a: A}, C: {is_a: B, slot_usage: {x: {range: B}}}}"
        )
    )
    assert validate_schema(schema) == []
    below = cast(GraphQLInterfaceType, schema.get_type("BInterface"))
    assert [str(i) for i in below.interfaces] == ["AInterface"]
    assert {str(i) for i in cast(GraphQLObjectType, schema.get_type("C")).interfaces} == {
        "AInterface",
        "BInterface",
        "RpAggregate",
    }


@pytest.mark.spec("rp-graphql-surface", STATED_NAMES, "a clash stops the start-up")
def test_a_class_named_like_an_interface_stops_the_build() -> None:
    with pytest.raises(ValueError, match="set `rp_graphql_name` on it"):
        build_schema(named_kit("classes: {A: {}, B: {is_a: A}, AInterface: {}}"))


@pytest.mark.spec("rp-graphql-surface", PARENTS)
def test_a_schema_graphql_refuses_stops_the_build() -> None:
    parts = "Part: {}, Thing: {attributes: {part: {range: Part, annotations: {owned: true}}}}"
    kit = named_kit(f"classes: {{{parts}}}")
    del kit.documents.aggregates["Part"]
    with pytest.raises(ValueError, match="Type Part must define one or more fields"):
        build_schema(kit)


def test_an_internal_slot_has_no_field(schema: GraphQLSchema) -> None:
    assert "file_key" not in schema.get_type("Scan").fields, "never served"  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("field", "expected"), [("dec", "String"), ("flt", "String"), ("dbl", "Float")]
)
def test_a_number_is_typed_as_rest_serves_it(
    measures: tuple[ServiceKit, Documents], field: str, expected: str
) -> None:
    assert field_type(build_schema(measures[0]), "Measure", field) == expected, field


def test_a_decimal_reads_as_rest_serves_it(measures: tuple[ServiceKit, Documents]) -> None:
    kit, documents = measures
    cls = documents.aggregates["measures"]
    stored = documents.expand({"id": MEASURE, "label": "m", "dec": "1.50"}, cls)
    rest = json.loads(asyncio.run(documents.render(stored, graph_iri(MEASURE), cls, JSON)))

    result = graphql_sync(
        build_schema(kit),
        '{ measure(id: "m") { dec } }',
        root_value={"measure": lambda _info, **_: rest},
    )

    assert result.data == {"measure": {"dec": rest["dec"]}}, result.errors


@pytest.mark.parametrize(
    ("classes", "named"),
    [
        ("classes: {Thing: {attributes: {has.dash: {}}}}", ("Thing", "has.dash")),
        ("classes: {Thing: {attributes: {__name: {}}}}", ("Thing", "__name")),
        ("classes: {Query: {}}", ("Query",)),
        ("classes: {BigInt: {}}", ("BigInt",)),
        ("classes: {X: {}, XPage: {}}", ("XPage",)),
        ("classes: {Thing: {}, thing: {}}", ("thing",)),
    ],
)
def test_a_name_graphql_cannot_carry_stops_the_build(classes: str, named: tuple[str, ...]) -> None:
    with pytest.raises(ValueError) as refused:
        build_schema(named_kit(classes))
    said = (*named, "set `rp_graphql_name` on it")
    assert all(n in str(refused.value) for n in said), f"says {said}: {refused.value}"
