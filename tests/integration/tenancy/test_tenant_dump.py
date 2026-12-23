"""Dump and restore of a tenant against real Fuseki and Garage (tenant-dump-restore 4.1: IT-01 = TC-10, IT-02 = TC-17).

The tenant ``T`` (Ghent) has a book ``B``, a graph ``g`` loaded for ``B``, a graph ``r`` loaded for the root and a scan
``S`` with one blob. The file store is the fake or Garage, as everywhere in the tenancy tests.
"""

import io
from collections.abc import AsyncIterator
from types import SimpleNamespace

import pytest
from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantDump
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.tenancy.services.tenant_dump import dump, restore
from rdf_persistence.testkit import assert_isomorphic
from tests.dump_helpers import (
    BASE_STAMPS,
    BLOB_BYTES,
    MANIFEST,
    MAX_BYTES,
    RESTORER,
    TOY_CHAINS,
    VIEW,
    edited,
    iris_of,
    moved,
)
from tests.fixtures.library.domain.generated.books import Book
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.fixtures.library.domain.generated.scans import Scan
from tests.tenancy_world import BOOK_TYPE, CREATOR, TURTLE
from tests.toy import SETTINGS, dune, library_slots, toy_mapper, toy_rules
from tests.toy_service import SCAN_BODY, drop_buckets, drop_databases

pytestmark = pytest.mark.spec(
    "rp-tenancy", "A restore refuses a dump it cannot trust", "another schema version"
)

SCAN_TYPE = "scan"


@pytest.fixture
async def tenancy(store, files, settings) -> AsyncIterator[Tenancy]:
    """The tenancy of the conftest, its tenants stamped as the toy kit stamps them: a dump of an unstamped one has no version."""
    made = Tenancy(
        store,
        files,
        settings,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        stamps=BASE_STAMPS,
    )
    await made.ensure_system_database()
    yield made
    await drop_databases(store, settings.prefix)
    await drop_buckets(files, settings.prefix)


@pytest.fixture
async def world(tenancy, store, files) -> SimpleNamespace:
    """``T`` with ``B``, ``g``, ``r`` and ``S`` (blob ``k1``) on the real stores."""
    iris = iris_of(SETTINGS)
    tenant = (await tenancy.create("Ghent", library_slots(), CREATOR)).id
    record, _ = await tenancy.records.get(tenant)
    world = SimpleNamespace(
        tenancy=tenancy,
        store=store,
        files=files,
        iris=iris,
        tenant=tenant,
        database=record.database_name,
        book=str(iris.mint_aggregate(tenant, BOOK_TYPE, "books")),
        scan=str(iris.mint_aggregate(tenant, SCAN_TYPE, "scans")),
    )
    world.session = lambda: open_session(
        store, database=world.database, tenant_iri=tenant, principal=CREATOR, iris=iris
    )
    async with world.session() as opened:
        world.g = await opened.load_graph(world.book, TURTLE, rdf_format=RdfFormat.TURTLE)
        world.r = await opened.load_graph(tenant, TURTLE, rdf_format=RdfFormat.TURTLE)
        triples = toy_mapper().to_triples(dune(world.book))
        await opened.add_graph(world.book, triples, loaded_graphs=[world.g])
        graph, _, version = await opened.get_graph(tenant)
        await opened.replace_graph(tenant, list(graph), version, loaded_graphs=[world.r])
    async with tenancy.tenant_session(tenant, CREATOR) as opened:
        work = UnitOfWork(opened, toy_mapper())
        work.add(Scan.model_validate({**SCAN_BODY, "id": world.scan, "file_key": "k1"}))
        await work.commit()
    await files.put(world.database, "k1", BLOB_BYTES)
    return world


async def stores_state(world: SimpleNamespace) -> tuple:
    """Everything a restore may create: the databases, the buckets and the tenants with a record."""
    return (
        sorted(await world.store.list_datasets()),
        await world.files.list_buckets(""),
        [t.id for t in await world.tenancy.records.tenants()],
    )


async def read_book(world: SimpleNamespace, tenant: str, iri: str, who) -> Book:
    async with world.tenancy.tenant_session(tenant, who) as opened:
        return await UnitOfWork(opened, toy_mapper()).get(Book, iri)


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant can be dumped and restored into a new tenant",
    "a restored tenant answers like the original",
)
async def test_it01_a_tenant_restored_from_its_dump_answers_like_the_original(world):
    out = io.BytesIO()
    await dump(world.tenancy, world.store, world.files, world.iris, VIEW, world.tenant, out)
    summary = await restore(
        world.tenancy,
        world.iris,
        VIEW,
        io.BytesIO(out.getvalue()),
        RESTORER,
        max_bytes=MAX_BYTES,
        chains=TOY_CHAINS,
    )

    new = summary.id
    assert new != world.tenant, "a new tenant"
    assert summary.label == "Ghent", "the original's label"
    book_new = moved(world, world.book, new)
    original = await read_book(world, world.tenant, world.book, CREATOR)
    copied_book = await read_book(world, new, book_new, RESTORER)
    assert copied_book.id == book_new, "the restored book has the new id"
    assert copied_book.model_dump(exclude={"id", "chapters"}) == original.model_dump(
        exclude={"id", "chapters"}
    ), "the same slot values"
    async with world.tenancy.tenant_session(new, RESTORER) as opened, world.session() as old:
        for owner, load in ((world.book, world.g), (world.tenant, world.r)):
            owner_new, load_new = moved(world, owner, new), moved(world, str(load), new)
            assert await opened.loaded_graphs(owner_new) == [URIRef(load_new)], (
                "the restored tenant lists the loaded graph"
            )
            copied = await opened.loaded_graph(owner_new, load_new)
            assert_isomorphic(copied, await old.loaded_graph(owner, str(load)))
    record, _ = await world.tenancy.records.get(new)
    assert await world.files.get(record.database_name, "k1") == BLOB_BYTES, "byte for byte"


async def test_it02_a_dump_of_another_schema_version_is_refused_and_creates_nothing(world):
    def other_version(payload: bytes) -> bytes:
        found = TenantDump.model_validate_json(payload)
        return found.model_copy(update={"schema_version": "1.0.0"}).model_dump_json().encode()

    out = io.BytesIO()
    await dump(world.tenancy, world.store, world.files, world.iris, VIEW, world.tenant, out)
    data = edited(out.getvalue(), MANIFEST, other_version)
    before = await stores_state(world)

    with pytest.raises(InvalidBody) as caught:
        await restore(
            world.tenancy,
            world.iris,
            VIEW,
            io.BytesIO(data),
            RESTORER,
            max_bytes=MAX_BYTES,
            chains=TOY_CHAINS,
        )

    assert "1.0.0" in str(caught.value), "the dump's version"
    assert "'1'" in str(caught.value), "the version the service has"
    assert await stores_state(world) == before, "no database, bucket or record created"
