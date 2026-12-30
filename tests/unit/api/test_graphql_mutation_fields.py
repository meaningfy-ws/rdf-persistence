"""Which mutations a schema has (graphql-read-write D-9)."""

from pathlib import Path

import pytest
from graphql import print_schema

from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from tests.toy_service import ToyService
from tests.unit.api.graphql_attacks import kit_of
from tests.unit.api.graphql_writes import SERVICE_BOOK, mutation_fields, settings
from tests.unit.api.transition_scene import MAGAZINE_TAG, SPECIAL_ISSUE_TAG, library_with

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
@pytest.mark.parametrize(
    ("writes", "found"), [(True, {"moveBook"}), (False, set())], ids=["writes", "deletes only"]
)
def test_a_class_the_service_writes_has_its_move_only(
    tmp_path: Path, writes: bool, found: set[str]
) -> None:
    schema = library_with(tmp_path, SERVICE_BOOK)
    kit = ToyService(schema=schema, toolkit=settings(writes=writes)).kit
    made_type = build_schema(kit).mutation_type
    fields = set(made_type.fields) if made_type else set()
    assert {f for f in fields if f.endswith("Book")} == found, "the one under a workflow"
    scans = {f for f in fields if f.endswith("Scan")}
    assert scans == ({"updateScan"} if writes else set()) | {"deleteScan"}, (
        "a file class under none has no move, and its document's two"
    )


def test_a_class_with_nothing_to_send_has_no_create_and_no_update() -> None:
    kit = kit_of("classes:\n  P: {attributes: {id: {identifier: true}}}\n", "P", writes=True)
    made_type = build_schema(kit).mutation_type
    fields = set(made_type.fields) if made_type else set()
    assert not {"createP", "updateP"} & fields, "an input type would have no field"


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


@pytest.mark.spec("rp-graphql-surface", WRITES, "a move the HTTP API does not offer")
@pytest.mark.parametrize(
    ("tag", "there"),
    [(SPECIAL_ISSUE_TAG, False), (MAGAZINE_TAG, True)],
    ids=["a workflow of its own only", "the served class's workflow"],
)
def test_a_class_without_a_path_moves_only_if_its_served_class_does(
    tmp_path: Path, tag: str, there: bool
) -> None:
    schema = library_with(tmp_path, (tag, f"{tag}      workflow: review\n"))
    made_type = build_schema(ToyService(schema=schema, toolkit=settings()).kit).mutation_type
    assert made_type is not None, "writes are on"
    assert "createSpecialIssue" in made_type.fields, "a client writes the class"
    assert ("moveSpecialIssue" in made_type.fields) is there, "as REST mounts the move"
