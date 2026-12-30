"""Bring one database to the last version of one schema's chain, one guarded request per migration (PD-7, PD-10, PD-23).

``DatabaseMigration`` reads the stamp (stamping a database that has none with the chain's first version),
sends the request of each pending migration and reads the stamp back. It logs through the logger its face,
``migration_runner``, passes in, so the log keeps the runner's name. ``not_forward`` and ``migration_label`` are shared
with the in-memory migration of a dump, which the face keeps.
"""

import logging
from collections.abc import Sequence
from typing import cast

from rdflib import URIRef

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra, traced
from rdf_persistence.core.domain.exceptions import MigrationFailed, PersistenceError
from rdf_persistence.core.services.yaml_files import SHOWN
from rdf_persistence.migrations.services.generated.rp_migrations_services import Migration
from rdf_persistence.migrations.services.migration_stamps import stamp_if_none, stamps
from rdf_persistence.migrations.services.migrations import (
    Chain,
    first_version,
    migration_request,
    pending_from,
    versions,
)
from rdf_persistence.persistence.services.store import Store


class DatabaseMigration:
    """The migration of one database, schema by schema; built with the face's logger."""

    def __init__(self, log: logging.Logger) -> None:
        self._log = log

    async def migrate_schema(
        self,
        store: Store,
        database: str,
        schema_id: str,
        chain: Chain,
        stamps_graph: URIRef,
        *,
        grants: bool = False,
        registry: URIRef | None = None,
    ) -> list[Migration]:
        """The migrations applied to bring ``database`` to the last version of ``chain``, in order.

        ``registry`` is as in ``migration_request``.
        """
        applied: list[Migration] = []
        version = await self._stamp_of(store, database, schema_id, chain, stamps_graph)
        while True:
            pending = pending_from(chain, version)
            if pending is None:
                known = ", ".join(repr(known) for known in versions(chain))
                raise _failed(
                    database,
                    schema_id,
                    None,
                    f"the stamp {version!r} is not one of the versions {known}",
                )
            if not pending:
                return applied
            # Each round ends at a later version of the finite chain or fails, so the loop ends (PD-23).
            version = await self._apply(
                store,
                database,
                schema_id,
                pending[0],
                chain,
                stamps_graph,
                grants=grants,
                registry=registry,
            )
            applied.append(pending[0])

    async def _stamp_of(
        self, store: Store, database: str, schema_id: str, chain: Chain, stamps_graph: URIRef
    ) -> str:
        """The stamp of ``schema_id``; a database with none is stamped with the chain's first version first (PD-10)."""
        version = await self._read_stamp(store, database, schema_id, stamps_graph)
        if version is None:
            try:
                await stamp_if_none(store, database, stamps_graph, schema_id, first_version(chain))
            except PersistenceError as error:
                raise _failed(database, schema_id, None, error) from error
            version = await self._read_stamp(store, database, schema_id, stamps_graph)
        if version is None:
            raise _failed(database, schema_id, None, "there is no stamp after it was written")
        return version

    async def _read_stamp(
        self,
        store: Store,
        database: str,
        schema_id: str,
        stamps_graph: URIRef,
        migration: Migration | None = None,
    ) -> str | None:
        try:
            return (await stamps(store, database, stamps_graph)).get(schema_id)
        except PersistenceError as error:
            raise _failed(database, schema_id, migration, error) from error

    async def _apply(
        self,
        store: Store,
        database: str,
        schema_id: str,
        migration: Migration,
        chain: Chain,
        stamps_graph: URIRef,
        *,
        grants: bool = False,
        registry: URIRef | None = None,
    ) -> str:
        """Send the request of ``migration`` and answer the stamp read back: ``to`` or a later version (PD-7, PD-23)."""
        context = LogContext(
            step="migrate",
            db_namespace=database,
            schema_id=schema_id,
            migration_name=migration_label(schema_id, migration),
        )
        with traced("rp.migration.apply", context):
            try:
                await store.update(
                    database,
                    migration_request(migration, stamps_graph, grants=grants, registry=registry),
                )
            except PersistenceError as error:
                raise _failed(database, schema_id, migration, error) from error
            version = await self._read_stamp(store, database, schema_id, stamps_graph, migration)
            if problem := not_forward(version, migration, versions(chain)):
                raise _failed(database, schema_id, migration, f"after the request {problem}")
            self._log.info("migrated a database", extra=log_extra(context))
        return cast(str, version)  # not_forward answered a problem for None


def not_forward(version: str | None, migration: Migration, ordered: Sequence[str]) -> str | None:
    """What is wrong with the stamp read back, or None when it is ``to`` or a later version of the chain."""
    if version is None:
        return "there is no stamp"
    if version not in ordered:
        return f"the stamp {version!r} is not one of the chain's versions"
    if ordered.index(version) < ordered.index(migration.to_version):
        return (
            f"the stamp {version!r} went backwards (the migration ends at {migration.to_version!r})"
        )
    return None


def migration_label(schema_id: str, migration: Migration) -> str:
    """The name of ``migration`` of the schema ``schema_id``: its from and to version, then the schema."""
    return f"{migration.from_version}__{migration.to_version} of {schema_id}"


def _failed(
    database: str, schema_id: str, migration: Migration | None, cause: object
) -> MigrationFailed:
    """``migration`` names the migration (empty when the failure is of the stamp alone); the schema goes apart."""
    what = migration_label(schema_id, migration) if migration else f"the stamp of {schema_id}"
    why = str(cause)[:SHOWN]
    return MigrationFailed(
        f"cannot migrate {database}: {what}: {why}",
        schema=schema_id,
        migration=migration_label(schema_id, migration) if migration else "",
        cause=why,
    )
