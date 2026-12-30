"""The databases and buckets a tenant lives in: drawing a free tenant, stamping, making and dropping them (split-the-themes D-3)."""

import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence

from rdflib import URIRef

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import Conflict, NotFound, PersistenceError
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.migration_stamps import stamp_if_none
from rdf_persistence.persistence.services.decoding import traceable
from rdf_persistence.persistence.services.store import Store

MAX_TENANT_CLASH_DRAWS = 5  # PD-5


def log_step(log: logging.Logger, step: str, tenant: str, resource: str) -> None:
    """One step of creating or dropping a tenant's resources, as data an operator can query."""
    log.info(
        "changed a resource of a tenant",
        extra=log_extra(LogContext(step=step, tenant_id=tenant, resource=resource)),
    )


class TenantResources:
    """Makes, stamps and drops the databases and buckets of tenants, and draws their ids."""

    def __init__(
        self,
        *,
        store: Store,
        files: FileStore,
        system: str,
        iris: Iris,
        stores: Mapping[str, Store],
        stamps: Sequence[tuple[str, str]],
        stamps_graph: URIRef,
        has_record: Callable[[str], Awaitable[bool]],
        application_name: str | None,
        log: logging.Logger,
    ) -> None:
        """``store`` is the default store; ``stores`` are all the wired ones; ``stamps`` are the (schema id,
        current version) pairs written to a new database (PD-10); ``log`` is the tenancy's logger."""
        self._store = store
        self._files = files
        self._system = system
        self._iris = iris
        self._stores = stores
        self._stamps = tuple(stamps)
        self._stamps_graph = stamps_graph
        self._has_record = has_record
        self._application_name = application_name
        self._log = log

    async def stamp(self, database: str, *, store: Store) -> None:
        """Stamp ``database`` of ``store``, which this call just created, with every pair of ``stamps`` (PD-10)."""
        for schema_id, version in self._stamps:
            await stamp_if_none(store, database, self._stamps_graph, schema_id, version)

    async def ensure_dataset(self, name: str) -> bool:
        """Create the database ``name`` unless it exists; True only if this call's own create succeeded."""
        if name in await self._store.list_datasets():
            return False
        try:
            await self._store.create_dataset(name)
        except Conflict:  # another worker created it first
            return False
        await self.stamp(name, store=self._store)
        return True

    async def ensure_system_database(self) -> bool:
        """Create the system database unless it exists (start-up); True only if this call created it."""
        return await self.ensure_dataset(self._system)

    async def ensure_application_database(self) -> bool:
        """Create the application database unless it exists (start-up); True only if this call created it.

        False, with no store call, when the schema declares no application class (PD-8).
        """
        if self._application_name is None:
            return False
        # stamped when created
        return await self.ensure_dataset(self._application_name)

    async def free_tenant(self) -> str:
        """A fresh tenant IRI whose access record and resource name nothing uses (PD-5).

        Raises:
            PersistenceError: Every one of ``MAX_TENANT_CLASH_DRAWS`` draws clashed.
        """
        datasets: set[str] = set()
        for store in self._stores.values():  # an id is free on every store (DEC-7)
            datasets.update(await store.list_datasets())
        for _ in range(MAX_TENANT_CLASH_DRAWS):
            tenant = str(self._iris.mint_tenant())
            if self._iris.resource_name(tenant) not in datasets and not (
                self._system in datasets and await self._has_record(tenant)
            ):
                return tenant
        raise PersistenceError("no free tenant id")

    async def drop_made(
        self, tenant: str, name: str, store: Store, step: str, *, bucket_made: bool
    ) -> None:
        """Best effort: drop what a failed create or restore made, the database from ``store``, the bucket only
        if this call created it (another tenant's bucket of the same name is not ours to drop, PD-14).

        What stays, a failed drop, is logged under ``step`` and left to the start-up sweep.
        """
        drops = [store.drop_dataset, *([self._files.delete_bucket] if bucket_made else [])]
        for drop in drops:
            try:
                await drop(name)
            except NotFound:  # already dropped
                pass
            except Exception as error:  # noqa: BLE001 -- best-effort rollback: a failed drop is logged and left to the sweep
                self._log.warning(
                    "a failed step could not drop what it made; left to the sweep",
                    exc_info=traceable(error),
                    extra=log_extra(
                        LogContext(
                            step=step,
                            tenant_id=tenant,
                            resource=name,
                            error_type=error_type(error),
                        )
                    ),
                )
