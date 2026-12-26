"""Which mutations a schema has (graphql-read-write D-9)."""

import pytest
from graphql import print_schema

from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from tests.toy_service import ToyService
from tests.unit.api.graphql_writes import mutation_fields, settings

WRITES = "GraphQL writes aggregates as the HTTP API does"
pytestmark = pytest.mark.spec("rp-graphql-surface", WRITES)


def test_with_both_settings_off_the_schema_has_nothing_of_the_writes() -> None:
    schema = build_schema(ToyService(toolkit=settings(writes=False, deletes=False)).kit)
    printed = print_schema(schema)
    assert schema.mutation_type is None, "no Mutation type"
    added = ("input BookInput", "input BookPatch", "OneOf", "RpDeleted")
    assert not [name for name in added if name in printed], "no input or result type either"


@pytest.mark.parametrize(
    ("writes", "deletes", "verbs"),
    [(True, False, {"create", "update", "move"}), (False, True, {"delete"})],
    ids=["writes", "deletes"],
)
def test_each_setting_gives_its_own_fields(writes: bool, deletes: bool, verbs: set[str]) -> None:
    fields = mutation_fields(settings(writes=writes, deletes=deletes))
    found = {
        verb
        for verb in ("create", "update", "move", "delete")
        for f in fields
        if f.startswith(verb)
    }
    assert found == verbs, fields
    assert ("deleteBook" in fields) is deletes, fields


@pytest.mark.spec("rp-graphql-surface", WRITES, "a class the service writes itself")
def test_a_class_the_service_writes_has_no_mutation() -> None:
    fields = mutation_fields(settings())
    assert not {f for f in fields if f.endswith("Scan")}, "not even a move"


@pytest.mark.parametrize(
    ("declined", "field", "there"),
    [
        ((), "moveBook", True),
        (("Book",), "moveBook", False),
        ((), "moveMagazine", False),
    ],
    ids=["under a workflow", "declined", "no workflow"],
)
def test_a_move_is_offered_for_a_class_that_moves(
    declined: tuple[str, ...], field: str, there: bool
) -> None:
    assert (field in mutation_fields(settings(), declined)) is there, field
