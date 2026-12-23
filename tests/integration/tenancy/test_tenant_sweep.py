"""The live-tenant sweep and the removal with blobs against real Fuseki and Garage (live-tenant-sweep 5.2).

The graphs and blobs are real; time is the sweep's injected clock, set ahead of the real one, so
nothing waits. A blob is stamped by the object store's clock, so the young-blob case stays in the
unit tests; here an old marker and a young marker are told apart by their own times.
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from rdflib import URIRef

from rdf_persistence.api.services.file_removal import remove_with_files
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.tenancy.services.tenant_sweep import sweep_tenant
from tests.fixtures.library.domain.generated.scans import Scan
from tests.integration.tenancy.file_stores import FAKE_FILES_ONLY
from tests.tenancy_world import CREATOR, TURTLE
from tests.toy import SETTINGS, library_slots, toy_mapper
from tests.toy_service import SCAN_BODY

pytestmark = pytest.mark.spec("rp-tenancy", "Orphans inside a live tenant are removed")

HOUR = timedelta(hours=1)


class Shelf:
    """A tenant on the real stores, with helpers that write at a chosen time."""

    def __init__(self, tenancy: Tenancy, store, files, tenant: str, database: str) -> None:
        self.tenancy, self.store, self.files = tenancy, store, files
        self.tenant, self.database = tenant, database
        self.iris = Iris(SETTINGS)

    def session(self, at: datetime):
        return open_session(
            self.store,
            database=self.database,
            tenant_iri=self.tenant,
            principal=CREATOR,
            clock=lambda: at,
            iris=self.iris,
        )

    def new(self, folder: str) -> str:
        return f"{self.tenant}/{folder}/{uuid4()}"

    async def load(self, aggregate: str, at: datetime) -> URIRef:
        async with self.session(at) as opened:
            return await opened.load_graph(aggregate, TURTLE, rdf_format=RdfFormat.TURTLE)

    async def commit_book(self, aggregate: str, loaded: list[URIRef]) -> None:
        async with self.session(datetime.now(UTC)) as opened:
            await opened.add_graph(aggregate, [], loaded_graphs=loaded)

    async def commit_scan(self, key: str) -> tuple[str, str]:
        """Store a scan naming ``key`` through the mapper; its IRI and version."""
        iri = self.new("scans")
        async with self.tenancy.tenant_session(self.tenant, CREATOR) as opened:
            work = UnitOfWork(opened, toy_mapper())
            work.add(Scan.model_validate({**SCAN_BODY, "id": iri, "file_key": key}))
            await work.commit()
            return iri, (await opened.get_graph(iri))[2]

    async def blob(self, key: str) -> None:
        await self.files.put(self.database, key, b"bytes")

    async def blobs(self) -> list[str]:
        return [b.file_key for b in await self.files.list_blobs(self.database)]

    async def holds(self, graph: URIRef) -> bool:
        asked = await self.store.query(self.database, f"ASK {{ GRAPH <{graph}> {{ ?s ?p ?o }} }}")
        return bool(asked.askAnswer)


@pytest.fixture
async def shelf(tenancy, store, files) -> Shelf:
    tenant = (await tenancy.create("Ghent", library_slots(), CREATOR)).id
    access, _ = await tenancy.records.get(tenant)
    return Shelf(tenancy, store, files, tenant, access.database_name)


async def test_the_sweep_gives_the_worked_examples_outcome_on_real_stores(shelf):
    now = datetime.now(UTC)
    book = shelf.new("books")
    g1, g2 = await shelf.load(book, now), await shelf.load(book, now)
    g3 = await shelf.load(book, now + 90 * timedelta(minutes=1))  # young at the sweep's clock
    await shelf.commit_book(book, [g1])
    await shelf.commit_scan("k1")  # its file_key is what keeps the blob (a plain literal read back)
    await shelf.blob("k1")
    await shelf.blob("k2")
    clock = lambda: now + 2 * HOUR  # noqa: E731  the cutoff is then now + 1 h: the blobs are old
    sweep = lambda **kw: sweep_tenant(  # noqa: E731
        shelf.tenancy, shelf.store, shelf.files, shelf.iris, shelf.tenant, clock=clock, **kw
    )

    dry = await sweep()
    assert (dry.loaded_graphs, dry.blobs) == ([str(g2)], ["k2"]), "found"
    assert not dry.removed_loaded_graphs, "a dry run removes no loaded graph"
    assert not dry.removed_blobs, "a dry run removes no blob"
    assert await shelf.blobs() == ["k1", "k2"], "a dry run changes nothing"

    graphs_only = await sweep(remove=True)
    assert graphs_only.removed_loaded_graphs, "graphs only removes the loaded graphs"
    assert not graphs_only.removed_blobs, "graphs only removes no blob"
    assert not await shelf.holds(g2), "the orphan graph goes with remove"
    assert await shelf.blobs() == ["k1", "k2"], "but the blobs stay without remove_blobs"

    both = await sweep(remove=True, remove_blobs=True)
    assert both.removed_blobs, "both removes the blobs"
    assert both.blobs == ["k2"], "both keeps the younger blob"
    assert await shelf.blobs() == ["k1"], "the orphan blob goes; the named blob stays"
    assert await shelf.holds(g1), "committed and young graphs stay"
    assert await shelf.holds(g3), "committed and young graphs stay"


@pytest.mark.spec(
    "rp-tenancy", "A file aggregate can be removed with its blobs", "a shared blob stays"
)
async def test_removing_with_files_deletes_only_the_keys_no_other_aggregate_names(shelf):
    own, own_version = await shelf.commit_scan("own")
    (shared, shared_version), _ = (
        await shelf.commit_scan("shared"),
        await shelf.commit_scan("shared"),
    )
    for key in ("own", "shared"):
        await shelf.blob(key)
    remove = lambda iri, version: remove_with_files(  # noqa: E731
        shelf.tenancy, shelf.files, shelf.tenant, CREATOR, iri, version, toy_mapper(), guard=None
    )

    await remove(own, own_version)
    assert await shelf.blobs() == ["shared"], "the blob only the removed scan named is gone"
    await remove(shared, shared_version)
    assert await shelf.blobs() == ["shared"], "a key another scan still names stays"


@pytest.mark.spec(
    "rp-tenancy",
    "Orphans inside a live tenant are removed",
    "a root load is swept only when no commit owns it",
)
@FAKE_FILES_ONLY
async def test_it02_a_root_load_is_swept_only_when_no_commit_owns_it(shelf):
    now = datetime.now(UTC)
    kept, orphan = await shelf.load(shelf.tenant, now), await shelf.load(shelf.tenant, now)
    async with shelf.session(now) as opened:
        graph, _, version = await opened.get_graph(shelf.tenant)
        await opened.replace_graph(shelf.tenant, list(graph), version, loaded_graphs=[kept])
    report = await sweep_tenant(
        shelf.tenancy,
        shelf.store,
        shelf.files,
        shelf.iris,
        shelf.tenant,
        clock=lambda: now + 2 * HOUR,
        remove=True,
    )
    assert report.loaded_graphs == [str(orphan)], "the report names the orphan load"
    assert not await shelf.holds(orphan), "the orphan load is gone"
    assert await shelf.holds(kept), "the load a commit owns is kept"
    async with shelf.session(now) as opened:
        assert await opened.loaded_graphs(shelf.tenant) == [kept], "only the kept load remains"
