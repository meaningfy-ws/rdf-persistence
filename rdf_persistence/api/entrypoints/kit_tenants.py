"""The kit's tenant operations: the store and bucket of a tenant, its sweep, dump and restore (split-the-api-kit D-2).

``ServiceKit`` keeps each public name as a delegate. The part reads the kit's public attributes at each call.
"""

from datetime import timedelta
from typing import TYPE_CHECKING, BinaryIO

from rdf_persistence.access.domain.generated.rp_tenancy import TenantSweepReport
from rdf_persistence.core.domain.exceptions import StoreNotWired
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.tenancy.services import tenant_dump, tenant_sweep
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
    TenantDump,
    TenantSummary,
)
from rdf_persistence.tenancy.services.tenant_routing import DEFAULT_STORE

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class KitTenants:
    """What a consumer's route does with a tenant as a whole; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    async def bucket_of(self, tenant: str) -> str:
        """The tenant's file bucket: the database name its access record stores (PD-6a).

        Raises:
            NotFound: The tenant has no access record.
        """
        record, _ = await self._kit.tenancy.records.get(tenant)
        return record.database_name

    async def store_of(self, tenant: str) -> Store:
        """The store that holds the database of ``tenant``: its default store or a wired one (tenant-stores PD-9).

        Raises:
            NotFound: The tenant has no access record.
            StoreNotWired: The record names a store this service does not wire.
        """
        return await self._kit.tenancy.store_of(tenant)

    async def sweep_tenant(
        self,
        tenant: str,
        *,
        remove: bool = False,
        remove_blobs: bool = False,
        older_than: timedelta = timedelta(hours=1),
    ) -> TenantSweepReport:
        """Find the loaded graphs no commit owns and the blobs no graph names in the active tenant,
        older than ``older_than``; delete the graphs if ``remove`` and the blobs if ``remove_blobs``.

        A dry run by default. Pass ``remove_blobs`` only when every blob key of the tenant is stored
        in ``rp:fileKey``. See ``rdf_persistence.tenancy.services.tenant_sweep.sweep_tenant``.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The tenant is being deleted.
        """
        kit = self._kit
        return await tenant_sweep.sweep_tenant(
            kit.tenancy,
            await kit.store_of(tenant),
            kit.files,
            kit.iris,
            tenant,
            remove=remove,
            remove_blobs=remove_blobs,
            older_than=older_than,
        )

    async def dump_tenant(self, tenant: str, out: BinaryIO) -> TenantDump:
        """Write the active tenant, its graphs and its blobs, to ``out`` as one gzipped tar archive; answers the
        manifest, the archive's first member.

        Stop writes to the tenant for an exact copy: a blob deleted between the listing and its read is left out.
        ``out`` is a synchronous file or buffer: the call writes to it in worker threads, one step at a time, so
        the request loop keeps answering. Route it behind ``require(..., Action.ADMINISTER)``. See
        ``rdf_persistence.tenancy.services.tenant_dump.dump``.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The tenant is being deleted; nothing is written.
        """
        kit = self._kit
        return await tenant_dump.dump(
            kit.tenancy, await kit.store_of(tenant), kit.files, kit.iris, kit.view, tenant, out
        )

    async def restore_tenant(
        self, src: BinaryIO, creator: str, *, store: str | None = None
    ) -> TenantSummary:
        """Create a new tenant, with a new IRI, from the archive ``dump_tenant`` wrote, which ``src`` holds; ``creator``
        (a principal IRI) is granted the creator role in it and no one else is. The new tenant's database is on the
        wired store named ``store``, ``default`` unless given (``None`` is not given).

        The archive must come from a service with the same schema, at any version of its migration chain (an
        older one is migrated to the running version before anything is created), and the same IRI policy, and may hold at most
        ``settings.max_restore_bytes`` once decompressed. Restore only an archive your own deployment wrote, or one
        from a party you trust as much as a tenant creator: the restore checks the archive's structure (its graph
        names, its root, its blob keys), not each object against its shapes, and not the workflow rule: the states
        of the aggregates and their transition records are restored as they were dumped. Nothing is created if it is refused,
        and nothing is left if the restore fails. There is no tenant yet, so ``require`` cannot guard it: verify the
        caller with ``gate.caller``, check it with ``require_tenant_creator``, and pass
        ``caller.principal`` as ``creator``. ``src`` is a synchronous file or buffer: the call reads it in worker
        threads, one step at a time, so the request loop keeps answering. See ``rdf_persistence.tenancy.services.tenant_dump.restore``.

        Raises:
            InvalidBody: The archive is not a dump this service can restore, or is larger than
                ``max_restore_bytes`` decompressed.
            Conflict: The new tenant's id was taken at the same moment; retry the call.
            PersistenceError: The store or the object store failed, or a start-up sweep dropped the new
                database or bucket meanwhile, or ``store`` is not wired (``StoreNotWired``); nothing is left, except that a failed write of the access record
                leaves an unnamed database and bucket for the start-up sweep.
        """
        kit = self._kit
        store = DEFAULT_STORE if store is None else store
        if store not in kit.tenancy.stores():  # before anything reads ``src``
            raise StoreNotWired(f"the store {store!r} is not wired: {sorted(kit.tenancy.stores())}")
        return await tenant_dump.restore(
            kit.tenancy,
            kit.iris,
            kit.view,
            src,
            Principal(id=creator),
            max_bytes=kit.max_restore_bytes,
            chains=kit.chains,
            store=store,
            limits=kit.toolkit.limits,
        )
