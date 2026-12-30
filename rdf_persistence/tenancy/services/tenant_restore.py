"""Restoring a tenant from a dump: a new tenant whose database holds the dumped quads (split-the-themes D-3)."""

import logging
from collections.abc import AsyncIterable, Sequence

import anyio.to_thread
from icontract import ensure
from rdflib import Dataset, URIRef
from rdflib.graph import DATASET_DEFAULT_GRAPH_ID

from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.core.domain.exceptions import InvalidBody, PersistenceError
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import N_QUADS
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.domain.layout import comment_activities, stamps_graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.migration_stamps import stamp_problems
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.tenancy.services.access_records import AccessRecords
from rdf_persistence.tenancy.services.application_database import ApplicationDatabase
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary
from rdf_persistence.tenancy.services.tenant_move import check_graphs, rewrite
from rdf_persistence.tenancy.services.tenant_resources import TenantResources, log_step
from rdf_persistence.tenancy.services.tenant_roots import TenantRoots
from rdf_persistence.tenancy.services.tenant_routing import DEFAULT_STORE, TenantRouting
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessions


class TenantRestore:
    """Creates a new tenant out of a dump."""

    def __init__(
        self,
        *,
        store: Store,
        files: FileStore,
        system: str,
        iris: Iris,
        base: str,
        stamps: Sequence[tuple[str, str]],
        stamps_graph: URIRef,
        sessions: TenantSessions,
        routing: TenantRouting,
        records: AccessRecords,
        roots: TenantRoots,
        application: ApplicationDatabase,
        resources: TenantResources,
        log: logging.Logger,
    ) -> None:
        """``store`` is the default store, which holds the system database ``system``; ``base`` is the
        settings' base IRI; ``stamps`` the pairs the stamps graph must hold; ``log`` the tenancy's logger."""
        self._store = store
        self._files = files
        self._system = system
        self._iris = iris
        self._base = base
        self._stamps = tuple(stamps)
        self._stamps_graph = stamps_graph
        self._sessions = sessions
        self._routing = routing
        self._records = records
        self._roots = roots
        self._application = application
        self._resources = resources
        self._log = log

    async def restore(
        self,
        parsed: Dataset,
        source_tenant_id: str,
        blobs: AsyncIterable[tuple[str, bytes]],
        creator: Principal,
        *,
        store: str = DEFAULT_STORE,
    ) -> TenantSummary:
        """Create a new tenant out of a dump: its database holding the quads of ``parsed``, its bucket holding
        ``blobs``, and last its access record, which grants ``creator`` the creator role (tenant-dump-restore PD-6, PD-13).

        The database is on the wired store ``store`` (the import, the vanished check and the cleanup too); the
        record is on ``default`` and names ``store`` unless that is ``default`` (tenant-stores PD-7).

        ``parsed`` holds the dumped tenant ``source_tenant_id``'s quads. This draws the new tenant, moves the quads
        to it (``tenant_move.rewrite``), refuses graphs the IRI policy does not mint for it and a root that does not
        decode or that a root validator refuses, all before anything is created. The new tenant's label is the
        root's. ``blobs`` is read one item at a time, as each is put. Once the database exists, any failure up to
        the vanished check (``blobs`` raising, or a cancellation, included) drops the database and, if this call created it, the bucket as
        far as it can (a failed drop is logged, step ``restore-cleanup``, and left to the start-up sweep) and raises
        the original error. The
        record is written after that: if its write fails, the database and the bucket stay for the start-up sweep.

        Raises:
            InvalidBody: A quad is in the default graph or a foreign graph, the stamps graph does not hold
                exactly the versions the service runs, a subject is typed with an application
                class, or the root does not decode or a root validator refuses it; or ``blobs`` raises it.
            Conflict: The drawn tenant id was taken between the draw and the create; retry.
            PersistenceError: No free tenant id, or the new database or bucket was dropped (a start-up sweep
                elsewhere) before the record.
            StoreNotWired: ``store`` is not wired; nothing is drawn or made.
        """
        target = self._routing.wired(store)
        tenant = await self._resources.free_tenant()
        data = await anyio.to_thread.run_sync(
            _moved,
            parsed,
            self._base,
            source_tenant_id,
            self._iris.tenant_id_of(tenant),
            tenant,
            self._iris,
        )
        self.refuse_other_stamps(data)
        # the scan visits every typed subject of the dataset: a worker thread, not the loop
        await anyio.to_thread.run_sync(self._application.refuse_objects, data)
        label = self._roots.vet_restored_root(tenant, data.graph(self._iris.meta(tenant)), creator)
        name = self._iris.resource_name(tenant)
        record = self._records.new_record(tenant, name, label, creator, store)
        await target.create_dataset(name)
        log_step(self._log, "create-database", tenant, name)
        bucket_made = False
        try:
            await self._files.create_bucket(name)
            bucket_made = True
            log_step(self._log, "create-bucket", tenant, name)
            await target.import_quads(name, await anyio.to_thread.run_sync(_nquads, data))
            async for key, payload in blobs:
                await self._files.put(name, key, payload)
            if (
                name not in await target.list_datasets()
                or name not in await self._files.list_buckets(name)
            ):
                raise PersistenceError(
                    "the new tenant's database or bucket vanished during the restore"
                )
        except BaseException:  # a cancellation too; shielded, a cancelled scope refuses awaits
            with anyio.CancelScope(shield=True):
                await self._resources.drop_made(
                    tenant, name, target, "restore-cleanup", bucket_made=bucket_made
                )
            raise
        await self._sessions.add_root(self._system, tenant, creator, record, store=self._store)
        self._routing.remember(tenant, store)
        log_step(self._log, "create-record", tenant, name)
        return TenantSummary(id=tenant, label=label, state=TenantState.ACTIVE)

    def refuse_other_stamps(self, data: Dataset) -> None:
        """Refuse a dump whose stamps graph is not exactly one stamp per configured pair (PD-24.1).

        The restored database must follow the versions this service runs, and the runner trusts the graph: no
        other version, schema or statement may come in with it. A dump of an older version is migrated first
        (``migrate_dataset``, called by ``tenant_dump.restore``), so it passes here.
        """
        wanted = {schema: (version,) for schema, version in self._stamps}
        if problems := stamp_problems(data.graph(self._stamps_graph), wanted):
            raise InvalidBody(
                f"the dump's stamps graph is not the versions this service runs: {problems}"
            )


def _only_minted_graphs(result: Dataset, tenant: str, iris: Iris) -> bool:
    """No quad in the default graph; every graph is one the IRI policy mints for ``tenant``, or the stamps graph."""
    fixed = {
        iris.meta(tenant),
        iris.registry(tenant),
        iris.provenance(tenant),
        comment_activities(iris.provenance(tenant)),
        stamps_graph_iri(iris.settings.base),
    }
    return all(
        graph != str(DATASET_DEFAULT_GRAPH_ID)
        and (
            URIRef(graph) in fixed
            or iris.is_aggregate_graph(tenant, graph)
            or iris.is_loaded_graph(tenant, graph)
        )
        for graph in {str(graph) for *_, graph in result.quads()}
    )


@ensure(
    _only_minted_graphs,
    description="INV-4: a moved dump holds only graphs minted for the new tenant",
    enabled=True,
)
def _moved(
    parsed: Dataset, base: str, source_id: str, new_id: str, tenant: str, iris: Iris
) -> Dataset:
    """``parsed`` moved to the new tenant and its graphs checked; runs in a worker thread (D-3)."""
    data = rewrite(parsed, base, source_id, new_id)
    check_graphs(data, tenant, iris)
    return data


def _nquads(data: Dataset) -> bytes:
    """The quads of ``data`` as N-Quads bytes; runs in a worker thread (D-3)."""
    return data.serialize(format=N_QUADS).encode()
