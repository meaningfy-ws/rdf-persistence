"""The GraphQL names the toolkit relies on exist in the pinned release (gated-sparql-graphql D-6)."""

import importlib
import inspect
import subprocess
import sys

import pytest

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "A read-only GraphQL endpoint serves the schema's aggregates"
)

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
