"""A step that names a sibling moves what it matches into the graph beside the one it matched (comment-activity-graph D-6)."""

import json
from pathlib import Path

import pytest
from rdflib import Dataset, Literal, URIRef

from rdf_persistence.core.domain.exceptions import InvalidMigration
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql_parsing import prepare_update
from rdf_persistence.migrations.services.migrations import load_migration, migration_request
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.vocabulary import TOOLKIT_MIGRATIONS
from rdf_persistence.tenancy.services.migration_runner import migrate_dataset
from tests.unit.migrations.migration_steps import (
    BASE,
    PLACE,
    SCHEMA,
    SHELF,
    STAMPS,
    migration,
    step,
    write,
)

REQUIREMENT = ("rp-schema-migrations", "A step may insert into a sibling graph")
pytestmark = pytest.mark.spec(*REQUIREMENT)

GOLDEN = Path(__file__).parent / "golden" / "step_requests.json"
BOOK = URIRef(f"{BASE}t/book/1")
SHELF_IRI, PLACE_IRI = URIRef(SHELF[1:-1]), URIRef(PLACE[1:-1])
UNLISTED = URIRef(f"{BASE}t/notes")
SIBLING = URIRef(f"{UNLISTED}/comments")
AGGREGATE = URIRef(f"{BASE}t/book/1/graph")
LOADED = URIRef(f"{BASE}t/content/1")
REGISTRY = URIRef(f"{BASE}t/registry")
MOVE = step(
    where_pattern=f"?s {SHELF} ?o .",
    delete_pattern=f"?s {SHELF} ?o .",
    insert_pattern=f"?s {PLACE} ?o .",
    insert_into_sibling="/comments",
)


def held_in(graph: URIRef) -> tuple[URIRef, URIRef, Literal]:
    """The statement the step matches, as ``graph`` holds it."""
    return BOOK, SHELF_IRI, Literal(f"in {graph}")


@pytest.fixture
def data() -> Dataset:
    """A database at version 1 with a matching statement in a graph of every kind."""
    database = Dataset()
    for graph in (UNLISTED, SIBLING, AGGREGATE, LOADED, REGISTRY, STAMPS):
        database.graph(graph).add(held_in(graph))
    database.graph(STAMPS).add((URIRef(SCHEMA), v.DATA_SCHEMA_VERSION, Literal("1")))
    for graph, kind in ((AGGREGATE, RegistryKind.AGGREGATE), (LOADED, RegistryKind.LOADED_GRAPH)):
        database.graph(REGISTRY).add((graph, v.REGISTRY_KIND, v.REGISTRY_KIND_IRIS[kind]))
    return database


def migrated(database: Dataset, registry: URIRef | None = REGISTRY) -> Dataset:
    request = migration_request(migration(MOVE), STAMPS, registry=registry)
    database.update(prepare_update(request, dict(database.namespaces())))
    return database


@pytest.mark.spec(*REQUIREMENT, "a step without the field")
def test_a_step_without_the_field_makes_the_request_it_made() -> None:
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    made = {
        name: migration_request(load_migration(TOOLKIT_MIGRATIONS / name), STAMPS)
        for name in golden
    }
    assert made == golden, "the texts captured before the field are the same byte for byte"


@pytest.mark.spec(*REQUIREMENT, "a statement moved to the sibling")
def test_a_matched_statement_moves_to_the_sibling(data: Dataset) -> None:
    after = migrated(data)
    assert set(after.graph(UNLISTED)) == set(), "the statement left the graph it was matched in"
    assert (BOOK, PLACE_IRI, held_in(UNLISTED)[2]) in after.graph(SIBLING), "and is in the sibling"


@pytest.mark.spec(*REQUIREMENT, "a book's graph is left alone")
@pytest.mark.parametrize(
    "graph",
    [AGGREGATE, LOADED, REGISTRY, STAMPS],
    ids=["registered", "loaded", "registry", "stamps"],
)
@pytest.mark.parametrize("registry", [REGISTRY, None], ids=["registry given", "none given"])
def test_a_step_with_a_sibling_matches_nothing_in(
    data: Dataset, graph: URIRef, registry: URIRef | None
) -> None:
    after = migrated(data, registry)
    assert held_in(graph) in after.graph(graph), "the statement is where it was"
    assert set(after.graph(URIRef(f"{graph}/comments"))) == set(), "and nothing is beside the graph"


@pytest.mark.spec(*REQUIREMENT, "the sibling is never matched")
def test_a_step_never_matches_in_the_sibling_it_writes_to(data: Dataset) -> None:
    after = migrated(data)
    assert held_in(SIBLING) in after.graph(SIBLING), "the statement is where it was"
    assert set(after.graph(URIRef(f"{SIBLING}/comments"))) == set(), "and has no sibling of its own"


@pytest.mark.spec(*REQUIREMENT, "a statement moved to the sibling")
def test_a_dump_is_migrated_with_a_sibling_in_memory() -> None:
    dump = Dataset()
    dump.graph(STAMPS).add((URIRef(SCHEMA), v.DATA_SCHEMA_VERSION, Literal("1")))
    dump.graph(UNLISTED).add(held_in(UNLISTED))
    migrate_dataset(dump, [(SCHEMA, (("1", "2"), (migration(MOVE),)))], STAMPS)
    moved = (BOOK, PLACE_IRI, held_in(UNLISTED)[2])
    assert set(dump.quads((None, PLACE_IRI, None, None))) == {(*moved, SIBLING)}, (
        "the statement is in the sibling alone"
    )
    assert not list(dump.quads((None, SHELF_IRI, None, None))), "and no longer where it was"


@pytest.mark.spec(*REQUIREMENT, "a refused field")
@pytest.mark.parametrize("insert", [None, "  "], ids=["none", "blank"])
def test_a_sibling_without_an_insert_pattern_is_refused(tmp_path: Path, insert: str | None) -> None:
    lacking = MOVE.model_copy(update={"insert_pattern": insert})
    with pytest.raises(InvalidMigration, match=r"step 1 \('rename shelf'\).*insert_into_sibling"):
        load_migration(write(tmp_path, migration(lacking)))
