"""The two ways back from the toolkit's version 5 to 3, through 4 (comment-activity-graph D-8).

The updates are the three files the upgrade notes show, run as an operator runs them: the placeholders
filled, on every database. No earlier version of the toolkit runs here; a service at version 3 is
today's code with a chain that ends at 3.
"""

from types import SimpleNamespace

import pytest

from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.migration_runner import migrate_shared, migrate_tenants
from tests.dump_helpers import (
    LIBRARY_SCHEMA,
    TOOLKIT_SCHEMA,
    TOY_CHAINS,
    dumped,
    iris_of,
    make_world,
    restored,
    stamps_held,
)
from tests.migration_helpers import chain_of, held
from tests.toy import SETTINGS, TENANT
from tests.unit.migrations.comment_activity_fixture import (
    STORED,
    at_version_three,
    in_the_two_graphs,
    put_records,
    quads_held,
    quads_of,
    renamed,
    shipped,
)

REQUIREMENT = (
    "rp-schema-migrations",
    "The toolkit's migration to version 4 moves stored comment activities",
)
THREE = ((TOOLKIT_SCHEMA, "3"), (LIBRARY_SCHEMA, "1"))


@pytest.fixture
async def world() -> SimpleNamespace:
    """A deployment at version 3; its tenant and its application hold the records of the fixture."""
    made = await make_world(iris_of(SETTINGS), SETTINGS, THREE)
    await made.tenancy.ensure_application_database()
    made.homes = {
        made.database: made.tenant,
        made.tenancy.application_database: made.tenancy.application,
    }
    for database, owner in made.homes.items():
        await put_records(made.store, database, owner)
    made.databases = (made.tenancy.system_database, *made.homes)
    return made


async def state(world: SimpleNamespace) -> tuple[dict, dict]:
    """What each database holds: the version tokens, and all else."""
    tokens, others = {}, {}
    for database in world.databases:
        found = await quads_held(world.store, database)
        tokens[database] = {q for q in found if q[2] == str(v.VERSION)}
        others[database] = found - tokens[database]
    return tokens, others


async def toolkit_stamps(world: SimpleNamespace) -> set[str]:
    return {(await held(world.store, d))[TOOLKIT_SCHEMA] for d in world.databases}


async def go_back(world: SimpleNamespace) -> None:
    for database, owner in world.homes.items():
        graph = str(world.iris.provenance(owner))
        merge = shipped("merge-comment-activities.ru", "{PROVENANCE_GRAPH}", graph)
        await world.store.update(database, merge)
    for database in world.databases:
        for name in ("stamp-toolkit-4.ru", "stamp-toolkit-3.ru"):  # one version at a time
            await world.store.update(database, shipped(name, "{BASE}", SETTINGS.base))


@pytest.mark.spec(*REQUIREMENT, "the way back by update")
async def test_the_two_updates_give_back_every_database_of_version_three(world):
    old_tokens, before = await state(world)
    await migrate_shared(world.tenancy, world.store, TOY_CHAINS)
    assert not await migrate_tenants(world.tenancy, world.store, TOY_CHAINS), "none is set aside"
    new_tokens, migrated = await state(world)
    assert await toolkit_stamps(world) == {"5"}, "the three databases are at 5"
    for database, owner in world.homes.items():
        apart = str(comment_activities(world.iris.provenance(owner)))
        assert apart in {q[0] for q in migrated[database]}, f"{database} has the second graph"

    for run in ("the first run", "the second run"):
        await go_back(world)
        tokens, after = await state(world)
        assert await toolkit_stamps(world) == {"3"}, f"{run}: the three databases are at 3"
        assert after == before, f"{run}: each statement is where it was, and none is lost"
        assert tokens == new_tokens, f"{run}: the tokens stay as the migration left them"

    rotated = [d for d in world.databases if old_tokens[d]]
    assert rotated, "some graphs have a token"
    assert all(not old_tokens[d] & new_tokens[d] for d in rotated), "the migration replaced each"


@pytest.mark.spec(
    "rp-schema-migrations",
    "The toolkit's migration to version 5 places stored comment activities by every class of a comment",
    "the way back to version 4 by update",
)
async def test_the_one_update_gives_back_version_four_and_leaves_every_record(world):
    await migrate_shared(world.tenancy, world.store, TOY_CHAINS)
    assert not await migrate_tenants(world.tenancy, world.store, TOY_CHAINS), "none is set aside"
    placed = {d: in_the_two_graphs(await quads_held(world.store, d)) for d in world.homes}
    for database in world.databases:
        update = shipped("stamp-toolkit-4.ru", "{BASE}", SETTINGS.base)
        await world.store.update(database, update)
    assert await toolkit_stamps(world) == {"4"}, "the three databases are at 4"
    for database, records in placed.items():
        assert records, "the premise: it holds records"
        assert in_the_two_graphs(await quads_held(world.store, database)) == records


@pytest.mark.spec(*REQUIREMENT, "the way back by restore")
async def test_a_dump_taken_before_the_upgrade_is_restored_as_it_was_at_version_three(tmp_path):
    old = await make_world(iris_of(SETTINGS), SETTINGS, THREE)
    await put_records(old.store, old.database, old.tenant)
    before_the_upgrade = await dumped(old)
    late = f"GRAPH <{old.iris.provenance(old.tenant)}> {{ <urn:late> <urn:late> <urn:late> }}"
    await old.store.update(old.database, f"INSERT DATA {{ {late} }}")

    earlier = await make_world(iris_of(SETTINGS), SETTINGS, THREE)
    at_three = chain_of(tmp_path / "rp", TOOLKIT_SCHEMA, current="3")
    chains = [(TOOLKIT_SCHEMA, at_three), TOY_CHAINS[1]]
    tenant = (await restored(earlier, before_the_upgrade, chains=chains)).id

    assert await stamps_held(earlier, tenant) == dict(THREE), "the tenant is at version 3"
    database = (await earlier.tenancy.records.get(tenant))[0].database_name
    found = renamed(await quads_held(earlier.store, database), (tenant, TENANT))
    assert in_the_two_graphs(found) == in_the_two_graphs(quads_of(at_version_three(STORED))), (
        "the records of the dump, whole in the provenance graph, and not the later write"
    )
