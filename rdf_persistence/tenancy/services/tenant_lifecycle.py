"""Creating and deleting a tenant: its database, bucket, root object and access record (split-the-themes D-3)."""

import logging
from collections.abc import Mapping
from contextlib import suppress
from typing import Any

from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services.schema_structure import LABEL
from rdf_persistence.tenancy.services.access_records import AccessRecords
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary
from rdf_persistence.tenancy.services.tenant_resources import TenantResources, log_step
from rdf_persistence.tenancy.services.tenant_roots import ID_SLOT, TenantRoots
from rdf_persistence.tenancy.services.tenant_routing import (
    DEFAULT_STORE,
    TenantRouting,
    store_name_in,
)
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessions


class TenantLifecycle:
    """Creates and deletes tenants; the access record is written last on create and removed last on delete."""

    def __init__(
        self,
        *,
        store: Store,
        files: FileStore,
        system: str,
        iris: Iris,
        toolkit: Principal,
        sessions: TenantSessions,
        routing: TenantRouting,
        records: AccessRecords,
        roots: TenantRoots,
        resources: TenantResources,
        log: logging.Logger,
    ) -> None:
        """``store`` is the default store, which holds the system database ``system``; ``log`` is the tenancy's logger."""
        self._store = store
        self._files = files
        self._system = system
        self._iris = iris
        self._toolkit = toolkit
        self._sessions = sessions
        self._routing = routing
        self._records = records
        self._roots = roots
        self._resources = resources
        self._log = log

    async def create(
        self,
        label: str,
        root_slots: Mapping[str, Any],
        creator: Principal,
        *,
        store: str = DEFAULT_STORE,
    ) -> TenantSummary:
        """Create a tenant: its database and bucket, its root object, and last its access record.

        The database, its stamp and the root are on the wired store ``store``; the record is always in the
        system database, on ``default``, and names ``store`` unless that is ``default`` (PD-2, PD-7).

        ``root_slots`` are the slots of the tenant's root object, whose ``id`` is the tenant IRI
        minted here and whose ``label`` is the tenant's: the slots may leave it out or repeat it. Its owned parts
        get IRIs from the part template, as on any create, so they leave out their ``id`` too. The record gives
        ``creator`` the settings' ``creator_role`` on the tenant. Both objects are built and
        validated before anything is created, so a refused request leaves nothing (PD-8c). Once the database
        exists, a failure up to the end of the root's write drops the database and, if this call created it,
        the bucket (a failed drop is logged, step ``create-cleanup``, and left to the start-up sweep) and
        raises the original error; a ``Conflict`` from the bucket leaves the other tenant's bucket alone
        (tenant-stores PD-12, PD-14). The record is written after that: if its write fails, the database and
        the bucket stay for the start-up sweep.

        Raises:
            InvalidBody: ``root_slots`` names an ``id``, of the root or of a part, or sets an ``internal`` slot:
                the service assigns those;
                or gives a ``label`` other than ``label``: a tenant has one label (PD-3); or a root
                validator refuses the new root.
            ValueError: ``label`` or ``root_slots`` is not valid (pydantic's ``ValidationError``).
            StoreNotWired: ``store`` is not wired; nothing is drawn or made.
            StoreUnavailable: A wired store could not be listed (an id is free on every store).
        """
        target = self._routing.wired(store)
        if ID_SLOT in root_slots:
            raise InvalidBody("the service assigns the IRI of a new tenant")
        if root_slots.get(LABEL, label) != label:
            raise InvalidBody("the label of a tenant's root is the tenant's")
        tenant = await self._resources.free_tenant()
        name = self._iris.resource_name(tenant)
        record = self._records.new_record(tenant, name, label, creator, store)
        tenant_root = self._roots.new_root(tenant, label, root_slots, creator)
        await target.create_dataset(name)  # a Conflict here made nothing: there is nothing to drop
        log_step(self._log, "create-database", tenant, name)
        bucket_made = False
        try:
            # before the root: a database found with data has its stamp (PD-10)
            await self._resources.stamp(name, store=target)
            await self._files.create_bucket(name)
            bucket_made = True
            log_step(self._log, "create-bucket", tenant, name)
            await self._sessions.add_root(name, tenant, creator, tenant_root, store=target)
        except Exception:
            await self._resources.drop_made(
                tenant, name, target, "create-cleanup", bucket_made=bucket_made
            )
            raise
        await self._sessions.add_root(self._system, tenant, creator, record, store=self._store)
        self._routing.remember(tenant, store)
        log_step(self._log, "create-record", tenant, name)
        return TenantSummary(id=tenant, label=label, state=TenantState.ACTIVE)

    async def delete(self, tenant: str, if_version: str) -> None:
        """Delete the tenant: mark it ``deleting``, drop its database and bucket, remove its record.

        A tenant already ``deleting`` is finished whatever ``if_version`` says, since marking it moved
        the version.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The record is active and is no longer at ``if_version``; nothing changed.
            StoreNotWired: The record names a store this service does not wire; nothing changed.
        """
        record, _ = await self._records.get(tenant)
        self._routing.wired(store_name_in(record))  # refuse before marking (PD-8)
        if record.state == TenantState.ACTIVE:
            record.state = TenantState.DELETING
            await self._records.replaced(tenant, self._toolkit, record, if_version)
        await self.finish_deletion(tenant)

    async def finish_deletion(self, tenant: str) -> None:
        """Drop the database and the bucket the record names, then remove the record.

        The database is dropped from the store the record names; the tenant's cache entry goes last.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The record is not ``deleting``; nothing is dropped.
            StoreNotWired: The record names a store this service does not wire; nothing is dropped.
        """
        async with self._sessions.open(
            self._system, tenant, self._toolkit, store=self._store
        ) as session:
            record, version = await self._records.read(session, tenant)
            if record.state != TenantState.DELETING:
                raise Conflict(f"{tenant} is not deleting: it is {record.state}")
            store = self._routing.wired(store_name_in(record))
            drops = (
                ("drop-database", store.drop_dataset),
                ("drop-bucket", self._files.delete_bucket),
            )
            for step, drop in drops:
                with suppress(NotFound):  # an interrupted attempt already dropped it
                    await drop(record.database_name)
                log_step(self._log, step, tenant, record.database_name)
            await session.remove(record.id, version)
            log_step(self._log, "remove-record", tenant, record.database_name)
        self._routing.forget(tenant)
