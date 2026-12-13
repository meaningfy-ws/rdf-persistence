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
from functools import partial
from typing import Any

from pydantic import BaseModel
from rdflib import Dataset, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import TenantBehind
from rdf_persistence.core.domain.generated.rp_core import DependenceLink, Principal
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.domain.layout import (
    stamps_graph_iri,
    system_database_name,
    toolkit_principal_iri,
)
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.referrers import DependentRecords, RemovalRefusal
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_scope import Clock, OnCommit, utc_now
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services.served_structure import aggregate_keys
from rdf_persistence.tenancy.services.access_records import (
    ASK_RECORDS as ASK_RECORDS,
)
from rdf_persistence.tenancy.services.access_records import (
    CONSTRUCT_RECORDS as CONSTRUCT_RECORDS,
)
from rdf_persistence.tenancy.services.access_records import (
    RECORD_DESCRIPTION as RECORD_DESCRIPTION,
)
from rdf_persistence.tenancy.services.access_records import AccessRecords
from rdf_persistence.tenancy.services.application_database import ApplicationDatabase
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary
from rdf_persistence.tenancy.services.store_wiring import checked_stores
from rdf_persistence.tenancy.services.tenant_lifecycle import TenantLifecycle
from rdf_persistence.tenancy.services.tenant_resources import (
    MAX_TENANT_CLASH_DRAWS as MAX_TENANT_CLASH_DRAWS,
)
from rdf_persistence.tenancy.services.tenant_resources import TenantResources
from rdf_persistence.tenancy.services.tenant_restore import TenantRestore
from rdf_persistence.tenancy.services.tenant_roots import ID_SLOT as ID_SLOT
from rdf_persistence.tenancy.services.tenant_roots import TenantRoots, plain, run_validators
from rdf_persistence.tenancy.services.tenant_routing import (
    DEFAULT_STORE as DEFAULT_STORE,
)
from rdf_persistence.tenancy.services.tenant_routing import (
    TenantRouting,
)
from rdf_persistence.tenancy.services.tenant_routing import (
    store_name_in as store_name_in,
)
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessions

log = logging.getLogger(__name__)

# A consumer's rule on a tenant write: it refuses by raising ``InvalidBody`` (422, the message is the detail) and
# returns otherwise. Run in order before the write; the first refusal stops it and nothing is written.
GrantValidator = Callable[[GrantSet, GrantSet, Principal], None]  # old, new, who
RootValidator = Callable[
    [BaseModel | None, BaseModel, Principal], None
]  # old (None on create), new, who


class Tenancy:
    """Creates, reads and deletes tenants: their databases, buckets and access records."""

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
        clock: Clock = utc_now,
        iris: Iris | None = None,
        listings: Listings | None = None,
        guards: WriteGuard | None = None,
        grant_validators: Sequence[GrantValidator] = (),
        root_validators: Sequence[RootValidator] = (),
        dependent_records: DependentRecords = (),
        stamps: Sequence[tuple[str, str]] = (),
        on_commit: OnCommit | None = None,
        stores: Mapping[str, Store] = {},
        removals: RemovalRefusal | None = None,
        dependence: Sequence[DependenceLink] = (),
        limits: LimitSettings | None = None,
    ) -> None:
        """``store`` is the ``default`` store, which holds the system database; ``stores`` are the others by name.

        ``dependence`` (``dependence_links`` of the schema) and ``limits`` (the toolkit's) are
        given to every session (dependent-aggregates PD-2, PD-6, D-9).

        Raises:
            ValueError: A name is ``default`` or one a record's ``store_name`` refuses, or one ``Store`` object
                is wired under two names (the default one included).
        """
        # the tenants whose migration failed at start-up (PD-11)
        self._behind: frozenset[str] = frozenset()
        # not DEFAULT_IRIS: resource names need the settings' prefix, which DEFAULT_IRIS lacks (PD-12j)
        self._iris = iris or Iris(settings)
        self._store = store
        self._settings = settings
        self._system = system_database_name(settings.prefix)
        self._toolkit = Principal(id=str(toolkit_principal_iri(settings.base)))
        self._routing = TenantRouting(checked_stores(store, stores, access_class, DEFAULT_STORE))
        self._sessions = TenantSessions(
            mapper=mapper,
            iris=self._iris,
            clock=clock,
            keys=aggregate_keys(mapper.view),
            system=self._system,
            listings=listings,
            guards=guards,
            dependent_records=dependent_records,
            on_commit=on_commit,  # the sessions of tenant and application databases, never the system's
            removals=removals,  # the refusal of removals, given to every session (PD-7)
            dependence=dependence,
            limits=limits,
        )
        self._access = AccessRecords(
            store=store,
            system=self._system,
            iris=self._iris,
            mapper=mapper,
            access_class=access_class,
            # the roles a grant may name, judged under this tenancy's IRI policy (consumer-gap-fixes D-4)
            rules=rules.with_iris(self._iris),
            check_grants=partial(run_validators, plain(grant_validators)),
            sessions=self._sessions,
            toolkit=self._toolkit,
            creator_role=settings.creator_role,
            remember=self._routing.remember,
        )
        self._application = ApplicationDatabase(
            mapper.view,
            prefix=settings.prefix,
            iris=self._iris,
            store=store,
            sessions=self._sessions,
        )
        self._roots = TenantRoots(
            mapper=mapper,
            root_class=root_class,
            iris=self._iris,
            root_validators=root_validators,
            tenant_session=self.tenant_session,
            records=self._access,
        )
        self._resources = TenantResources(
            store=store,
            files=files,
            system=self._system,
            iris=self._iris,
            stores=self._routing.stores(),
            stamps=stamps,  # (schema id, current version) of each chain, written to a new database (PD-10)
            stamps_graph=self.stamps_graph,
            has_record=self._access.has_record,
            application_name=self._application.name,
            log=log,
        )
        self._lifecycle = TenantLifecycle(
            store=store,
            files=files,
            system=self._system,
            iris=self._iris,
            toolkit=self._toolkit,
            sessions=self._sessions,
            routing=self._routing,
            records=self._access,
            roots=self._roots,
            resources=self._resources,
            log=log,
        )
        self._restore = TenantRestore(
            store=store,
            files=files,
            system=self._system,
            iris=self._iris,
            base=settings.base,
            stamps=stamps,
            stamps_graph=self.stamps_graph,
            sessions=self._sessions,
            routing=self._routing,
            records=self._access,
            roots=self._roots,
            application=self._application,
            resources=self._resources,
            log=log,
        )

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
        ``guard`` is the caller's check; none: system reach, every read and write allowed. Give
        ``guard`` or ``may_read``, not both.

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

    async def _add_root(
        self, database: str, tenant: str, principal: Principal, obj: BaseModel, *, store: Store
    ) -> None:
        """Store ``obj`` as a new root in ``database`` of ``store``."""
        await self._sessions.add_root(database, tenant, principal, obj, store=store)

    async def _replace_root(
        self,
        database: str,
        tenant: str,
        principal: Principal,
        obj: BaseModel,
        if_version: str,
        *,
        store: Store,
    ) -> str:
        """Store ``obj`` over the root already there in ``database`` of ``store``, if it still has ``if_version``; answers the new version."""
        return await self._sessions.replace_root(
            database, tenant, principal, obj, if_version, store=store
        )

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
            record, _ = await self._access.get(tenant)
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
        return await self._access.has_access_records()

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
        ``blobs``, and last its access record, which grants ``creator`` the creator role (tenant-dump-restore PD-6, PD-13).
        """
        return await self._restore.restore(parsed, source_tenant_id, blobs, creator, store=store)

    async def get(self, tenant: str) -> tuple[TenantAccess, str]:
        """The tenant's access record and its version token."""
        return await self._access.get(tenant)

    def tenant_of(self, record: TenantAccess) -> str:
        """The IRI of the tenant that ``record`` is the access record of."""
        return self._access.tenant_of(record)

    async def access_records(self) -> list[TenantAccess]:
        """Every access record, in one query, ordered by IRI; it also fills the routing cache of each tenant."""
        return await self._access.access_records()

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

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: Principal
    ) -> str:
        """Replace the grants and the prohibitions of the tenant's access record; answers the new version."""
        return await self._access.set_grants(tenant, grants, if_version, principal)

    async def tenants(self) -> list[TenantSummary]:
        """Every tenant that has an access record, in any state."""
        return await self._access.tenants()

    async def visible_tenants(
        self, caller: VerifiedCaller, policy: AccessPolicy, *, limit: int, offset: int
    ) -> Page:
        """One page, ordered by IRI, of the tenants ``caller`` may read, and how many there are in all."""
        return await self._access.visible_tenants(caller, policy, limit=limit, offset=offset)

    def caller_access(self, record: TenantAccess) -> CallerAccess:
        """What the access check knows of a tenant, from its whole record."""
        return self._access.caller_access(record)

    async def delete(self, tenant: str, if_version: str) -> None:
        """Delete the tenant: mark it ``deleting``, drop its database and bucket, remove its record."""
        await self._lifecycle.delete(tenant, if_version)

    async def finish_deletion(self, tenant: str) -> None:
        """Drop the database and the bucket the record names, then remove the record."""
        await self._lifecycle.finish_deletion(tenant)

    async def database_names(self) -> set[str]:
        """The database (and bucket) names the access records store, for every tenant."""
        return await self._access.database_names()
