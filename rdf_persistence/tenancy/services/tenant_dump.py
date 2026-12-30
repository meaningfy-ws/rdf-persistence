"""Dump a tenant to one archive and restore an archive into a new tenant (tenant-dump-restore).

The archive is a gzipped tar read and written as a stream: ``manifest.json`` (a ``TenantDump``), ``graphs.nq``
(every named graph of the tenant's database), ``blobs/<key>`` for each blob of its bucket, and last the empty
member ``end``, which tells a whole archive from one cut short. A restore reads the archive (its layout, the
manifest, the N-Quads, the blobs and a decompression budget, all in ``tenant_archive``) and checks the manifest
here before anything is created, so a refused dump leaves nothing behind (PD-5); ``Tenancy.restore`` moves the
quads to the new tenant, checks them and writes the new tenant, and cleans up if anything fails (PD-6, PD-13).

shortcut: a blob is held whole in memory while it is read or written, and the N-Quads are one ``bytes``; stream
them in chunks once a tenant outgrows memory.
"""

import gzip
import logging
import sys
import tarfile
from collections.abc import Sequence
from contextlib import aclosing
from importlib.metadata import PackageNotFoundError, version
from typing import BinaryIO

import anyio
import anyio.to_thread
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Dataset, URIRef

from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import Conflict, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.migration_stamps import stamps
from rdf_persistence.migrations.services.migrations import SchemaChain
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.session_scope import Clock, utc_now
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.dump_checks import (
    FORMAT_VERSION,
    check_manifest,
    check_stamp_agrees,
)
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
    TenantDump,
    TenantSummary,
)
from rdf_persistence.tenancy.services.migration_runner import migrate_dataset
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.tenancy.services.tenant_archive import (
    BLOBS,
    END,
    GRAPHS,
    HEADER_ALLOWANCE,
    MANIFEST,
    Budget,
    Counted,
    Head,
    Writer,
    add_member,
    blobs_async,
    close_reader,
    close_writer,
    next_member,
    open_writer,
    read_graphs,
    read_manifest,
    readable,
)
from rdf_persistence.tenancy.services.tenant_routing import DEFAULT_STORE

log = logging.getLogger(__name__)


# -- dump (PD-7) ------------------------------------------------------------------------------------


async def dump(
    tenancy: Tenancy,
    store: Store,
    files: FileStore,
    iris: Iris,
    view: SchemaView,
    tenant: str,
    out: BinaryIO,
    *,
    clock: Clock = utc_now,
) -> TenantDump:
    """Write the active tenant ``tenant`` to ``out`` as a dump archive and answer its manifest.

    The tenant's graphs are read once and every blob once, one at a time. A blob listed and gone before its
    read is left out and logged (step ``dump-blob-gone``). Nothing is written to ``out`` before the tenant is
    known to be active and its graphs are read. The archive ends with the empty member ``end``. One line is
    logged (step ``dump``, the tenant and the blob count), no content. The archive is written to ``out`` in worker
    threads, one step at a time, so ``out.write`` never runs on the event loop's thread; a cancelled dump waits for
    the running step, then closes the archive without its end blocks.

    Raises:
        NotFound: The tenant has no access record.
        Conflict: The tenant is being deleted.
    """
    record, _ = await tenancy.records.get(tenant)
    if record.state == TenantState.DELETING:
        raise Conflict(f"{tenant} is being deleted")
    database = record.database_name
    quads = await store.export_quads(database)
    blobs = await files.list_blobs(database)
    stamp = clock()
    manifest = TenantDump(
        format_version=FORMAT_VERSION,
        created_at=stamp,
        toolkit_version=_toolkit_version(),
        schema_id=view.schema.id,
        schema_version=await _recorded_version(tenancy, store, database, view),
        source_tenant=tenant,
        source_tenant_id=iris.tenant_id_of(tenant),
        label=record.label,
        iri_policy=iris.effective_policy,
    )
    written = 0
    holder = Writer()
    # what ``with tarfile.open(...)`` does, with each tar step in a worker thread, one at a time
    try:
        await anyio.to_thread.run_sync(open_writer, holder, out)
        tar = holder.tar
        assert tar is not None, "the opening step sets the tar"
        for name, payload in ((MANIFEST, manifest.model_dump_json().encode()), (GRAPHS, quads)):
            await anyio.to_thread.run_sync(add_member, tar, name, payload, stamp.timestamp())
        for blob in blobs:
            try:
                payload = await files.get(database, blob.file_key)
            except NotFound:
                log.warning(
                    "a blob was deleted between listing and reading; left out of the dump",
                    extra=log_extra(
                        LogContext(step="dump-blob-gone", tenant_id=tenant, resource=blob.file_key)
                    ),
                )
                continue
            await anyio.to_thread.run_sync(
                add_member, tar, BLOBS + blob.file_key, payload, stamp.timestamp()
            )
            written += 1
        await anyio.to_thread.run_sync(add_member, tar, END, b"", stamp.timestamp())
    except BaseException:
        await close_writer(holder, sys.exc_info())
        raise
    await close_writer(holder, (None, None, None))
    log.info(
        "dumped a tenant",
        extra=log_extra(LogContext(step="dump", tenant_id=tenant, blob_count=written)),
    )
    return manifest


async def _recorded_version(
    tenancy: Tenancy, store: Store, database: str, view: SchemaView
) -> str | None:
    """The version of the consumer's schema the tenant's data follows (its stamp, PD-15); None with no stamp (PD-10, PD-25.7)."""
    held = await stamps(store, database, tenancy.stamps_graph)
    return held.get(str(view.schema.id))


def _toolkit_version() -> str:
    """The installed toolkit's version (services may not import the top-level package: it loads the adapters)."""
    try:
        return version("rdf-persistence")
    except PackageNotFoundError:  # run from a source tree that is not installed
        return "unknown"


# -- restore (PD-3, PD-5, PD-6, PD-13) ----------------------------------------------------------------


async def restore(
    tenancy: Tenancy,
    iris: Iris,
    view: SchemaView,
    src: BinaryIO,
    creator: Principal,
    *,
    max_bytes: int,
    chains: Sequence[SchemaChain],
    store: str = DEFAULT_STORE,
    limits: LimitSettings | None = None,
) -> TenantSummary:
    """Create a new tenant out of the dump archive in ``src``; ``creator`` is granted the creator role in it.

    The manifest may hold ``limits.max_manifest_bytes`` (a fresh ``LimitSettings`` unless given).

    The new tenant's database is on the wired store named ``store`` (``Tenancy.restore``).

    The manifest and the quads are read and checked first and nothing is created if they are refused; then
    ``Tenancy.restore`` moves them to the new tenant and writes it, with the blobs read from the stream and stored
    one at a time. ``max_bytes`` bounds what the archive may hold once decompressed (``max_restore_bytes``).
    ``chains`` (the kit's, the toolkit's first) are required: the dump may follow any version of them, and its
    quads are migrated in memory to the last versions (``migrate_dataset``, in a worker thread) before anything
    else looks at them. Reading ``src`` and migrating block that thread, and what a step costs on an archive is
    bounded only by the step (one that joins a pattern with itself can grow the data). One line is logged
    (step ``restore``, the source and the new tenant), no content.

    Raises:
        InvalidBody: The archive is not a dump of this service (its layout, format version, schema, a schema
            version that is not one of the chain's or differs from its stamp, IRI policy, stamps, graphs or
            root), a migration fails on it, it is larger than ``max_bytes`` decompressed, or a member among the
            blobs is not a blob.
        Conflict: The drawn tenant id was taken at the same moment; retry.
        PersistenceError: The tenant could not be created; see ``Tenancy.restore``.
    """
    budget = Budget(max_bytes)
    head = Head()
    # what ``with tarfile.open(...)`` did, with each tar step in a worker thread, one at a time
    try:
        await anyio.to_thread.run_sync(
            _head,
            head,
            src,
            max_bytes + HEADER_ALLOWANCE,
            budget,
            view,
            iris,
            chains,
            tenancy.stamps_graph,
            (limits or LimitSettings()).max_manifest_bytes,
        )
        manifest, parsed = head.manifest, head.parsed
        assert manifest is not None, "the head step sets the manifest"
        assert parsed is not None, "the head step sets the graphs"
        registry = iris.registry(manifest.source_tenant)  # the quads still have the source's names
        await anyio.to_thread.run_sync(_migrated, parsed, chains, tenancy.stamps_graph, registry)
        async with aclosing(blobs_async(head, budget)) as blobs:
            summary = await tenancy.restore(
                parsed, manifest.source_tenant_id, blobs, creator, store=store
            )
    finally:
        await close_reader(head)
    log.info(
        "restored a tenant",
        extra=log_extra(
            LogContext(
                step="restore", tenant_id=summary.id, source_tenant_id=manifest.source_tenant
            )
        ),
    )
    return summary


def _head(
    head: Head,
    src: BinaryIO,
    limit: int,
    budget: Budget,
    view: SchemaView,
    iris: Iris,
    chains: Sequence[SchemaChain],
    stamps_graph: URIRef,
    manifest_cap: int,
) -> None:
    """Open the archive and read and check its manifest and graphs into ``head``; runs in a worker thread.

    The tar reads the stream through ``Counted``, which refuses past ``limit`` decompressed bytes.
    """
    head.stream = gzip.GzipFile(fileobj=src, mode="rb")  # named: a spooled file reports ``w+b``
    with readable("it is not a gzipped tar"):
        # a stream: members are read in order, never back; closed by ``close_reader``
        head.tar = tarfile.open(fileobj=Counted(head.stream, limit), mode="r|")  # type: ignore[call-overload]  # noqa: SIM115 -- Counted only reads, all a stream tar needs; close_reader closes
    head.members = members = iter(head.tar)
    head.manifest = manifest = read_manifest(head.tar, members, budget, manifest_cap)
    check_manifest(manifest, view, iris, chains=chains)
    head.parsed = parsed = read_graphs(head.tar, next_member(members, GRAPHS), budget)
    check_stamp_agrees(manifest, parsed, view, stamps_graph)


def _migrated(
    parsed: Dataset, chains: Sequence[SchemaChain], stamps_graph: URIRef, registry: URIRef
) -> None:
    """Migrate the graphs to the last versions, then drop the relay plumbing; runs in a worker thread."""
    migrate_dataset(parsed, chains, stamps_graph, registry=registry)
    # a restore never re-publishes the source's activities (PD-14); after the migration, as before
    for plumbing in v.RELAY_PLUMBING:
        for s, p, o, _graph in list(parsed.quads((None, plumbing, None, None))):
            parsed.remove((s, p, o))  # a triple, not a quad: dropped from every graph
