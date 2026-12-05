"""The dump archive as a stream: what writes it, what reads it, and the worker-thread steps around both.

The archive is a gzipped tar: ``manifest.json`` (a ``TenantDump``), ``graphs.nq``, ``blobs/<key>`` for each blob
and last the empty member ``end``. This module holds the format's names, the holders of the open tar and gzip
objects that a worker-thread step fills (so a cancelled caller still names what to close), the step that adds a
member, and the readers that turn a damaged or oversized stream into ``InvalidBody`` and charge each member against
a decompression budget (PD-3, PD-12, PD-13, PD-14). What the manifest says against the service's schema and
policy, and the orchestration of ``dump`` and ``restore``, stay in ``tenant_dump`` (robustness-at-run-time D-3).

It never imports ``tenant_dump``: the dependency runs from ``tenant_dump`` to here.
"""

import gzip
import io
import tarfile
import zlib
from collections.abc import AsyncGenerator, Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from types import TracebackType
from typing import BinaryIO

import anyio
import anyio.to_thread
from rdflib import Dataset
from rdflib.exceptions import ParserError

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.media import N_QUADS
from rdf_persistence.files.domain.blob_keys import checked_blob_key
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantDump

MANIFEST, GRAPHS, BLOBS, END = "manifest.json", "graphs.nq", "blobs/", "end"
# Beyond ``max_bytes`` the wrapper still lets through the tar's own overhead that the per-member charge does not
# count: the long-name and extended header blocks, the two zero blocks and the record padding at the end (PD-13).
HEADER_ALLOWANCE = 4 * tarfile.RECORDSIZE
# What a damaged gzip or tar stream raises while it is read.
_DAMAGED = (tarfile.TarError, gzip.BadGzipFile, EOFError, zlib.error)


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
