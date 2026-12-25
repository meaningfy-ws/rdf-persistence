"""What a failed migration names and what the runner answers (assurance-retrofit 5.6)."""

import logging

import pytest

from rdf_persistence.core.domain.exceptions import MigrationFailed, StoreUnavailable
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.generated.rp_migrations_services import (
    GrantRoles,
    RoleRename,
)
from rdf_persistence.migrations.services.migrations import migration_request, pending_from
from rdf_persistence.tenancy.services.database_migration import DatabaseMigration
from rdf_persistence.tenancy.services.migration_runner import migrate_database, migrate_shared
from rdf_persistence.testkit import FakeStore
from tests.logs import attributes, records_of
from tests.migration_helpers import LIB, RP, STAMPS, chain_of, migration, put_stamp
from tests.tenancy_world import make_world
from tests.toy import SETTINGS

pytestmark = pytest.mark.spec(
    "rp-schema-migrations", "Migrations run once, in order, and leave a tenant usable"
)

DATABASE = "lib-system"


class DeafStore(FakeStore):
    """A store that takes an update and does nothing with it."""

    async def update(self, dataset: str, sparql: str) -> None:
        return None


async def a_store(kind: type[FakeStore] = FakeStore, stamp: str | None = None) -> FakeStore:
    store = kind()
    await store.create_dataset(DATABASE)
    if stamp:
        await put_stamp(store, DATABASE, LIB, stamp)
    return store


async def stamp_unknown(tmp_path) -> FakeStore:
    return await a_store(stamp="9")


async def stamping_fails(tmp_path) -> FakeStore:
    store = await a_store()
    store.on("update", StoreUnavailable("down"))
    return store


async def stamp_not_kept(tmp_path) -> FakeStore:
    return await a_store(DeafStore)


async def stamp_not_read_back(tmp_path) -> FakeStore:
    store = await a_store(stamp="1")
    store.on("query", StoreUnavailable("down"), after=1)
    return store


async def stamp_not_moved(tmp_path) -> FakeStore:
    store = await a_store(stamp="1")
    store.__class__ = DeafStore  # from here on an update changes nothing
    return store


@pytest.mark.parametrize(
    ("broken", "cause"),
    [
        (stamp_unknown, "'1', '2'"),
        (stamping_fails, "down"),
        (stamp_not_kept, "no stamp"),
        (stamp_not_read_back, "down"),
        (stamp_not_moved, "after the request"),
    ],
)
async def test_a_failed_migration_names_the_database_the_schema_and_the_cause(
    broken, cause, lib_chain, tmp_path
):
    store = await broken(tmp_path)

    with pytest.raises(MigrationFailed) as failed:
        await migrate_database(store, DATABASE, [(LIB, lib_chain)], STAMPS)

    assert DATABASE in str(failed.value), "the database"
    assert failed.value.schema == LIB, "the schema"
    assert cause in failed.value.cause, "the cause"


async def test_the_migrations_of_every_chain_are_answered(lib_chain, tmp_path):
    other = chain_of(tmp_path / "rp2", RP, migration(RP, "1", "2"), current="2")
    store = await a_store(stamp="1")
    await put_stamp(store, DATABASE, RP, "1")

    applied = await migrate_database(store, DATABASE, [(RP, other), (LIB, lib_chain)], STAMPS)

    assert [step.schema_id for step in applied] == [RP, LIB], "one of each, in the order given"


async def test_a_database_is_migrated_without_its_grants_unless_asked(tmp_path):
    step = migration(LIB, "1", "2")
    step.grant_roles = GrantRoles(rename=[RoleRename(from_role="reader", to_role="viewer")])
    chain = chain_of(tmp_path / "grants", LIB, step, current="2")
    store = await a_store(stamp="1")
    runner = DatabaseMigration(logging.getLogger(__name__))

    await runner.migrate_schema(store, DATABASE, LIB, chain, STAMPS)

    [loaded] = pending_from(chain, "1")
    assert store.sent("update")[-1] == migration_request(loaded, STAMPS), "no grants"


async def test_a_shared_database_that_cannot_be_migrated_is_logged_with_its_schema(
    lib_chain, caplog
):
    world = await make_world(Iris(SETTINGS), SETTINGS)
    system = world.tenancy.system_database
    await put_stamp(world.store, system, LIB, "9")

    with pytest.raises(MigrationFailed):
        await migrate_shared(world.tenancy, world.store, [(LIB, lib_chain)])

    [record] = records_of(caplog, "migrate-shared")
    assert attributes(record)["rp.schema.id"] == LIB, "which chain failed"
