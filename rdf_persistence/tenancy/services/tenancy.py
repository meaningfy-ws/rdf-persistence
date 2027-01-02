"""Tenancy: each tenant has its own database and bucket, and an access record in the system database (PD-6a, PD-8, PD-9).

Creating a tenant writes the access record last, so a crash leaves only a database or a bucket that no
record names, which the sweep removes; a retry creates a new tenant. Deleting marks the record
``deleting`` first, so the tenant answers as if it did not exist from then on, then drops the database and
the bucket and removes the record; any later attempt, or the sweep, finishes what a crash interrupted.
Work the toolkit does on its own behalf is attributed to ``{base}toolkit``.
"""

import logging
from collections.abc import AsyncIterable, AsyncIterator, Callable, Iterable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from pydantic import BaseModel
from rdflib import Dataset, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.core.domain.exceptions import TenantBehind
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.domain.layout import stamps_graph_iri
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_scope import SessionInvariants
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.tenancy.services.access_records import (
    ASK_RECORDS as ASK_RECORDS,
)
from rdf_persistence.tenancy.services.access_records import (
    CONSTRUCT_RECORDS as CONSTRUCT_RECORDS,
)
from rdf_persistence.tenancy.services.access_records import (
    RECORD_DESCRIPTION as RECORD_DESCRIPTION,
)
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary
from rdf_persistence.tenancy.services.tenancy_wiring import wire_parts
from rdf_persistence.tenancy.services.tenant_resources import (
    MAX_TENANT_CLASH_DRAWS as MAX_TENANT_CLASH_DRAWS,
)
from rdf_persistence.tenancy.services.tenant_roots import ID_SLOT as ID_SLOT
from rdf_persistence.tenancy.services.tenant_routing import DEFAULT_STORE, store_name_in
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessionOptions

log = logging.getLogger(__name__)

# A consumer's rule on a tenant write: it refuses by raising ``InvalidBody`` (422, the message is the detail) and
# returns otherwise. Run in order before the write; the first refusal stops it and nothing is written.
GrantValidator = Callable[[GrantSet, GrantSet, Principal], None]  # old, new, who
RootValidator = Callable[[BaseModel | None, BaseModel, Principal], None]  # old: None on create


class Tenancy:
    """Creates, reads and deletes tenants: their databases, buckets and access records (``records``)."""

    def __init__(
        self,
        store: Store,
        files: FileStore,
        settings: ServiceSettings,
        *,
        mapper: Mapper,
        root_class: type[BaseModel],
        access_class: type[TenantAccess],
        rules: AccessRules,
        iris: Iris | None = None,
        invariants: SessionInvariants = SessionInvariants(),
        sessions: TenantSessionOptions = TenantSessionOptions(),
        grant_validators: Sequence[GrantValidator] = (),
        root_validators: Sequence[RootValidator] = (),
        stamps: Sequence[tuple[str, str]] = (),
        stores: Mapping[str, Store] = {},
    ) -> None:
        """``store`` is the ``default`` store, which holds the system database; ``stores`` are the others by name.

        ``invariants`` and ``sessions`` are given to every session (dependent-aggregates PD-2, PD-6, D-9);
        the unique keys are derived from ``mapper``, so ``invariants`` carries none or the schema's own.

        Raises:
            ValueError: A name is ``default`` or one a record's ``store_name`` refuses, or one ``Store`` object is wired
                under two names (the default one included); or ``invariants`` has other keys than the mapper's.
            InvalidIri: The IRIs of a root class can be the comment activity graph, or are activities under the
                ``activity_template`` both for the application and for a tenant.
        """
        self._behind: frozenset[str] = frozenset()  # whose migration failed at start-up (PD-11)
        self._settings = settings
        parts = wire_parts(
            store,
            files,
            settings,
            mapper=mapper,
            root_class=root_class,
            access_class=access_class,
            rules=rules,
            iris=iris,
            invariants=invariants,
            sessions=sessions,
            grant_validators=grant_validators,
            root_validators=root_validators,
            stamps=stamps,
            stores=stores,
            tenant_session=self.tenant_session,
            log=log,
        )
        self._iris, self._system, self._toolkit = parts.iris, parts.system, parts.toolkit
        self._routing, self._sessions, self.records = parts.routing, parts.sessions, parts.records
        self._application, self._roots = parts.application, parts.roots
        self._resources, self._lifecycle = parts.resources, parts.lifecycle
        self._restore = parts.restore

    def tenant_session(
        self,
        tenant: str,
        principal: Principal,
        *,
        may_read: Callable[[str], bool] | None = None,
        guard: ScopeGuard | None = None,
    ) -> AbstractAsyncContextManager[Session]:
        """A session on the database of ``tenant`` for ``principal``; it refuses application classes (PD-6).

        The session is on the store that holds the tenant's database, found on entry (``store_of``).
        ``may_read`` is kept on the session as ``Session.may_read`` (aggregate-validators PD-4).
        ``guard`` is the caller's check; none: system reach, every read and write allowed. Give one, not both.

        Raises:
            TenantBehind: The tenant's migration failed at start-up (``behind``); raised here, at the call.
            NotFound: On entry: the tenant has no access record.
            StoreNotWired: On entry: the record names a store this service does not wire.
        """
        if tenant in self.behind:
            raise TenantBehind(f"the tenant {tenant} is behind its schema: its migration failed")
        return self._routed_session(tenant, principal, may_read, guard)

    @asynccontextmanager
    async def _routed_session(
        self,
        tenant: str,
        principal: Principal,
        may_read: Callable[[str], bool] | None,
        guard: ScopeGuard | None,
    ) -> AsyncIterator[Session]:
        """The tenant's session on its own store; ``NotFound`` and ``StoreNotWired`` come on entry."""
        store = await self.store_of(tenant)
        async with self._sessions.open(
            self._iris.resource_name(tenant),
            tenant,
            principal,
            self._application.types,
            store=store,
            may_read=may_read,
            guard=guard,
        ) as session:
            yield session

    def application_session(
        self, principal: Principal, *, guard: ScopeGuard | None = None
    ) -> AbstractAsyncContextManager[Session]:
        """A session on the application database for ``principal``; it takes application classes only (PD-7)."""
        return self._application.session(principal, guard=guard)

    def application_iri(self, cls: type[BaseModel]) -> str:
        """A new aggregate IRI of the application for the application class ``cls``."""
        return self._application.iri(cls)

    @property
    def system_database(self) -> str:
        """The name of the system database."""
        return self._system

    @property
    def application_database(self) -> str | None:
        """The name of the application database; None when the schema declares no application class."""
        return self._application.name

    @property
    def toolkit(self) -> Principal:
        """The principal the toolkit acts as on its own behalf (the relay's)."""
        return self._toolkit

    @property
    def application(self) -> str:
        """The IRI of the application, the tenant of the application database's activities."""
        return str(self._iris.application)

    @property
    def behind(self) -> frozenset[str]:
        """The tenants whose migration failed at start-up: their requests for data are refused (PD-11)."""
        return self._behind

    def set_aside(self, tenants: Iterable[str]) -> None:
        """Replace the set of tenants set aside by ``tenants``; the one writer of ``behind`` (PD-24.4)."""
        self._behind = frozenset(tenants)

    @property
    def stamps_graph(self) -> URIRef:
        """The graph of each database that records the schema versions its data follows (PD-2)."""
        return stamps_graph_iri(self._settings.base)

    def database_of(self, tenant: str) -> str:
        """The name of the database of ``tenant``."""
        return self._iris.resource_name(tenant)

    def registry_of(self, tenant: str) -> URIRef:
        """The graph that lists the graphs of the database of ``tenant``, or of ``application``."""
        return self._iris.registry(tenant)

    def stores(self) -> dict[str, Store]:
        """Every wired store by name, the ``default`` one first."""
        return self._routing.stores()

    async def store_name_of(self, tenant: str) -> str:
        """The name of the store that holds the database of ``tenant``: from the cache, else from its record.

        Raises:
            NotFound: The tenant has no access record.
        """
        name = self._routing.known_name(tenant)
        if name is None:
            record, _ = await self.records.get(tenant)
            name = store_name_in(record)
            self._routing.remember(tenant, name)
        return name

    async def store_of(self, tenant: str) -> Store:
        """The store that holds the database of ``tenant``.

        Raises:
            NotFound: The tenant has no access record.
            StoreNotWired: The record names a store this service does not wire.
        """
        return self._routing.wired(await self.store_name_of(tenant))

    async def has_access_records(self) -> bool:
        """True when any graph of the system database holds an access record, found by type and not through the IRI policy."""
        return await self.records.has_access_records()

    async def ensure_system_database(self) -> bool:
        """Create the system database unless it exists (start-up); True only if this call created it."""
        return await self._resources.ensure_system_database()

    async def ensure_application_database(self) -> bool:
        """Create the application database unless it exists (start-up); True only if this call created it."""
        return await self._resources.ensure_application_database()

    async def create(
        self,
        label: str,
        root_slots: Mapping[str, Any],
        creator: Principal,
        *,
        store: str = DEFAULT_STORE,
    ) -> TenantSummary:
        """Create a tenant: its database and bucket, its root object, and last its access record."""
        return await self._lifecycle.create(label, root_slots, creator, store=store)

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
        ``blobs``, and last its access record, which grants ``creator`` the creator role (tenant-dump-restore PD-6, PD-13)."""
        return await self._restore.restore(parsed, source_tenant_id, blobs, creator, store=store)

    async def rename(
        self,
        tenant: str,
        label: str,
        if_version: str,
        principal: Principal,
        *,
        may_read: Callable[[str], bool] | None = None,
        guard: ScopeGuard | None = None,
    ) -> str:
        """Give the tenant a new label, in its root and in its access record, whose description follows; answers the record's new version."""
        return await self._roots.rename(
            tenant, label, if_version, principal, may_read=may_read, guard=guard
        )

    async def vet_root(self, tenant: str, triples: Iterable[Triple], principal: Principal) -> None:
        """Refuse a replacement body of the tenant's root that gives the tenant another label than its record has (PD-3), or that a root validator refuses."""
        await self._roots.vet_root(tenant, triples, principal)

    async def delete(self, tenant: str, if_version: str) -> None:
        """Delete the tenant: mark it ``deleting``, drop its database and bucket, remove its record."""
        await self._lifecycle.delete(tenant, if_version)

    async def finish_deletion(self, tenant: str) -> None:
        """Drop the database and the bucket the record names, then remove the record."""
        await self._lifecycle.finish_deletion(tenant)
