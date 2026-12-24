"""What the two sweeps say in their logs and do at the edges (assurance-retrofit 5.6)."""

import logging
from datetime import timedelta

import pytest
from rdflib import Literal

from rdf_persistence.core.domain.exceptions import Conflict, NotFound, StoreUnavailable
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.persistence.services.store import result_rows
from rdf_persistence.tenancy.services.sweep import sweep
from rdf_persistence.testkit import FakeFileStore, FakeStore
from tests.logs import attributes, records_of
from tests.tenancy_world import CREATOR, LOADED_AT, NOW
from tests.toy import SETTINGS, library_slots
from tests.unit.tenancy.tenancy_helpers import IDS, wired

pytestmark = pytest.mark.spec("rp-tenancy", confidence="medium")

ORPHAN = "lib-t-" + "a" * 32


def logged(caplog, step: str) -> list[tuple[object, object]]:
    """The tenant and the resource of each record of ``step``."""
    return [
        (attributes(r).get("rp.tenant.id"), attributes(r).get("rp.resource"))
        for r in records_of(caplog, step)
    ]


async def made(*ids: str):
    store, files = FakeStore(), FakeFileStore()
    tenancy = wired(store, files, *ids)
    await tenancy.ensure_system_database()
    for _ in ids:
        await tenancy.create("Ghent", library_slots(), CREATOR)
    return tenancy, store, files


async def test_each_orphan_removed_from_a_live_tenant_is_logged_with_its_tenant(world, caplog):
    with caplog.at_level(logging.INFO):
        report = await world.sweep(remove=True, remove_blobs=True)

    assert logged(caplog, "sweep-loaded-graph") == [(world.tenant, str(world.g2))], "the graph"
    assert logged(caplog, "sweep-blob") == [(world.tenant, "k2")], "the blob"
    assert report.blobs == ["k2"], "and it is the one orphan"


async def test_a_blob_the_object_store_refuses_to_delete_is_logged_and_reported(world, caplog):
    world.files.on("delete", ValueError("not a key of this adapter"))

    report = await world.sweep(remove_blobs=True)

    assert logged(caplog, "sweep-blob-skipped") == [(world.tenant, "k2")], "tenant and key"
    assert report.skipped_blobs == ["k2"], "reported"


async def test_of_two_load_markers_the_youngest_counts_whatever_their_order(world, monkeypatch):
    young = Literal(NOW - timedelta(minutes=1))
    registry = world.iris.registry(world.tenant)
    await world.store.update(
        world.database,
        f"INSERT DATA {{ GRAPH {term(registry)} "
        f"{{ {term(world.g2)} {term(LOADED_AT)} {term(young)} }} }}",
    )
    query = world.store.query

    async def youngest_first(database, sparql):
        answer = await query(database, sparql)
        if "?owner" not in sparql:
            return answer
        return sorted(result_rows(answer), key=lambda row: str(row.at), reverse=True)

    monkeypatch.setattr(world.store, "query", youngest_first)

    report = await world.sweep()

    assert report.loaded_graphs == [], "the young marker keeps the graph"


async def test_a_tenant_being_deleted_is_not_swept_and_the_refusal_says_so(world):
    world.store.on("drop_dataset", StoreUnavailable("down"))
    _, version = await world.tenancy.records.get(world.tenant)
    with pytest.raises(StoreUnavailable):
        await world.tenancy.delete(world.tenant, version)

    with pytest.raises(Conflict, match=f"{world.tenant} is .*deleting"):
        await world.sweep()


async def test_a_skipped_sweep_says_whether_it_created_the_system_database(caplog):
    store, files = FakeStore(), FakeFileStore()
    await store.create_dataset(ORPHAN)

    await sweep(wired(store, files), store, files, SETTINGS)

    [record] = records_of(caplog, "skip-sweep")
    assert attributes(record)["rp.sweep.system_created"] is True, "why nothing was dropped"
    assert attributes(record)["rp.sweep.resources"] == [ORPHAN], "what was left"


async def test_a_finished_deletion_is_logged_with_its_tenant(caplog):
    tenancy, store, files = await made(IDS[0])
    [tenant] = [t.id for t in await tenancy.records.tenants()]
    _, version = await tenancy.records.get(tenant)
    store.on("drop_dataset", StoreUnavailable("down"))
    with pytest.raises(StoreUnavailable):
        await tenancy.delete(tenant, version)

    with caplog.at_level(logging.INFO):
        await sweep(tenancy, store, files, SETTINGS)

    assert [t for t, _ in logged(caplog, "finish-deletion")] == [tenant], "which tenant"


async def test_a_misplaced_tenant_is_found_after_one_that_is_where_it_should_be(caplog):
    store, other, files = FakeStore(), FakeStore(), FakeFileStore()
    tenancy = wired(store, files, *IDS[:2], other=other)
    await tenancy.ensure_system_database()
    first = (await tenancy.create("Ghent", library_slots(), CREATOR)).id
    second = (await tenancy.create("Bruges", library_slots(), CREATOR)).id
    moved = tenancy.database_of(second)
    await other.create_dataset(moved)
    await store.drop_dataset(moved)

    await sweep(tenancy, store, files, SETTINGS)

    assert first < second, "the healthy tenant is looked at first"
    assert [t for t, _ in logged(caplog, "misplaced-tenant")] == [second], "the other is reported"


async def test_a_bucket_dropped_meanwhile_does_not_stop_the_sweep():
    tenancy, store, files = await made(IDS[0])
    await files.create_bucket(ORPHAN)
    files.on("delete_bucket", NotFound("dropped meanwhile"))

    await sweep(tenancy, store, files, SETTINGS)

    assert files.sent("delete_bucket"), "the orphan bucket was asked to go"
