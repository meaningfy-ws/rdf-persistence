"""Dump a tenant to one archive and restore an archive into a new tenant (tenant-dump-restore).

The archive is a gzipped tar read and written as a stream: ``manifest.json`` (a ``TenantDump``), ``graphs.nq``
(every named graph of the tenant's database), ``blobs/<key>`` for each blob of its bucket, and last the empty
member ``end``, which tells a whole archive from one cut short. A restore reads the archive here (its layout, the
manifest, the N-Quads, the blobs, a decompression budget) and checks the manifest before anything is created, so a
refused dump leaves nothing behind (PD-5); ``Tenancy.restore`` moves the quads to the new tenant, checks them and
writes the new tenant, and cleans up if anything fails (PD-6, PD-13).

shortcut: a blob is held whole in memory while it is read or written, and the N-Quads are one ``bytes``; stream
them in chunks once a tenant outgrows memory.
"""

import gzip
import io
import logging
import sys
import tarfile
import zlib
from collections.abc import AsyncGenerator, Generator, Iterator, Sequence
from contextlib import aclosing, contextmanager
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from types import TracebackType
from typing import BinaryIO

import anyio
import anyio.to_thread
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Dataset, URIRef
from rdflib.exceptions import ParserError

from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, InvalidIri, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import N_QUADS
from rdf_persistence.core.services.yaml_files import shown
from rdf_persistence.files.domain.blob_keys import checked_blob_key
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.iris import Iris, effective_policy, policy_differences
from rdf_persistence.migrations.services.migrations import SchemaChain, stamps, versions
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.session import Clock, utc_now
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
    TenantDump,
    TenantSummary,
)
from rdf_persistence.tenancy.services.migration_runner import migrate_dataset
from rdf_persistence.tenancy.services.tenancy import DEFAULT_STORE, Tenancy
from rdf_persistence.tenancy.services.tenant_move import glued_templates

log = logging.getLogger(__name__)

FORMAT_VERSION = 1
MANIFEST, GRAPHS, BLOBS, END = "manifest.json", "graphs.nq", "blobs/", "end"
# Beyond ``max_bytes`` the wrapper still lets through the tar's own overhead that the per-member charge does not
# count: the long-name and extended header blocks, the two zero blocks and the record padding at the end (PD-13).
HEADER_ALLOWANCE = 4 * tarfile.RECORDSIZE
# What a damaged gzip or tar stream raises while it is read.
_DAMAGED = (tarfile.TarError, gzip.BadGzipFile, EOFError, zlib.error)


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
    record, _ = await tenancy.get(tenant)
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
    holder = _Writer()
    # what ``with tarfile.open(...)`` does, with each tar step in a worker thread, one at a time
    try:
        await anyio.to_thread.run_sync(_open_writer, holder, out)
        tar = holder.tar
        assert tar is not None, "the opening step sets the tar"
        for name, payload in ((MANIFEST, manifest.model_dump_json().encode()), (GRAPHS, quads)):
            await anyio.to_thread.run_sync(_add, tar, name, payload, stamp.timestamp())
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
                _add, tar, BLOBS + blob.file_key, payload, stamp.timestamp()
            )
            written += 1
        await anyio.to_thread.run_sync(_add, tar, END, b"", stamp.timestamp())
    except BaseException:
        await _close_writer(holder, sys.exc_info())
        raise
    await _close_writer(holder, (None, None, None))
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


@dataclass
class _Writer:
    """The tar a dump writes, once its opening step has set it: a holder of an open object, not data.

    The step that opens the tar stores it here, so a caller cancelled during that step still names the tar to close.
    """

    tar: tarfile.TarFile | None = None


def _open_writer(holder: _Writer, out: BinaryIO) -> None:
    """Open the gzipped tar stream on ``out`` (writes the gzip header) into ``holder``; runs in a worker thread."""
    holder.tar = tarfile.open(fileobj=out, mode="w|gz")  # noqa: SIM115  # closed by ``_close_writer``


async def _close_writer(
    holder: _Writer,
    exc_info: tuple[type[BaseException], BaseException, TracebackType | None]
    | tuple[None, None, None],
) -> None:
    """Close the tar as ``with`` does: whole on success, without the end blocks on an exception (shielded, in a thread)."""
    if holder.tar is None:
        return
    with anyio.CancelScope(
        shield=True
    ):  # a thread call in a cancelled scope would raise and skip the close
        await anyio.to_thread.run_sync(holder.tar.__exit__, *exc_info)


def _add(tar: tarfile.TarFile, name: str, payload: bytes, mtime: float) -> None:
    member = tarfile.TarInfo(name)
    member.size, member.mtime = len(payload), int(mtime)
    tar.addfile(member, io.BytesIO(payload))


# -- restore (PD-3, PD-5, PD-6, PD-13) ----------------------------------------------------------------


class _Budget:
    """The bytes a restore may still read: each member costs its header block plus its size padded to a block (PD-13, PD-14).

    A gzip bomb is a few kilobytes that decompress to gigabytes; the header of each member says its size before
    any of it is read, so the archive is refused before the memory or the object store is filled.
    """

    def __init__(self, limit: int) -> None:
        self._limit, self.left = limit, limit

    def charge(self, size: int) -> None:
        self.left -= size
        if self.left < 0:
            raise InvalidBody(
                f"the archive holds more than {self._limit} bytes once decompressed, more than this service restores"
            )


def _block_cost(size: int) -> int:
    """What a member of ``size`` bytes takes in the tar: its header block and its content padded to a block (PD-14)."""
    return tarfile.BLOCKSIZE + -(-size // tarfile.BLOCKSIZE) * tarfile.BLOCKSIZE


class _Counted:
    """A read-only view of ``stream`` that refuses once more than ``limit`` bytes have been read from it (PD-13).

    ``tarfile`` holds a GNU long name or a pax header whole before the member is seen, so the per-member charge
    misses it; this bounds every read, headers included. ``tarfile`` in stream mode only calls ``read``.
    """

    def __init__(self, stream: gzip.GzipFile, limit: int) -> None:
        self._stream, self._limit, self._seen = stream, limit, 0

    def read(self, size: int) -> bytes:
        chunk = self._stream.read(size)
        self._seen += len(chunk)
        if self._seen > self._limit:
            raise InvalidBody(
                f"the archive holds more than {self._limit} bytes once decompressed, more than this service restores"
            )
        return chunk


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
    budget = _Budget(max_bytes)
    head = _Head()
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
        await anyio.to_thread.run_sync(_migrated, parsed, chains, tenancy.stamps_graph)
        async with aclosing(_blobs_async(head, budget)) as blobs:
            summary = await tenancy.restore(
                parsed, manifest.source_tenant_id, blobs, creator, store=store
            )
    finally:
        await _close_reader(head)
    log.info(
        "restored a tenant",
        extra=log_extra(
            LogContext(
                step="restore", tenant_id=summary.id, source_tenant_id=manifest.source_tenant
            )
        ),
    )
    return summary


@dataclass
class _Head:
    """What the head step of a restore opens and reads, each field ``None`` until it is set: a holder of open
    objects, not data.

    The step stores the tar here as soon as it is open, so a caller cancelled during the step still names the tar
    to close. ``stream`` is the gzip stream under the tar: that one is read to its end (PD-12 F1), which the tar
    does not reach.
    """

    tar: tarfile.TarFile | None = None
    stream: gzip.GzipFile | None = None
    members: Iterator[tarfile.TarInfo] | None = None
    manifest: TenantDump | None = None
    parsed: Dataset | None = None


def _head(
    head: _Head,
    src: BinaryIO,
    limit: int,
    budget: _Budget,
    view: SchemaView,
    iris: Iris,
    chains: Sequence[SchemaChain],
    stamps_graph: URIRef,
    manifest_cap: int,
) -> None:
    """Open the archive and read and check its manifest and graphs into ``head``; runs in a worker thread.

    The tar reads the stream through ``_Counted``, which refuses past ``limit`` decompressed bytes.
    """
    head.stream = gzip.GzipFile(fileobj=src)
    with _readable("it is not a gzipped tar"):
        # a stream: members are read in order, never back; closed by ``_close_reader``
        head.tar = tarfile.open(fileobj=_Counted(head.stream, limit), mode="r|")  # type: ignore[call-overload]  # noqa: SIM115
    head.members = members = iter(head.tar)
    head.manifest = manifest = _manifest(head.tar, members, budget, manifest_cap)
    _check_manifest(manifest, view, iris, chains=chains)
    head.parsed = parsed = _parsed(head.tar, _member(members, GRAPHS), budget)
    _check_stamp_agrees(manifest, parsed, view, stamps_graph)


def _migrated(parsed: Dataset, chains: Sequence[SchemaChain], stamps_graph: URIRef) -> None:
    """Migrate the graphs to the last versions, then drop the relay plumbing; runs in a worker thread."""
    migrate_dataset(parsed, chains, stamps_graph)
    # a restore never re-publishes the source's activities (PD-14); after the migration, as before
    for plumbing in v.RELAY_PLUMBING:
        for s, p, o, _graph in list(parsed.quads((None, plumbing, None, None))):
            parsed.remove((s, p, o))  # a triple, not a quad: dropped from every graph


async def _close_reader(head: _Head) -> None:
    """Close the tar, in a worker thread and shielded: a thread call in a cancelled scope would raise and skip it."""
    if head.tar is None:
        return
    with anyio.CancelScope(shield=True):
        await anyio.to_thread.run_sync(head.tar.close)


_DONE = object()


async def _blobs_async(head: _Head, budget: _Budget) -> AsyncGenerator[tuple[str, bytes]]:
    """The blobs of the archive, each read in a worker thread when it is asked for, one step at a time."""
    tar, members, stream = head.tar, head.members, head.stream
    assert tar is not None, "the head step sets the tar"
    assert members is not None, "the head step sets the members"
    assert stream is not None, "the head step sets the stream"
    sync_blobs = _blobs(tar, members, stream, budget)
    try:
        while (item := await anyio.to_thread.run_sync(next, sync_blobs, _DONE)) is not _DONE:
            yield item  # type: ignore[misc]  # not ``_DONE``: a blob
    finally:
        sync_blobs.close()


@contextmanager
def _readable(what: str = "") -> Iterator[None]:
    """Turn what a damaged gzip or tar stream raises into ``InvalidBody``."""
    try:
        yield
    except _DAMAGED as error:
        raise InvalidBody(
            f"the archive cannot be read{f' ({what})' if what else ''}: {error}"
        ) from error


def _member(members: Iterator[tarfile.TarInfo], name: str) -> tarfile.TarInfo:
    """The next archive member, which must be the regular file ``name``."""
    with _readable():
        member = next(members, None)
    if member is None or member.name != name:
        found = f"the member {member.name!r}" if member else "the end of the archive"
        raise InvalidBody(f"the archive's next member must be {name}, found {found}")
    if not member.isfile():
        raise InvalidBody(f"the archive member {name} is not a regular file")
    return member


def _read(
    tar: tarfile.TarFile,
    member: tarfile.TarInfo,
    what: str,
    budget: _Budget,
    cap: int | None = None,
) -> bytes:
    """The content of ``member``, once its size (from the header) is within ``cap`` and the ``budget``."""
    if cap is not None and member.size > cap:
        raise InvalidBody(
            f"{what} holds {member.size} bytes, more than the {cap // 1024} KiB allowed"
        )
    budget.charge(_block_cost(member.size))
    with _readable(what):
        file = tar.extractfile(member)
        assert file is not None, "a regular file has content"
        return file.read()


def _manifest(
    tar: tarfile.TarFile, members: Iterator[tarfile.TarInfo], budget: _Budget, cap: int
) -> TenantDump:
    text = _read(tar, _member(members, MANIFEST), MANIFEST, budget, cap=cap)
    try:
        return TenantDump.model_validate_json(text)
    except ValueError as error:  # pydantic's ValidationError, or bytes that are not JSON
        raise InvalidBody(f"{MANIFEST} is not a tenant dump manifest: {error}") from error


def _parsed(tar: tarfile.TarFile, member: tarfile.TarInfo, budget: _Budget) -> Dataset:
    """The quads of the archive parsed; their bytes are let go when this returns."""
    quads = _read(tar, member, GRAPHS, budget)
    parsed = Dataset()
    try:
        parsed.parse(data=quads, format=N_QUADS)
    except (ParserError, ValueError) as error:  # ValueError: bytes that are not UTF-8
        raise InvalidBody(f"{GRAPHS} is not N-Quads: {error}") from error
    return parsed


def _check_schema(manifest: TenantDump, view: SchemaView, chains: Sequence[SchemaChain]) -> None:
    """The dump's schema is the service's and its version is one of the chain's (PD-15)."""
    own = view.schema.id
    if manifest.schema_id != own:
        raise InvalidBody(
            f"the dump is of schema {shown(manifest.schema_id)}, this service has {own}"
        )
    chain = dict(chains)[str(own)]
    if manifest.schema_version not in versions(chain):
        known = ", ".join(repr(version) for version in versions(chain))
        raise InvalidBody(
            f"the dump is of schema {own} version {shown(manifest.schema_version)}, which this service does not have: its versions are {known}"
        )


def _check_stamp_agrees(
    manifest: TenantDump, parsed: Dataset, view: SchemaView, stamps_graph: URIRef
) -> None:
    """The manifest's version is the dump's own stamp of the consumer's schema (PD-25.9).

    A missing or doubled stamp is left to ``migrate_dataset``, which names it.
    """
    held = set(
        parsed.graph(stamps_graph).objects(URIRef(str(view.schema.id)), v.DATA_SCHEMA_VERSION)
    )
    if len(held) == 1 and (stamp := str(next(iter(held)))) != manifest.schema_version:
        raise InvalidBody(
            f"the manifest says version {shown(manifest.schema_version)}, the dump's stamp of {view.schema.id} is {shown(stamp)}"
        )


def _check_manifest(
    manifest: TenantDump, view: SchemaView, iris: Iris, *, chains: Sequence[SchemaChain]
) -> None:
    """PD-5, first half: what the manifest alone tells (the service's policy and schema against the dump's)."""
    if manifest.format_version != FORMAT_VERSION:
        raise InvalidBody(
            f"the dump has format version {manifest.format_version}, this service reads {FORMAT_VERSION}"
        )
    _check_schema(manifest, view, chains)
    # an older dump has no application_template or activity_template: each reads as the default, as a recorded policy does (PD-11, PD-8)
    dumped_policy = effective_policy(manifest.iri_policy, iris.settings)
    if differing := policy_differences(dumped_policy, iris.effective_policy):
        raise InvalidBody(
            f"the dump was made under another IRI policy: {', '.join(differing)} differ"
        )
    if glued := glued_templates(iris.effective_policy):
        raise InvalidBody(
            f"the IRI policy puts the tenant id next to a letter, a digit or a variable in {', '.join(glued)}, so a dump cannot be moved to a new tenant"
        )
    try:
        consistent = iris.tenant_id_of(manifest.source_tenant) == manifest.source_tenant_id
    except InvalidIri:
        consistent = False
    if not consistent:
        raise InvalidBody(
            f"{manifest.source_tenant} is not a tenant with id {manifest.source_tenant_id}"
        )


def _blobs(
    tar: tarfile.TarFile,
    members: Iterator[tarfile.TarInfo],
    stream: gzip.GzipFile,
    budget: _Budget,
) -> Generator[tuple[str, bytes]]:
    """The ``(key, bytes)`` of each blob member, read as it is asked for; ends once the ``end`` member is checked.

    A member that is not a blob, a key the one key rule refuses (``checked_blob_key``) or that repeats, an archive
    with no ``end`` member after the blobs or with anything after it, a budget overflow, or a gzip stream that does
    not end properly is ``InvalidBody`` (PD-3, PD-12, PD-13).
    """
    seen: set[str] = set()
    while True:
        with _readable():
            member = next(members, None)
        if member is None:
            raise InvalidBody(f"the archive has no {END} member after its blobs: it is cut short")
        if member.name == END:
            _finish(members, stream, member, budget)
            return
        key = member.name.removeprefix(BLOBS)
        if not member.name.startswith(BLOBS) or not key or not member.isfile():
            raise InvalidBody(
                f"the archive member {member.name!r} is not a blob: a regular file under {BLOBS}"
            )
        _check_key(key, seen)
        yield key, _read(tar, member, member.name, budget)


def _check_key(key: str, seen: set[str]) -> None:
    """PD-12 F2 to F4, PD-13: a blob key the one key rule accepts and that was not seen before."""
    try:
        checked_blob_key(key)
    except ValueError as error:
        raise InvalidBody(f"the blob key {key!r} is refused: {error}") from error
    if key in seen:
        raise InvalidBody(f"the archive holds the blob {key!r} twice")
    seen.add(key)


def _finish(
    members: Iterator[tarfile.TarInfo],
    stream: gzip.GzipFile,
    end: tarfile.TarInfo,
    budget: _Budget,
) -> None:
    """The ``end`` member is an empty regular file and the last one; then the gzip stream is read to its trailer."""
    if not end.isfile() or end.size:
        raise InvalidBody(f"the archive member {END} must be an empty regular file")
    budget.charge(_block_cost(0))
    with _readable():
        after = next(members, None)
    if after is not None:
        raise InvalidBody(f"the archive holds the member {after.name!r} after {END}")
    # what is left is the tar's zero blocks and its padding to a record; a bomb hides in more than that
    allowed = budget.left + tarfile.RECORDSIZE
    with _readable("the gzip stream does not end properly"):
        while chunk := stream.read(1 << 16):  # verifies the CRC and the length at the end
            allowed -= len(chunk)
            if allowed < 0:
                raise InvalidBody(
                    f"the archive holds more than {END} and its padding after the blobs"
                )
