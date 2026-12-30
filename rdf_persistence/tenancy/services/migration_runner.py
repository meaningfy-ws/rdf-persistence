"""The migration runner: each database is brought to the running schema's version at start-up (PD-7, PD-9 to PD-11).

A database records, per schema id, the version its data follows (the stamp, PD-2). For each chain, the
toolkit's first, the runner stamps a database that has none with the chain's first version (PD-10), then
sends one request per pending migration (``migration_request``: the steps, the token rotation and the
stamp move, each guarded by the ``from`` stamp), and reads the stamp back. ``to``, or any later version
of the chain, means the migration is done, whoever did it, and the runner goes on from the stamp it read
(PD-7). The shared databases (system, application) stop start-up when a migration fails; a tenant is set
aside, in ``Tenancy.behind``, and the next one runs (PD-11).

``chains`` is a sequence of ``(schema id, Chain)``, the toolkit's schema first. A plain pair: a record
class would be a hand-written model.
"""

import logging
from collections.abc import Sequence

from rdflib import Dataset, URIRef

from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra, traced
from rdf_persistence.core.domain.exceptions import InvalidBody, MigrationFailed
from rdf_persistence.core.domain.sparql_parsing import prepare_update
from rdf_persistence.core.services.yaml_files import shown
from rdf_persistence.migrations.services.generated.rp_migrations_services import Migration
from rdf_persistence.migrations.services.migration_stamps import stamp_problems
from rdf_persistence.migrations.services.migrations import (
    Chain,
    SchemaChain,
    migration_request,
    pending_from,
    versions,
)
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.database_migration import (
    DatabaseMigration,
    migration_label,
    not_forward,
)
from rdf_persistence.tenancy.services.tenancy import Tenancy

log = logging.getLogger(__name__)


async def migrate_database(
    store: Store,
    database: str,
    chains: Sequence[SchemaChain],
    stamps_graph: URIRef,
    *,
    grants: bool = False,
    registry: URIRef | None = None,
) -> list[Migration]:
    """Bring ``database`` to the last version of every chain, in the order given.

    ``grants`` is true for the system database: a migration's ``grant_roles`` apply there and nowhere else.
    ``registry`` is the registry graph of ``database`` (``Tenancy.registry_of``), where a step that names a
    sibling graph reads which graphs are listed. None means that the database has no registry graph (the
    system database); a caller that migrates a tenant's or the application's database passes it.

    Returns:
        The migrations this call applied, in order; empty when nothing was pending.

    Raises:
        MigrationFailed: The store failed, the stamp is unknown to the chain or doubled, or it did not
            move; the message names the database, the migration and the cause. What an earlier
            migration of the chain did stays (it was its own request).
    """
    context = LogContext(step="migrate-database", db_namespace=database)
    applied: list[Migration] = []
    migration = DatabaseMigration(log)
    with traced("rp.migration.database", context):
        for schema_id, chain in chains:
            applied += await migration.migrate_schema(
                store, database, schema_id, chain, stamps_graph, grants=grants, registry=registry
            )
    return applied


async def migrate_shared(tenancy: Tenancy, store: Store, chains: Sequence[SchemaChain]) -> bool:
    """Migrate the system database, then the application database when it exists (PD-9); it creates none.

    Returns:
        True when a migration applied to the system database has ``grant_roles`` (the stored grants
        were migrated); the application database never counts.

    Raises:
        MigrationFailed: A migration failed; it is logged at ERROR (step ``migrate-shared``) first.
            A ``grant_roles`` migration committed before the failure is not reported.
    """
    granted = False
    with traced("rp.migration.shared", LogContext(step="migrate-shared")):
        for database in await _shared_databases(tenancy, store):
            is_system = database == tenancy.system_database
            try:
                applied = await migrate_database(
                    store,
                    database,
                    chains,
                    tenancy.stamps_graph,
                    grants=is_system,
                    registry=None if is_system else tenancy.registry_of(tenancy.application),
                )
                if is_system:
                    granted = any(step.grant_roles for step in applied)
            except MigrationFailed as error:
                log.error(
                    "a shared database could not be migrated",
                    exc_info=error,
                    extra=log_extra(
                        LogContext(
                            step="migrate-shared",
                            db_namespace=database,
                            schema_id=error.schema,
                            migration_name=error.migration,
                        )
                    ),
                )
                raise
    return granted


async def migrate_tenants(
    tenancy: Tenancy, store: Store, chains: Sequence[SchemaChain]
) -> set[str]:
    """Migrate every tenant but those ``deleting``, in IRI order; answers the tenants set aside (PD-11).

    Each tenant is migrated on the store its record names, routed through ``tenancy`` (tenant-stores
    PD-6). ``store`` is unused, kept for compatibility.

    Raises:
        StoreNotWired: A tenant's record names a store that is not wired; this is a configuration
            fault, not a failed migration, so the tenant is not set aside and the run stops.

    The tenants whose migration failed are each logged at ERROR (step ``migrate-tenant``) and, once
    the run ends, replace ``tenancy.behind`` (``set_aside``): until then the previous set stays in
    force. The next tenant runs after a failure.
    """
    failed: set[str] = set()
    with traced("rp.migration.tenants", LogContext(step="migrate-tenants")):
        for tenant in await tenancy.records.tenants():
            if tenant.state == TenantState.DELETING:
                continue
            # outside the try: StoreNotWired is not a failed migration
            home = await tenancy.store_of(tenant.id)
            try:
                await migrate_database(
                    home,
                    tenancy.database_of(tenant.id),
                    chains,
                    tenancy.stamps_graph,
                    registry=tenancy.registry_of(tenant.id),
                )
            except MigrationFailed as error:
                log.error(
                    "a tenant could not be migrated; set aside",
                    exc_info=error,
                    extra=log_extra(
                        LogContext(
                            step="migrate-tenant",
                            tenant_id=tenant.id,
                            schema_id=error.schema,
                            migration_name=error.migration,
                        )
                    ),
                )
                failed.add(tenant.id)
        tenancy.set_aside(failed)
    return failed


def migrate_dataset(
    dataset: Dataset,
    chains: Sequence[SchemaChain],
    stamps_graph: URIRef,
    *,
    registry: URIRef | None = None,
) -> None:
    """Bring a parsed dump to the last version of every chain, in memory, in the order given (PD-15).

    The migrations are the store's: each is ``migration_request``'s text, applied through ``Dataset.update``,
    and the stamp read back must have moved forward as it must in the store. ``dataset`` is changed in place;
    on a refusal it may be half migrated, so a caller drops it. ``registry`` is the registry graph of the
    dumped database, as in ``migrate_database``; None means that it has none, and the dump of a tenant has one.

    Raises:
        InvalidBody: The stamps graph is not one stamp per schema of ``chains``, each a version of its chain
            (``stamp_problems``), or a migration's request fails on the dataset or leaves the stamp behind;
            the message names the migration.
    """
    wanted = {schema_id: versions(chain) for schema_id, chain in chains}
    if problems := stamp_problems(dataset.graph(stamps_graph), wanted):
        raise InvalidBody(f"the dump's stamps graph is not a version of each schema: {problems}")
    for schema_id, chain in chains:
        _migrate_in_memory(dataset, schema_id, chain, stamps_graph, registry)


def _migrate_in_memory(
    dataset: Dataset,
    schema_id: str,
    chain: Chain,
    stamps_graph: URIRef,
    registry: URIRef | None,
) -> None:
    version = _held(dataset, schema_id, stamps_graph)
    # a later version each round, as in the store (PD-23); the stamp is a version of the chain, checked above
    while version is not None and (pending := pending_from(chain, version)):
        migration = pending[0]
        # a defect in our own text escapes
        request = migration_request(migration, stamps_graph, registry=registry)
        try:
            # parsed under the lock (a worker thread, from tenant_dump), evaluated outside it
            dataset.update(prepare_update(request, dict(dataset.namespaces())))
        except (RecursionError, MemoryError):
            raise
        except (
            Exception
        ) as error:  # rdflib raises bare Exception, re.error, TypeError, ValueError at run time
            raise _refused(schema_id, migration, error) from error
        version = _held(dataset, schema_id, stamps_graph)
        if problem := not_forward(version, migration, versions(chain)):
            raise _refused(schema_id, migration, f"after the request {problem}")


def _held(dataset: Dataset, schema_id: str, stamps_graph: URIRef) -> str | None:
    value = dataset.graph(stamps_graph).value(URIRef(schema_id), v.DATA_SCHEMA_VERSION)
    return None if value is None else str(value)


def _refused(schema_id: str, migration: Migration, cause: object) -> InvalidBody:
    return InvalidBody(
        f"the dump cannot be migrated: {migration_label(schema_id, migration)}: {shown(str(cause))}"
    )


async def _shared_databases(tenancy: Tenancy, store: Store) -> list[str]:
    databases = [tenancy.system_database]
    application = tenancy.application_database
    if application is not None and application in await store.list_datasets():
        databases.append(application)
    return databases
