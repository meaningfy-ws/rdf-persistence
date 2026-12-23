"""The start-up sweep over the fakes: finish `deleting` tenants, drop unnamed `{prefix}-t-` databases and buckets."""

import logging
from types import SimpleNamespace

import pytest
from rdflib import Graph

from rdf_persistence.core.domain.exceptions import NotFound, StoreNotWired, StoreUnavailable
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import system_database_name
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.store import ToolkitStore, TracedStore
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.tenancy.services.sweep import sweep
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.testkit import FakeFileStore, FakeStore, assert_isomorphic
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.logs import attributes, records_of
from tests.toy import ADA, SETTINGS, library_slots, toy_mapper, toy_rules

pytestmark = pytest.mark.spec(
    "rp-tenancy", "The start-up sweep covers every wired store", confidence="medium"
)

IRIS = Iris(SETTINGS)
CREATOR = Principal(id=ADA)
ORPHAN = "lib-t-" + "a" * 32
FOREIGN = ["other-t-" + "b" * 32, "lib-system-copy", "lib-tx", "library-t-1", "lib"]


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def files() -> FakeFileStore:
    return FakeFileStore()


@pytest.fixture
async def tenancy(store, files) -> Tenancy:
    made = Tenancy(
        store,
        files,
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
    )
    await made.ensure_system_database()
    return made


@pytest.fixture
async def kept(tenancy):
    """A tenant that is alive: with a record on file the sweep may judge the other names orphans."""
    return await tenancy.create("Ghent", library_slots(), CREATOR)


@pytest.mark.spec(
    "rp-tenancy", "The start-up sweep finishes interrupted work", "a crash during creation"
)
async def test_a_database_and_a_bucket_that_no_record_names_are_dropped(
    tenancy, store, files, kept
):
    await store.create_dataset(ORPHAN)
    await files.create_bucket(ORPHAN)
    await sweep(tenancy, store, files, SETTINGS)
    assert ORPHAN not in await store.list_datasets(), "database"
    assert await files.list_buckets(ORPHAN) == [], "bucket"


@pytest.mark.spec("rp-observability", "The toolkit's own work is traced")
async def test_tc33_the_sweep_is_one_span_with_the_orphan_drop_inside(files, spans):
    fake = FakeStore()
    traced_store = ToolkitStore(TracedStore(fake, "rdflib"))
    tenancy = Tenancy(
        traced_store,
        files,
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
    )
    await tenancy.ensure_system_database()
    await tenancy.create("Ghent", library_slots(), CREATOR)
    await fake.create_dataset(ORPHAN)
    await sweep(tenancy, traced_store, files, SETTINGS)
    finished = spans()
    (run,) = [s for s in finished if s.name == "rp.sweep"]
    assert run.attributes["rp.step"] == "sweep", "the sweep's step"
    drops = [s for s in finished if s.name == "drop_dataset"]
    assert [s.attributes["db.namespace"] for s in drops] == [ORPHAN], "the orphan was dropped"
    assert drops[0].parent.span_id == run.context.span_id, "the drop is inside the sweep span"


@pytest.mark.spec(
    "rp-tenancy", "The start-up sweep finishes interrupted work", "a crash during creation"
)
async def test_a_creation_that_stopped_before_the_record_leaves_only_the_kept_tenant_after_the_sweep(
    tenancy, store, files, kept
):
    store.on("update", StoreUnavailable("down"), after=1)  # the access record
    with pytest.raises(StoreUnavailable):
        await tenancy.create("Bruges", library_slots(), CREATOR)
    await sweep(tenancy, store, files, SETTINGS)
    name = IRIS.resource_name(kept.id)
    assert sorted(await store.list_datasets()) == sorted(["lib-system", name]), "databases"
    assert await files.list_buckets("") == [name], "buckets"


async def root_graph(store, tenant: str) -> Graph:
    query = f"CONSTRUCT {{ ?s ?p ?o }} WHERE {{ GRAPH <{tenant}/meta> {{ ?s ?p ?o }} }}"
    return (await store.query(IRIS.resource_name(tenant), query)).graph


@pytest.mark.spec(
    "rp-tenancy", "The start-up sweep finishes interrupted work", "a crash during creation"
)
async def test_an_active_tenant_is_left_unchanged(tenancy, store, files, kept):
    name = IRIS.resource_name(kept.id)
    await files.put(name, "scan.pdf", b"%PDF")
    before = (await root_graph(store, kept.id), await tenancy.records.get(kept.id))
    await store.create_dataset(ORPHAN)
    await sweep(tenancy, store, files, SETTINGS)
    assert await tenancy.records.tenants() == [kept], "the active tenant is still listed"
    assert name in await store.list_datasets(), "the active tenant keeps its database"
    assert await files.list_buckets("lib-t-") == [name], "the active tenant keeps its bucket"
    after = (await root_graph(store, kept.id), await tenancy.records.get(kept.id))
    assert len(before[0]) > 0, "the root object was there to compare"
    assert_isomorphic(after[0], before[0])
    assert after[1][1] == before[1][1], "the access record is at the same version"
    assert await files.get(name, "scan.pdf") == b"%PDF", "the blob is the same"


@pytest.mark.spec("rp-tenancy", "The start-up sweep finishes interrupted work")
async def test_the_sweep_judges_by_the_database_name_the_record_stores(tenancy, store, files, kept):
    async with open_session(
        store, database=system_database_name(SETTINGS.prefix), tenant_iri=kept.id, principal=CREATOR
    ) as session:
        work = UnitOfWork(session, toy_mapper())
        record = await work.get(LibraryAccess, f"{kept.id}/access")
        record.database_name = ORPHAN
        work.add(record)
        await work.commit()
    derived = IRIS.resource_name(kept.id)
    await store.create_dataset(ORPHAN)
    await files.create_bucket(ORPHAN)
    await sweep(tenancy, store, files, SETTINGS)
    assert ORPHAN in await store.list_datasets(), "the recorded name is kept"
    assert ORPHAN in await files.list_buckets(""), "also as a bucket"
    assert derived not in await store.list_datasets(), "what no record names is dropped"


@pytest.mark.spec("rp-tenancy", "The start-up sweep finishes interrupted work", confidence="medium")
async def test_the_sweep_drops_nothing_when_it_had_to_create_the_system_database(
    store, files, caplog
):
    made = Tenancy(
        store,
        files,
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
    )
    await store.create_dataset(ORPHAN)
    await files.create_bucket(ORPHAN)
    with caplog.at_level(logging.WARNING):
        await sweep(made, store, files, SETTINGS)
    assert ORPHAN in await store.list_datasets(), "database"
    assert ORPHAN in await files.list_buckets(""), "bucket"
    assert store.sent("drop_dataset") == [], "nothing was dropped"
    assert "no access records" in caplog.text, "the operator is told why"


@pytest.mark.spec("rp-tenancy", "The start-up sweep finishes interrupted work", confidence="medium")
async def test_the_sweep_drops_nothing_when_there_is_no_access_record_at_all(
    tenancy, store, files, caplog
):
    await store.create_dataset(ORPHAN)
    await files.create_bucket(ORPHAN)
    with caplog.at_level(logging.WARNING):
        await sweep(tenancy, store, files, SETTINGS)
    assert ORPHAN in await store.list_datasets(), "database"
    assert ORPHAN in await files.list_buckets(""), "bucket"
    assert files.sent("delete_bucket") == [], "no bucket was deleted"
    assert "no access records" in caplog.text, "the sweep says it found no access records"


@pytest.mark.spec("rp-tenancy", "The start-up sweep finishes interrupted work")
@pytest.mark.parametrize("name", FOREIGN)
async def test_a_name_without_the_tenant_prefix_is_never_touched(tenancy, store, files, name):
    await store.create_dataset(name)
    await files.create_bucket(name)
    await sweep(tenancy, store, files, SETTINGS)
    assert name in await store.list_datasets(), "database"
    assert name in await files.list_buckets(""), "bucket"


@pytest.mark.spec("rp-tenancy", "The start-up sweep finishes interrupted work")
async def test_a_tenant_whose_deletion_stopped_is_finished(tenancy, store, files):
    summary = await tenancy.create("Ghent", library_slots(), CREATOR)
    _, version = await tenancy.records.get(summary.id)
    store.on("drop_dataset", StoreUnavailable("down"))
    with pytest.raises(StoreUnavailable):
        await tenancy.delete(summary.id, version)
    await sweep(tenancy, store, files, SETTINGS)
    assert await tenancy.records.tenants() == [], "record"
    assert await store.list_datasets() == ["lib-system"], "database"
    assert await files.list_buckets("") == [], "bucket"


@pytest.mark.spec("rp-tenancy", confidence="medium")
async def test_the_sweep_creates_the_system_database_on_a_first_start(store, files):
    made = Tenancy(
        store,
        files,
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
    )
    await sweep(made, store, files, SETTINGS)
    assert await store.list_datasets() == ["lib-system"], (
        "the first start creates the system database"
    )


@pytest.mark.spec("rp-tenancy", "The start-up sweep finishes interrupted work", confidence="medium")
async def test_a_second_sweep_changes_nothing(tenancy, store, files, kept):
    await store.create_dataset(ORPHAN)
    await sweep(tenancy, store, files, SETTINGS)
    once = sorted(await store.list_datasets())
    await sweep(tenancy, store, files, SETTINGS)
    assert sorted(await store.list_datasets()) == once, (
        "a second sweep leaves the datasets as they were"
    )


@pytest.mark.spec("rp-tenancy", confidence="medium")
async def test_each_orphan_drop_is_logged_with_the_name_as_structured_data(
    tenancy, store, files, kept, caplog
):
    await store.create_dataset(ORPHAN)
    await files.create_bucket(ORPHAN)
    with caplog.at_level(logging.INFO):
        await sweep(tenancy, store, files, SETTINGS)
    [database] = records_of(caplog, "drop-orphan-database")
    [bucket] = records_of(caplog, "drop-orphan-bucket")
    assert attributes(database)["db.namespace"] == ORPHAN, "the database drop names the database"
    assert attributes(bucket)["rp.resource"] == ORPHAN, "the bucket drop names the bucket"


# -- tenants on several stores (tenant-stores PD-6): ``D`` is the default store, ``A`` is ``client-a`` --

CLIENT_A = "client-a"
ORPHAN_D = "lib-t-" + "d" * 32
ORPHAN_A = "lib-t-" + "e" * 32


def wired(d, files, **stores) -> Tenancy:
    return Tenancy(
        d,
        files,
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        stores=stores,
    )


@pytest.fixture
async def two():
    """``D`` and ``A`` under one tenancy; ``T`` lives on ``A``."""
    d, a, files = FakeStore(), FakeStore(), FakeFileStore()
    tenancy = wired(d, files, **{CLIENT_A: a})
    await tenancy.ensure_system_database()
    tenant = await tenancy.create("Ghent", library_slots(), CREATOR, store=CLIENT_A)
    return SimpleNamespace(d=d, a=a, files=files, tenancy=tenancy, tenant=tenant)


async def make_deleting(two, label: str, store: str) -> str:
    """A tenant on ``store`` whose deletion stopped at the drop; answers its database name."""
    summary = await two.tenancy.create(label, library_slots(), CREATOR, store=store)
    _, version = await two.tenancy.records.get(summary.id)
    two.tenancy.stores()[store].on("drop_dataset", StoreUnavailable("down"))
    with pytest.raises(StoreUnavailable):
        await two.tenancy.delete(summary.id, version)
    return IRIS.resource_name(summary.id)


@pytest.mark.spec(
    "rp-tenancy", "The start-up sweep covers every wired store", "an orphan on another store"
)
async def test_tc21_an_orphan_is_dropped_from_whichever_store_holds_it(two):
    held = IRIS.resource_name(two.tenant.id)
    await two.a.create_dataset(ORPHAN_A)
    await two.d.create_dataset(ORPHAN_D)
    await sweep(two.tenancy, two.d, two.files, SETTINGS)
    assert await two.a.list_datasets() == [held], "A keeps T, drops its orphan"
    assert await two.d.list_datasets() == ["lib-system"], "D drops its orphan"


@pytest.mark.spec(
    "rp-observability",
    "Log records carry a constant message and conventional attributes",
    "an orphan database dropped",
)
async def test_tc07_an_orphan_database_drop_is_one_constant_info_record_with_its_attributes(
    two, caplog
):
    await two.a.create_dataset(ORPHAN_A)
    with caplog.at_level(logging.INFO):
        await sweep(two.tenancy, two.d, two.files, SETTINGS)
    [logged] = records_of(caplog, "drop-orphan-database")
    assert (logged.levelno, logged.getMessage()) == (
        logging.INFO,
        "dropping an orphan database",
    ), "the message is constant"
    assert attributes(logged) == {
        "rp.step": "drop-orphan-database",
        "db.namespace": ORPHAN_A,
        "rp.store.name": CLIENT_A,
    }, "the name and the store are attributes, not text"


@pytest.mark.spec(
    "rp-tenancy", "The start-up sweep covers every wired store", "a store that is no longer wired"
)
async def test_tc22_unwired_stores_stop_the_sweep_before_anything_is_dropped(two):
    b, c = FakeStore(), FakeStore()
    full = wired(two.d, two.files, **{CLIENT_A: two.a, "client-b": b, "client-c": c})
    await full.create("Bruges", library_slots(), CREATOR, store="client-b")
    await full.create("Ypres", library_slots(), CREATOR, store="client-c")
    deleting = await make_deleting(two, "Mons", CLIENT_A)
    await two.d.create_dataset(ORPHAN_D)
    narrow = wired(two.d, two.files, **{CLIENT_A: two.a})
    with pytest.raises(StoreNotWired, match="client-b, client-c"):
        await sweep(narrow, two.d, two.files, SETTINGS)
    assert deleting in await two.a.list_datasets(), "the deleting tenant's database is still there"
    assert ORPHAN_D in await two.d.list_datasets(), "the orphan is still there"
    assert two.a.sent("drop_dataset") == [deleting], "only the failed attempt of the setup"
    assert two.d.sent("drop_dataset") == [], "D was sent no drop"


async def test_tc23_a_new_system_database_skips_the_sweep_across_stores(caplog):
    d, a, files = FakeStore(), FakeStore(), FakeFileStore()
    made = wired(d, files, **{CLIENT_A: a})
    await a.create_dataset(ORPHAN_A)
    with caplog.at_level(logging.WARNING):
        await sweep(made, d, files, SETTINGS)
    assert ORPHAN_A in await a.list_datasets(), "the orphan on A is kept"
    assert a.sent("drop_dataset") == [], "A was sent no drop"
    assert d.sent("drop_dataset") == [], "D was sent no drop"
    assert "no access records" in caplog.text, "the operator is told why"


@pytest.mark.spec("rp-tenancy", "The start-up sweep covers every wired store")
async def test_tc24_a_deletion_is_finished_on_the_store_of_the_tenant(two):
    deleting = await make_deleting(two, "Mons", CLIENT_A)
    before = list(await two.d.list_datasets())
    await sweep(two.tenancy, two.d, two.files, SETTINGS)
    assert deleting not in await two.a.list_datasets(), "dropped from A"
    assert [t.id for t in await two.tenancy.records.tenants()] == [two.tenant.id], (
        "its record is gone"
    )
    assert await two.d.list_datasets() == before, "D is as it was"
    assert two.d.sent("drop_dataset") == [], "D was sent no drop"


async def test_tc25_a_store_that_is_down_stops_the_sweep_before_anything_is_finished(two):
    deleting = await make_deleting(two, "Mons", "default")
    await two.d.create_dataset(ORPHAN_D)
    two.a.on("list_datasets", StoreUnavailable("down"))
    with pytest.raises(StoreUnavailable):
        await sweep(two.tenancy, two.d, two.files, SETTINGS)
    assert {deleting, ORPHAN_D} <= set(await two.d.list_datasets()), "nothing was dropped from D"


async def test_tc42_an_orphan_dropped_meanwhile_does_not_stop_the_sweep(two):
    first, second = "lib-t-" + "1" * 32, "lib-t-" + "2" * 32
    await two.d.create_dataset(first)
    await two.d.create_dataset(second)
    two.d.on("drop_dataset", NotFound("dropped meanwhile"))  # the fake leaves `first` in place
    await sweep(two.tenancy, two.d, two.files, SETTINGS)
    assert two.d.sent("drop_dataset") == [first, second], "the sweep went on to the next orphan"
    assert second not in await two.d.list_datasets(), "the second orphan is gone"


async def test_tc43_a_tenant_database_on_another_store_is_reported_and_left_alone(caplog):
    d, a, files = FakeStore(), FakeStore(), FakeFileStore()
    made = wired(d, files, **{CLIENT_A: a})
    await made.ensure_system_database()
    summary = await made.create("Ghent", library_slots(), CREATOR)  # recorded on default
    name = IRIS.resource_name(summary.id)
    await d.drop_dataset(name)
    await a.create_dataset(name)  # found on A
    before = (len(d.sent("drop_dataset")), len(a.sent("drop_dataset")))
    with caplog.at_level(logging.ERROR):
        await sweep(made, d, files, SETTINGS)
    [logged] = records_of(caplog, "misplaced-tenant")
    found = attributes(logged)
    assert (found["rp.tenant.id"], found["rp.store.name"], found["rp.store.found_name"]) == (
        summary.id,
        "default",
        CLIENT_A,
    ), "the log names the tenant, the recorded store and the one it was found on"
    assert (len(d.sent("drop_dataset")), len(a.sent("drop_dataset"))) == before, "nothing dropped"
    assert name in await a.list_datasets(), "the database on A is left alone"


@pytest.mark.spec("rp-tenancy", confidence="medium")
async def test_pd13_the_sweep_reads_the_records_in_one_query_however_many_tenants_there_are(
    tenancy, store, files, kept
):
    before = len(store.sent("query"))
    await sweep(tenancy, store, files, SETTINGS)
    with_one = len(store.sent("query")) - before
    for label in ("Bruges", "Ypres"):
        await tenancy.create(label, library_slots(), CREATOR)
    before = len(store.sent("query"))

    await sweep(tenancy, store, files, SETTINGS)

    assert len(store.sent("query")) - before == with_one, "three tenants cost what one costs"
