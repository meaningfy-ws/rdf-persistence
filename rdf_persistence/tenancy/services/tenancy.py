"""Tenancy: each tenant has its own database and bucket, and an access record in the system database (PD-6a, PD-8, PD-9).

Creating a tenant writes the access record last, so a crash leaves only a database or a bucket that no
record names, which the sweep removes; a retry creates a new tenant. Deleting marks the record
``deleting`` first, so the tenant answers as if it did not exist from then on, then drops the database and
the bucket and removes the record; any later attempt, or the sweep, finishes what a crash interrupted.
Work the toolkit does on its own behalf is attributed to ``{base}toolkit``.
"""

import inspect
import logging
from collections.abc import AsyncIterable, AsyncIterator, Callable, Iterable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from typing import Any

import anyio.to_thread
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel, ValidationError
from rdflib import RDF, Dataset, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess, TenantState
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import (
    Conflict,
    InvalidBody,
    InvalidIri,
    NotFound,
    PersistenceError,
    StoredDataInvalid,
    StoreNotWired,
    TenantBehind,
)
from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind,
    DependenceLink,
    Principal,
    RpAnnotation,
)
from rdf_persistence.core.domain.media import N_QUADS
from rdf_persistence.core.domain.sparql import Triple, fill, term
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.domain.layout import (
    application_database_name,
    graph_iri,
    stamps_graph_iri,
    system_database_name,
    toolkit_principal_iri,
)
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.migrations import stamp_if_none, stamp_problems
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import Mapper, UnitOfWork
from rdf_persistence.persistence.services.referrers import DependentRecords, RemovalRefusal
from rdf_persistence.persistence.services.session import Session, open_session
from rdf_persistence.persistence.services.session_scope import Clock, OnCommit, utc_now
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_structure import (
    LABEL,
    annotation_text,
    holds_owned_part,
    iri_type_of,
    json_name,
)
from rdf_persistence.schema.services.served_structure import (
    aggregate_keys,
    internal_predicates,
    refuse_internal,
    root_class_iris,
    tenant_root_class,
)
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary
from rdf_persistence.tenancy.services.tenant_move import check_graphs, rewrite

log = logging.getLogger(__name__)

# Every graph that holds an access record, whole: the mapper decodes the records from it.
ASK_RECORDS = "ASK { GRAPH ?graph { ?record $p_state ?state } }"
CONSTRUCT_RECORDS = (
    "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH ?graph { ?record $p_state ?state . ?s ?p ?o } }"
)
RECORD_DESCRIPTION = "Who may do what in the tenant {label}."
MAX_TENANT_CLASH_DRAWS = 5  # PD-5
# the store of the system database; a record never names it (tenant-stores PD-2)
DEFAULT_STORE = "default"
ID_SLOT = "id"  # the slot of a root object that holds its IRI


def store_name_in(record: TenantAccess) -> str:
    """The name of the store ``record`` routes its tenant to: its ``store_name``, else ``default`` (PD-2)."""
    return record.store_name or DEFAULT_STORE


# A consumer's rule on a tenant write: it refuses by raising ``InvalidBody`` (422, the message is the detail) and
# returns otherwise. Run in order before the write; the first refusal stops it and nothing is written.
GrantValidator = Callable[[GrantSet, GrantSet, Principal], None]  # old, new, who
RootValidator = Callable[
    [BaseModel | None, BaseModel, Principal], None
]  # old (None on create), new, who


def _other_database_types(view: SchemaView) -> frozenset[URIRef]:
    """The class IRIs of the roots of the tenant and system databases, and of the tenant root (D-6 c)."""
    tenant_root = URIRef(view.get_uri(tenant_root_class(view), expand=True))
    return (
        root_class_iris(view, DatabaseKind.TENANT)
        | root_class_iris(view, DatabaseKind.SYSTEM)
        | {tenant_root}
    )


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
        self._dependence = tuple(dependence)
        self._limits = limits
        self._dependent_records = dependent_records
        self._removals = removals  # the refusal of removals, given to every session (PD-7)
        # given to the sessions of tenant and application databases, never the system database's
        self._on_commit = on_commit
        # (schema id, current version) of each chain, written to a new database (PD-10)
        self._stamps = tuple(stamps)
        # the tenants whose migration failed at start-up (PD-11)
        self._behind: frozenset[str] = frozenset()
        # not DEFAULT_IRIS: resource names need the settings' prefix, which DEFAULT_IRIS lacks (PD-12j)
        self._iris = iris or Iris(settings)
        # the roles a grant may name, judged under this tenancy's IRI policy (consumer-gap-fixes D-4)
        self._rules = rules.with_iris(self._iris)
        self._listings = listings
        self._guards = guards
        self._store = store
        self._stores = _checked_stores(store, stores, access_class)
        # tenant IRI -> store name (PD-4); a tenant never moves
        self._store_names: dict[str, str] = {}
        self._files = files
        self._settings = settings
        self._mapper = mapper
        self._internal = internal_predicates(mapper.view)
        self._keys = aggregate_keys(mapper.view)
        self._application_types = root_class_iris(mapper.view, DatabaseKind.APPLICATION)
        self._application_listings = Listings(mapper.view, DatabaseKind.APPLICATION)
        self._other_types = (
            _other_database_types(mapper.view) if self._application_types else frozenset()
        )
        self._root_class = root_class
        self._access_class = access_class
        self._clock = clock
        self._system = system_database_name(settings.prefix)
        self._grant_validators = _plain(grant_validators)
        self._root_validators = _plain(root_validators)
        self._toolkit = Principal(id=str(toolkit_principal_iri(settings.base)))

    def _session(
        self,
        database: str,
        tenant: str,
        principal: Principal,
        refused_types: frozenset[URIRef] = frozenset(),
        *,
        store: Store,
        listings: Listings | None = None,
        allowed_types: frozenset[URIRef] | None = None,
        may_read: Callable[[str], bool] | None = None,
    ) -> AbstractAsyncContextManager[Session]:
        """A session on ``database`` of ``store``; ``listings`` default to the tenant ones, the type sets are PD-6's."""
        return open_session(
            store,
            database=database,
            tenant_iri=tenant,
            principal=principal,
            clock=self._clock,
            iris=self._iris,
            listings=self._listings if listings is None else listings,
            keys=self._keys,
            guards=self._guards,
            dependent_records=self._dependent_records,
            refused_types=refused_types,
            allowed_types=allowed_types,
            record_activities=database != self._system,  # no tenancy activities (message-bus PD-9)
            on_commit=None if database == self._system else self._on_commit,
            removals=self._removals,
            may_read=may_read,
            dependence=self._dependence,
            limits=self._limits,
        )

    def tenant_session(
        self,
        tenant: str,
        principal: Principal,
        *,
        may_read: Callable[[str], bool] | None = None,
    ) -> AbstractAsyncContextManager[Session]:
        """A session on the database of ``tenant`` for ``principal``; it refuses application classes (PD-6).

        The session is on the store that holds the tenant's database, found on entry (``store_of``).
        ``may_read`` is kept on the session as ``Session.may_read`` (aggregate-validators PD-4).

        Raises:
            TenantBehind: The tenant's migration failed at start-up (``behind``); raised here, at the call.
            NotFound: On entry: the tenant has no access record.
            StoreNotWired: On entry: the record names a store this service does not wire.
        """
        if tenant in self.behind:
            raise TenantBehind(f"the tenant {tenant} is behind its schema: its migration failed")
        return self._routed_session(tenant, principal, may_read)

    @asynccontextmanager
    async def _routed_session(
        self, tenant: str, principal: Principal, may_read: Callable[[str], bool] | None
    ) -> AsyncIterator[Session]:
        """The tenant's session on its own store; ``NotFound`` and ``StoreNotWired`` come on entry."""
        store = await self.store_of(tenant)
        async with self._session(
            self._iris.resource_name(tenant),
            tenant,
            principal,
            self._application_types,
            store=store,
            may_read=may_read,
        ) as session:
            yield session

    def application_session(self, principal: Principal) -> AbstractAsyncContextManager[Session]:
        """A session on the application database for ``principal``; it takes application classes only (PD-7).

        The session checks no right: ``principal`` may do whatever the caller lets through, so call
        ``AccessRules.require_application`` (or the kit's) first. It also refuses a root that carries a
        class of the tenant or system databases beside an application class (D-6 c).

        Raises:
            LookupError: The schema declares no application class.
        """
        if not self._application_types:
            raise LookupError("the schema declares no application class")
        return self._session(
            application_database_name(self._settings.prefix),
            str(self._iris.application),
            principal,
            self._other_types,
            store=self._store,
            listings=self._application_listings,
            allowed_types=self._application_types,
        )

    def application_iri(self, cls: type[BaseModel]) -> str:
        """A new aggregate IRI of the application for the application class ``cls``.

        Raises:
            InvalidIri: ``cls`` is not an application class, a class served from the application database.
        """
        try:
            root = self._application_listings.served_root(cls.__name__)
        except ValueError as error:
            raise InvalidIri(f"{cls.__name__} is not an application class") from error
        path = annotation_text(root, RpAnnotation.RP_PATH)
        if not path:
            raise InvalidIri(f"{cls.__name__} has no {RpAnnotation.RP_PATH.value}")
        return str(self._iris.mint_aggregate(str(self._iris.application), iri_type_of(root), path))

    async def _add_root(
        self, database: str, tenant: str, principal: Principal, obj: BaseModel, *, store: Store
    ) -> None:
        """Store ``obj`` as a new root in ``database`` of ``store``."""
        async with self._session(database, tenant, principal, store=store) as session:
            work = UnitOfWork(session, self._mapper)
            work.add(obj)
            await work.commit()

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
        async with self._session(database, tenant, principal, store=store) as session:
            return await session.replace_graph(
                str(getattr(obj, "id")),  # noqa: B009 - a root always has an id
                self._mapper.to_triples(obj),
                if_version,
            )

    @property
    def system_database(self) -> str:
        """The name of the system database."""
        return self._system

    @property
    def application_database(self) -> str | None:
        """The name of the application database; None when the schema declares no application class."""
        if not self._application_types:
            return None
        return application_database_name(self._settings.prefix)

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
        return dict(self._stores)

    async def store_name_of(self, tenant: str) -> str:
        """The name of the store that holds the database of ``tenant``: from the cache, else from its record.

        Raises:
            NotFound: The tenant has no access record.
        """
        if tenant not in self._store_names:
            record, _ = await self.get(tenant)
            self._store_names[tenant] = store_name_in(record)
        return self._store_names[tenant]

    async def store_of(self, tenant: str) -> Store:
        """The store that holds the database of ``tenant``.

        Raises:
            NotFound: The tenant has no access record.
            StoreNotWired: The record names a store this service does not wire.
        """
        return self._wired(await self.store_name_of(tenant))

    def _wired(self, name: str) -> Store:
        if name not in self._stores:
            raise StoreNotWired(f"the store {name!r} is not wired: {sorted(self._stores)}")
        return self._stores[name]

    async def _stamp(self, database: str, *, store: Store) -> None:
        """Stamp ``database`` of ``store``, which this call just created, with every pair of ``stamps`` (PD-10)."""
        for schema_id, version in self._stamps:
            await stamp_if_none(store, database, self.stamps_graph, schema_id, version)

    async def has_access_records(self) -> bool:
        """True when any graph of the system database holds an access record, found by type and not through the IRI policy."""
        result = await self._store.query(self._system, fill(ASK_RECORDS, p_state=term(v.STATE)))
        return bool(result.askAnswer)

    async def _ensure_dataset(self, name: str) -> bool:
        """Create the database ``name`` unless it exists; True only if this call's own create succeeded."""
        if name in await self._store.list_datasets():
            return False
        try:
            await self._store.create_dataset(name)
        except Conflict:  # another worker created it first
            return False
        await self._stamp(name, store=self._store)
        return True

    async def ensure_system_database(self) -> bool:
        """Create the system database unless it exists (start-up); True only if this call created it."""
        return await self._ensure_dataset(self._system)

    async def ensure_application_database(self) -> bool:
        """Create the application database unless it exists (start-up); True only if this call created it.

        False, with no store call, when the schema declares no application class (PD-8).
        """
        database = self.application_database
        if database is None:
            return False
        # stamped when created
        return await self._ensure_dataset(database)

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
        target = self._wired(store)
        if ID_SLOT in root_slots:
            raise InvalidBody("the service assigns the IRI of a new tenant")
        if root_slots.get(LABEL, label) != label:
            raise InvalidBody("the label of a tenant's root is the tenant's")
        tenant = await self._free_tenant()
        name = self._iris.resource_name(tenant)
        record = self._new_record(tenant, name, label, creator, store)
        slots = self._with_part_iris(tenant_root_class(self._mapper.view).name, root_slots, tenant)
        tenant_root = self._root_class.model_validate({**slots, LABEL: label, ID_SLOT: tenant})
        refuse_internal(self._mapper.to_graph(tenant_root), self._internal)
        _run_validators(self._root_validators, None, tenant_root, creator)
        await target.create_dataset(name)  # a Conflict here made nothing: there is nothing to drop
        _log_step("create-database", tenant, name)
        bucket_made = False
        try:
            # before the root: a database found with data has its stamp (PD-10)
            await self._stamp(name, store=target)
            await self._files.create_bucket(name)
            bucket_made = True
            _log_step("create-bucket", tenant, name)
            await self._add_root(name, tenant, creator, tenant_root, store=target)
        except Exception:
            await self._drop_made(tenant, name, target, "create-cleanup", bucket_made=bucket_made)
            raise
        await self._add_root(self._system, tenant, creator, record, store=self._store)
        self._store_names[tenant] = store
        _log_step("create-record", tenant, name)
        return TenantSummary(id=tenant, label=label, state=TenantState.ACTIVE)

    def _with_part_iris(
        self, class_name: str, slots: Mapping[str, Any], tenant: str
    ) -> dict[str, Any]:
        """``slots`` of a ``class_name`` in the tenant root's aggregate, each owned part, nested ones too, given an
        IRI by the part template, as an ordinary create mints one (#276).

        Raises:
            InvalidBody: A part names its own ``id``: the IRI policy assigns it.
        """
        view = self._mapper.view
        found = dict(slots)
        for slot in view.class_induced_slots(class_name):
            key = json_name(slot)
            if key not in found or not holds_owned_part(view, slot):
                continue
            # ponytail: the slot's range names the type; a part typed as a subclass needs the body's type
            part_class = view.get_class(str(slot.range))
            value = found[key]
            found[key] = (
                [self._part_with_iri(part_class, p, tenant) for p in value]
                if isinstance(value, list)
                else self._part_with_iri(part_class, value, tenant)
            )
        return found

    def _part_with_iri(self, part_class: ClassDefinition, part: Any, tenant: str) -> Any:
        """``part`` of the tenant root's aggregate with its own parts given IRIs, and its IRI minted when its class
        has an identifier."""
        if not isinstance(part, Mapping):
            return part  # not an object: the root's validation refuses it
        if ID_SLOT in part:
            raise InvalidBody("the service assigns the IRI of a part of a new tenant's root")
        inner = self._with_part_iris(part_class.name, part, tenant)
        if self._mapper.view.get_identifier_slot(part_class.name, use_key=False) is None:
            return inner
        return {
            **inner,
            ID_SLOT: str(self._iris.mint_part(tenant, tenant, iri_type_of(part_class))),
        }

    def _new_record(
        self, tenant: str, name: str, label: str, creator: Principal, store: str
    ) -> TenantAccess:
        """The access record of a new tenant on ``store``: active, granting ``creator`` the settings' ``creator_role`` and no one else; it names ``store`` unless that is ``default`` (PD-2)."""
        return self._access_class(
            store_name=None if store == DEFAULT_STORE else store,
            id=str(self._iris.access(tenant)),
            label=label,
            description=RECORD_DESCRIPTION.format(
                label=label.rstrip(".")
            ),  # the template ends the sentence
            state=TenantState.ACTIVE,
            database_name=name,
            grants=[Grant(assignee=creator.id, target=tenant, role=self._settings.creator_role)],
        )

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
        target = self._wired(store)
        tenant = await self._free_tenant()
        data = await anyio.to_thread.run_sync(
            _moved,
            parsed,
            self._settings.base,
            source_tenant_id,
            self._iris.tenant_id_of(tenant),
            tenant,
            self._iris,
        )
        self._refuse_other_stamps(data)
        self._refuse_application_objects(data)
        label = self._vet_restored_root(tenant, data.graph(self._iris.meta(tenant)), creator)
        name = self._iris.resource_name(tenant)
        record = self._new_record(tenant, name, label, creator, store)
        await target.create_dataset(name)
        _log_step("create-database", tenant, name)
        bucket_made = False
        try:
            await self._files.create_bucket(name)
            bucket_made = True
            _log_step("create-bucket", tenant, name)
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
                await self._drop_made(
                    tenant, name, target, "restore-cleanup", bucket_made=bucket_made
                )
            raise
        await self._add_root(self._system, tenant, creator, record, store=self._store)
        self._store_names[tenant] = store
        _log_step("create-record", tenant, name)
        return TenantSummary(id=tenant, label=label, state=TenantState.ACTIVE)

    def _refuse_other_stamps(self, data: Dataset) -> None:
        """Refuse a dump whose stamps graph is not exactly one stamp per configured pair (PD-24.1).

        The restored database must follow the versions this service runs, and the runner trusts the graph: no
        other version, schema or statement may come in with it. A dump of an older version is migrated first
        (``migrate_dataset``, called by ``tenant_dump.restore``), so it passes here.
        """
        wanted = {schema: (version,) for schema, version in self._stamps}
        if problems := stamp_problems(data.graph(self.stamps_graph), wanted):
            raise InvalidBody(
                f"the dump's stamps graph is not the versions this service runs: {problems}"
            )

    def _refuse_application_objects(self, data: Dataset) -> None:
        """Refuse a dump that types a subject with an application class: no tenant database holds one (D-6 b)."""
        for _, _, cls, _ in data.quads((None, RDF.type, None, None)):
            if cls in self._application_types:
                raise InvalidBody(f"the dump holds an object of the application class {cls}")

    async def _drop_made(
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
            except Exception:  # noqa: BLE001 -- best-effort rollback: a failed drop is logged and left to the sweep
                log.warning(
                    "a failed step could not drop what it made; left to the sweep",
                    exc_info=True,
                    extra=log_extra(LogContext(step=step, tenant_id=tenant, resource=name)),
                )

    def _vet_restored_root(self, tenant: str, graph: Graph, restorer: Principal) -> str:
        """The label of the root of ``tenant`` in ``graph`` (its meta graph), once it decodes and the root validators
        accept it as a new root made by ``restorer``; the new tenant's label is this one (tenant-dump-restore PD-5).

        Raises:
            InvalidBody: The root does not decode, or a root validator refuses it.
        """
        try:
            root = self._mapper.from_graph(self._root_class, tenant, graph, self._iris.meta(tenant))
            _run_validators(self._root_validators, None, root, restorer)
        except ValueError as error:  # pydantic's ValidationError is one; InvalidBody is not
            raise InvalidBody(f"the dump's root cannot be restored: {error}") from error
        return str(getattr(root, LABEL))

    async def _free_tenant(self) -> str:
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

    async def _has_record(self, tenant: str) -> bool:
        try:
            await self.get(tenant)
        except NotFound:
            return False
        return True

    async def get(self, tenant: str) -> tuple[TenantAccess, str]:
        """The tenant's access record and its version token.

        Raises:
            NotFound: The tenant has no access record.
        """
        async with self._session(self._system, tenant, self._toolkit, store=self._store) as session:
            return await self._read(session, tenant)

    async def _read(self, session: Session, tenant: str) -> tuple[TenantAccess, str]:
        iri = str(self._iris.access(tenant))
        graph, graph_name, version = await session.get_graph(iri)
        return self._decoded(iri, graph, graph_name), version

    def _decoded(self, iri: str, graph: Graph, graph_name: URIRef) -> TenantAccess:
        """The access record stored at ``iri``.

        Raises:
            StoredDataInvalid: The graph does not hold a valid record; the request is not to blame.
        """
        try:
            return self._mapper.from_graph(self._access_class, iri, graph, graph_name)
        except (ValidationError, ValueError) as error:
            raise StoredDataInvalid(
                f"the access record {iri} cannot be decoded: {error}"
            ) from error

    async def _records(self) -> list[TenantAccess]:
        """Every access record, decoded by the mapper from the graphs that hold them."""
        text = fill(CONSTRUCT_RECORDS, p_state=term(v.STATE))
        stored = (await self._store.query(self._system, text)).graph
        if stored is None:
            return []
        record_iris = sorted({str(record) for record in stored.subjects(v.STATE, None)})
        records = [self._decoded(iri, stored, graph_iri(iri)) for iri in record_iris]
        for record in records:
            tenant = str(self._iris.tenant_of_access(record.id))
            self._store_names[tenant] = store_name_in(record)
        return records

    def tenant_of(self, record: TenantAccess) -> str:
        """The IRI of the tenant that ``record`` is the access record of."""
        return str(self._iris.tenant_of_access(record.id))

    async def access_records(self) -> list[TenantAccess]:
        """Every access record, in one query, ordered by IRI; it also fills the routing cache of each tenant."""
        return await self._records()

    async def rename(
        self,
        tenant: str,
        label: str,
        if_version: str,
        principal: Principal,
        *,
        may_read: Callable[[str], bool] | None = None,
    ) -> str:
        """Give the tenant a new label, in its root and in its access record, whose description follows; answers the record's new version.

        ``may_read`` is kept on the session that writes the root, for the aggregate validators of its class.

        The record's version is checked and the label validated first, so a stale or invalid rename
        writes nothing. The root is written before the record: a failure between the two leaves the
        root renamed and the record not, and the same rename repeated writes both (PD-3).

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The record is no longer at ``if_version``; the record is unchanged.
            ValueError: ``label`` is not valid (pydantic's ``ValidationError``).
        """
        record, version = await self.get(tenant)
        if version != if_version:
            raise Conflict(f"{tenant} was changed by someone else since it was read")
        record.label = label  # validates the label before anything is written
        record.description = RECORD_DESCRIPTION.format(label=label.rstrip("."))
        await self._relabel_root(tenant, label, principal, may_read)
        return await self._replaced(tenant, principal, record, if_version)

    async def _relabel_root(
        self, tenant: str, label: str, principal: Principal, may_read: Callable[[str], bool] | None
    ) -> None:
        """Store ``label`` in the tenant's root, under the root's own version."""
        async with self.tenant_session(tenant, principal, may_read=may_read) as session:
            work = UnitOfWork(session, self._mapper)
            root = await work.get(self._root_class, tenant)
            old = root.model_copy(deep=True)
            setattr(root, LABEL, label)  # every root is Described and has a label
            _run_validators(self._root_validators, old, root, principal)
            work.add(root)
            await work.commit()

    async def vet_root(self, tenant: str, triples: Iterable[Triple], principal: Principal) -> None:
        """Refuse a replacement body of the tenant's root that gives the tenant another label than its record has (PD-3), or that a root validator refuses.

        Raises:
            NotFound: The tenant has no access record.
            InvalidBody: The body's label is not the record's, or a root validator refuses the body.
        """
        record, _ = await self.get(tenant)
        graph = Graph()
        for triple in triples:
            graph.add(triple)
        refused = InvalidBody("the label of a tenant is changed through its label route")
        try:
            sent = self._mapper.from_graph(self._root_class, tenant, graph, graph_iri(tenant))
        except ValueError as error:  # no statement about the tenant, or no label to decode
            raise refused from error
        # the mapper reads one value of a single-valued slot: two labels would pass as the first
        labels = set(graph.objects(URIRef(tenant), v.predicate(LABEL)))
        if len(labels) != 1 or getattr(sent, LABEL) != record.label:
            raise refused
        if self._root_validators:
            async with self.tenant_session(tenant, principal) as session:
                stored = await UnitOfWork(session, self._mapper).get(self._root_class, tenant)
            # the replace keeps the stored root's internal slots (Aggregates.replace), so old and new compare like for like
            for statement in self._mapper.to_graph(stored):
                if statement[1] in self._internal:
                    graph.add(statement)
            sent = self._mapper.from_graph(self._root_class, tenant, graph, graph_iri(tenant))
            _run_validators(self._root_validators, stored, sent, principal)

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: Principal
    ) -> str:
        """Replace the grants and the prohibitions of the tenant's access record; answers the new version.

        Releases no assignee: call ``ServiceKit.set_grants``.

        Raises:
            NotFound: The tenant has no access record.
            UnknownRole: A grant names a role not defined at its target's level (a system-only role
                included); nothing changed.
            InvalidGrant: A target is foreign to the tenant or an assignee is not an IRI; nothing changed.
            Conflict: The record is no longer at ``if_version``; nothing changed.
            InvalidBody: A grant validator refuses ``grants``; nothing changed.
        """
        record, _ = await self.get(tenant)
        self._rules.validate_grants(grants, tenant)
        _run_validators(
            self._grant_validators,
            GrantSet(grants=record.grants, prohibitions=record.prohibitions),
            grants,
            principal,
        )
        record.grants = grants.grants
        record.prohibitions = grants.prohibitions
        return await self._replaced(tenant, principal, record, if_version)

    async def _replaced(
        self, tenant: str, principal: Principal, record: TenantAccess, if_version: str
    ) -> str:
        return await self._replace_root(
            self._system, tenant, principal, record, if_version, store=self._store
        )

    async def tenants(self) -> list[TenantSummary]:
        """Every tenant that has an access record, in any state."""
        return sorted(
            (
                TenantSummary(
                    id=str(self._iris.tenant_of_access(record.id)),
                    label=record.label,
                    state=TenantState(record.state),
                )
                for record in await self._records()
            ),
            key=lambda summary: summary.id,
        )

    async def visible_tenants(
        self, caller: VerifiedCaller, policy: AccessPolicy, *, limit: int, offset: int
    ) -> Page:
        """One page, ordered by IRI, of the tenants ``caller`` may read, and how many there are in all.

        All the access records are read in one query and the rules are applied to them in memory, so
        the cost in queries does not grow with the number of tenants.

        Raises:
            StoredDataInvalid: A record cannot be decoded.
        """
        visible = []
        for record in await self._records():
            access = self.caller_access(record)
            actions = policy.allowed_actions(caller, access, access.tenant)
            if Action.READ in actions:
                visible.append(
                    TenantSummary(
                        id=access.tenant,
                        label=record.label,
                        state=TenantState(record.state),
                        allowed_actions=actions,
                    )
                )
        visible.sort(key=lambda summary: summary.id)
        return Page(
            items=visible[offset : offset + limit], total=len(visible), limit=limit, offset=offset
        )

    def caller_access(self, record: TenantAccess) -> CallerAccess:
        """What the access check knows of a tenant, from its whole record.

        The tenant is the one the record belongs to; the state, grants and prohibitions are the
        record's own. ``visible_tenants`` and the kit build their access check from it.
        """
        return CallerAccess(
            tenant=str(self._iris.tenant_of_access(record.id)),
            state=record.state,
            grants=record.grants,
            prohibitions=record.prohibitions,
        )

    async def delete(self, tenant: str, if_version: str) -> None:
        """Delete the tenant: mark it ``deleting``, drop its database and bucket, remove its record.

        A tenant already ``deleting`` is finished whatever ``if_version`` says, since marking it moved
        the version.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The record is active and is no longer at ``if_version``; nothing changed.
            StoreNotWired: The record names a store this service does not wire; nothing changed.
        """
        record, _ = await self.get(tenant)
        self._wired(store_name_in(record))  # refuse before marking (PD-8)
        if record.state == TenantState.ACTIVE:
            record.state = TenantState.DELETING
            await self._replaced(tenant, self._toolkit, record, if_version)
        await self.finish_deletion(tenant)

    async def finish_deletion(self, tenant: str) -> None:
        """Drop the database and the bucket the record names, then remove the record.

        The database is dropped from the store the record names; the tenant's cache entry goes last.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The record is not ``deleting``; nothing is dropped.
            StoreNotWired: The record names a store this service does not wire; nothing is dropped.
        """
        async with self._session(self._system, tenant, self._toolkit, store=self._store) as session:
            record, version = await self._read(session, tenant)
            if record.state != TenantState.DELETING:
                raise Conflict(f"{tenant} is not deleting: it is {record.state}")
            store = self._wired(store_name_in(record))
            drops = (
                ("drop-database", store.drop_dataset),
                ("drop-bucket", self._files.delete_bucket),
            )
            for step, drop in drops:
                with suppress(NotFound):  # an interrupted attempt already dropped it
                    await drop(record.database_name)
                _log_step(step, tenant, record.database_name)
            await session.remove(record.id, version)
            _log_step("remove-record", tenant, record.database_name)
        self._store_names.pop(tenant, None)

    async def database_names(self) -> set[str]:
        """The database (and bucket) names the access records store, for every tenant."""
        return {record.database_name for record in await self._records()}


def _checked_stores(
    default: Store, others: Mapping[str, Store], access_class: type[TenantAccess]
) -> dict[str, Store]:
    """Every wired store by name, ``default`` first.

    Raises:
        ValueError: A name is ``default`` or one the record's ``store_name`` refuses (the generated model
            decides), or a ``Store`` object is under two names.
    """
    wired = {DEFAULT_STORE: default}
    for name, store in others.items():
        if name == DEFAULT_STORE:
            raise ValueError(
                f"the store {name!r} is the default store: pass it as the first argument"
            )
        _refuse_bad_store_name(name, access_class)
        twin = next((key for key, other in wired.items() if other is store), None)
        if twin is not None:
            raise ValueError(f"the store {name!r} is the same object as the store {twin!r}")
        wired[name] = store
    return wired


def _refuse_bad_store_name(name: str, access_class: type[TenantAccess]) -> None:
    """Refuse a ``name`` the record's ``store_name`` would refuse; pydantic's validator is the one place that holds the pattern, so it is asked in place of a copy of the regex."""
    # ``model_construct`` skips validation, so the required fields take placeholders: only
    # ``store_name`` is under test.
    probe = access_class.model_construct(
        id="", label="", state=next(iter(TenantState)), database_name=""
    )
    try:
        access_class.__pydantic_validator__.validate_assignment(probe, "store_name", name)
    except ValidationError as error:
        raise ValueError(f"the store name {name!r} is not valid: {error}") from error


def _plain(validators: Sequence[Callable[..., None]]) -> tuple[Callable[..., None], ...]:
    """``validators`` as a tuple, refusing a coroutine function: it would never be awaited, so it would always pass."""
    kept = tuple(validators)
    for validator in kept:
        if inspect.iscoroutinefunction(validator) or inspect.iscoroutinefunction(
            getattr(validator, "__call__", None)  # noqa: B004 - a callable object's own method
        ):
            raise TypeError(f"a validator is a plain function, not async: {validator!r}")
    return kept


def _run_validators(
    validators: Sequence[Callable[..., None]], old: Any, new: Any, who: Any
) -> None:
    """Run ``validators`` in order on copies of ``old`` and ``new``; the first to refuse stops the write.

    Validators only refuse: what they do to their arguments is never written. ``InvalidBody`` and pydantic's
    ``ValidationError`` pass as they are (422). A validator that returns anything, or raises anything else (a
    toolkit error or an ``HTTPException`` included), is a bug in it: ``TypeError``, or ``RuntimeError`` chained to
    the error, both a 500.
    """
    for validator in validators:
        try:
            result: object = validator(
                None if old is None else old.model_copy(deep=True), new.model_copy(deep=True), who
            )
        except (InvalidBody, ValidationError):
            raise
        except Exception as error:
            raise RuntimeError(f"a validator raised {type(error).__name__}: {error}") from error
        if result is not None:
            if inspect.iscoroutine(result):
                result.close()  # never awaited: no warning
            raise TypeError(f"a validator returns None or raises, not {result!r}")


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


def _log_step(step: str, tenant: str, resource: str) -> None:
    """One step of creating or dropping a tenant's resources, as data an operator can query."""
    log.info(
        "changed a resource of a tenant",
        extra=log_extra(LogContext(step=step, tenant_id=tenant, resource=resource)),
    )
