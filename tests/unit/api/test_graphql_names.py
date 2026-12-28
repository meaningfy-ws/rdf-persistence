"""The names of graphql-core the toolkit relies on (gated-sparql-graphql D-6), and those it serves (graphql-read-write D-1)."""

import importlib
import inspect
import subprocess
import sys
from types import SimpleNamespace
from typing import cast

import pytest
from graphql import GraphQLInputObjectType, GraphQLObjectType, graphql_sync

from rdf_persistence.api.entrypoints.graphql_calls import _resolve
from rdf_persistence.api.entrypoints.graphql_inputs import Inputs
from rdf_persistence.api.entrypoints.graphql_names import VERSION_KEY, Names
from rdf_persistence.api.entrypoints.graphql_schema import build_schema, query_fields
from tests.unit.api.graphql_kit import named_kit

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "A GraphQL endpoint serves the schema's aggregates"
)

STATED_NAMES = "The model can state a GraphQL name"

NAMES = [
    "parse",
    "validate",
    "execute",
    "specified_rules",
    "GraphQLSchema",
    "GraphQLObjectType",
    "GraphQLField",
    "GraphQLArgument",
    "GraphQLInputObjectType",
    "GraphQLList",
    "GraphQLNonNull",
    "GraphQLID",
    "GraphQLString",
    "GraphQLInt",
    "GraphQLFloat",
    "GraphQLBoolean",
    "ValidationRule",
    "GraphQLError",
]


@pytest.mark.parametrize("name", NAMES)
def test_graphql_name_imports(name: str) -> None:
    found = importlib.import_module("graphql")
    assert hasattr(found, name), f"graphql.{name} is gone from graphql-core"


@pytest.mark.parametrize(
    ("function", "keyword"),
    [
        ("graphql", "variable_values"),
        ("graphql", "operation_name"),
        ("graphql", "context_value"),
        ("validate", "rules"),
        ("execute", "variable_values"),
        ("execute", "operation_name"),
        ("execute", "context_value"),
    ],
)
def test_graphql_keyword(function: str, keyword: str) -> None:
    found = getattr(importlib.import_module("graphql"), function)
    parameters = inspect.signature(found).parameters
    assert keyword in parameters, f"graphql.{function} no longer accepts {keyword}"


def test_importing_the_toolkit_does_not_import_graphql() -> None:
    # A fresh interpreter: this session has already imported graphql.
    code = (
        "import sys, rdf_persistence, rdf_persistence.api.entrypoints.route_assembly;"
        " sys.exit('graphql' in sys.modules)"
    )
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert run.returncode == 0, f"import rdf_persistence imported graphql or failed: {run.stderr}"


def stated(name: str) -> str:
    """The YAML of an element that states its GraphQL name."""
    return f"{{annotations: {{rp_graphql_name: {name}}}}}"


@pytest.mark.spec("rp-graphql-surface", STATED_NAMES, "a name with a hyphen")
@pytest.mark.parametrize(
    ("slot", "field"),
    [("{}", "page_count"), (stated("pageCount"), "pageCount")],
    ids=["a hyphen", "a stated name"],
)
def test_a_slot_is_served_by_its_graphql_name(slot: str, field: str) -> None:
    kit = named_kit(f"classes: {{Thing: {{attributes: {{page-count: {slot}}}}}}}")
    scope = SimpleNamespace(root=lambda _field, _args: {"page_count": "7"})
    result = graphql_sync(
        build_schema(kit),
        f'{{ thing(id: "x") {{ {field} }} }}',
        context_value=scope,
        field_resolver=_resolve,
    )
    assert result.data == {"thing": {field: "7"}}, result.errors


@pytest.mark.spec("rp-graphql-surface", STATED_NAMES)
def test_a_version_slot_with_a_stated_name_stands_beside_the_version_token() -> None:
    kit = named_kit(f"classes: {{Thing: {{attributes: {{version: {stated('edition')}}}}}}}")
    served = {"version": "second", VERSION_KEY: "token"}
    result = graphql_sync(
        build_schema(kit),
        '{ thing(id: "x") { version edition } }',
        context_value=SimpleNamespace(root=lambda _field, _args: served),
        field_resolver=_resolve,
    )
    assert result.data == {"thing": {"version": "token", "edition": "second"}}, result.errors


@pytest.mark.spec("rp-graphql-surface", STATED_NAMES)
@pytest.mark.parametrize(("cls", "name"), [("{}", "Web_Site"), (stated("Site"), "Site")])
def test_a_class_gives_its_graphql_name_to_its_type_and_query_fields(cls: str, name: str) -> None:
    kit = named_kit(f"classes: {{Web-Site: {cls}}}")
    field = name[0].lower() + name[1:]
    assert set(query_fields(list(kit.documents.aggregates.values()))) == {field, f"{field}Page"}
    assert {name, f"{name}Page"} <= set(build_schema(kit).type_map), "its type and its page's"


@pytest.mark.spec("rp-graphql-surface", STATED_NAMES, "a clash stops the start-up")
@pytest.mark.parametrize(
    ("classes", "both"),
    [
        ("{Thing: {attributes: {a-b: {}, a_b: {}}}}", ("Thing.a-b", "Thing.a_b")),
        ("{Thing: {attributes: {version: {}}}}", ("Thing.version", "version token")),
        ("{Thing: {attributes: {allowed_actions: {}}}}", ("Thing.allowed_actions", "the actions")),
        ("{Thing: {attributes: {held_roles: {}}}}", ("Thing.held_roles", "the roles")),
        ("{Thing: {attributes: {content_url: {}}}}", ("Thing.content_url", "a file's content")),
        ("{Book: {}, BookPage: {}}", ("class Book", "class BookPage")),
        ("{Web-Site: {}, Web_Site: {}}", ("Web-Site", "Web_Site")),
    ],
)
def test_two_that_would_share_a_name_stop_the_build(classes: str, both: tuple[str, str]) -> None:
    with pytest.raises(ValueError) as refused:
        build_schema(named_kit(f"classes: {classes}"))
    said = (*both, "set `rp_graphql_name` on it")
    assert all(text in str(refused.value) for text in said), refused.value


@pytest.mark.spec("rp-graphql-surface", STATED_NAMES)
@pytest.mark.parametrize("name", ["allowed_actions", "held_roles", "content_url"])
def test_a_part_keeps_a_slot_named_as_a_field_of_an_aggregate(name: str) -> None:
    part = f"Part: {{attributes: {{{name}: {{}}}}}}"
    held = "Thing: {attributes: {part: {range: Part, annotations: {owned: true}}}}"
    kit = named_kit(f"classes: {{{part}, {held}}}")
    del kit.documents.aggregates["Part"]  # only its owner is served
    read = cast(GraphQLObjectType, build_schema(kit).get_type("Part"))
    assert set(read.fields) == {name}, "read as any slot"
    sent = Inputs(kit.view, Names()).input_of(kit.view.get_class("Thing")).fields["part"].type
    assert set(cast(GraphQLInputObjectType, sent).fields) == {name}, "and sent"
