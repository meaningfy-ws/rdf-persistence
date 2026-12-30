"""Storing an uploaded file with its aggregate, and reading its content back (split-the-api-kit D-9 steps 2 to 5).

``FileUpload.upload`` parses the multipart body, reads the document as ``Aggregates.create`` does,
adds what the fill hook answers and the service sets, puts the bytes in the tenant's bucket and
writes the aggregate in ``FileWrite``'s session; a refused write deletes the bytes again.
"""

import json
import logging
import secrets
from collections.abc import AsyncIterable, AsyncIterator, Awaitable, Callable
from typing import BinaryIO

import anyio
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.file_hooks import FileHooks
from rdf_persistence.api.services.file_removal import delete_blob
from rdf_persistence.api.services.file_write import FILE_NAME, MEDIA_TYPE, FileWrite
from rdf_persistence.api.services.multipart_stream import UploadParts, parse_stream
from rdf_persistence.api.services.multipart_upload import OCTET_STREAM, refuse_service_slots
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import NotFound, PersistenceError
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.files.domain.blob_keys import checked_blob_key
from rdf_persistence.files.services.file_classes import FileClasses, media_type_of, rdf_format_of
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.decoding import traceable
from rdf_persistence.persistence.services.loading import parse_graph
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session_scope import Clock, utc_now
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_roots import iri_type_of
from rdf_persistence.tenancy.services.tenancy import Tenancy


async def _chunks(body: bytes | AsyncIterable[bytes]) -> AsyncIterator[bytes]:
    """The chunks of ``body``: itself in one piece when it is bytes."""
    if isinstance(body, bytes):
        yield body
    else:
        async for chunk in body:
            yield chunk


class FileUpload:
    """Stores the file of a ``StoredFile`` aggregate with its document, and reads it back."""

    def __init__(  # noqa: PLR0913 -- the ports and bounds one upload needs
        self,
        documents: Documents,
        tenancy: Tenancy,
        files: FileStore,
        iris: Iris,
        log: logging.Logger,
        file_classes: FileClasses,
        file_hooks: FileHooks,
        *,
        max_file_bytes: int,
        max_document_bytes: int,
        now: Clock = utc_now,
    ) -> None:
        self._documents = documents
        self._tenancy = tenancy
        self._files = files
        self._iris = iris
        self._log = log
        self._file_classes = file_classes
        self._file_hooks = file_hooks
        self._max_file_bytes = max_file_bytes
        self._max_document_bytes = max_document_bytes
        self._write = FileWrite(documents, tenancy, now=now)

    async def upload(  # noqa: PLR0913 -- what one upload names
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        rp_path: str,
        content_type: str,
        body: bytes | AsyncIterable[bytes],
        *,
        represented_as: str = JSON,
        replacing: str | None = None,
        if_version: str | None = None,
        guard: ScopeGuard | None,
    ) -> tuple[str, Stored, Stored | None]:
        """Store the multipart ``body`` (its bytes, or the chunks of it as they arrive) as a new aggregate of ``cls`` served at ``rp_path``, or, with ``replacing``, over that aggregate at ``if_version``.

        Answers the aggregate's IRI, what was stored and the replaced aggregate (``None`` for a new one). The bytes are put in the tenant's bucket
        before the write; a refused or failed write deletes them again (best effort, logged), and a
        replacement deletes the blob it left once it is committed.

        Raises:
            InvalidBody: The body is not valid (see ``parse_multipart``), the document names a slot
                the service sets, or the aggregate is not valid (see ``Documents.parse`` and ``validate``).
            PayloadTooLarge: A part is over its bound.
            NotFound: ``replacing`` has no graph or is not of ``cls``.
            Conflict: ``replacing`` is not at ``if_version``; nothing changed.
            ValueError: Only one of ``replacing`` and ``if_version`` is given.
        """
        if (replacing is None) != (if_version is None):
            raise ValueError("replacing and if_version are given together or not at all")
        parts = await parse_stream(
            content_type,
            _chunks(body),
            max_file_bytes=self._max_file_bytes,
            max_document_bytes=self._max_document_bytes,
        )
        with parts.file:
            return await self._store(
                tenant, principal, cls, rp_path, parts, represented_as, replacing, if_version, guard
            )

    async def _store(  # noqa: PLR0913 -- the upload's place, its parsed parts and what it replaces
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        rp_path: str,
        parts: UploadParts,
        represented_as: str,
        replacing: str | None,
        if_version: str | None,
        guard: ScopeGuard | None,
    ) -> tuple[str, Stored, Stored | None]:
        """Check the parsed ``parts`` (D-7 format, then D-6 validators), run the fill hook, put the file and write the aggregate."""
        kind, hooks = str(cls.name), self._file_hooks
        document, name, media_type = parts.document, parts.name, parts.media_type
        measured = (parts.size, parts.sha256)
        if self._file_classes.takes_extension(cls):
            media_type = media_type_of(name)
        rdf_format = rdf_format_of(media_type) if self._file_classes.loads_graph(cls) else None
        content = b""
        if rdf_format or hooks.reads_bytes(kind):
            content = parts.file.read()  # the one time it is held whole, at most the class limit
            parts.file.seek(0)
        await hooks.validate(kind, name, media_type, content)
        graph = None if rdf_format is None else (content, rdf_format)
        refuse_service_slots(document, hooks.filled(kind))
        if hooks.has_fill(kind):  # before anything is put: a hook that fails stores nothing
            body = self._documents.plain_body(document)
            parsed = await parse_graph(content, rdf_format) if rdf_format else None
            answer = await hooks.fill(kind, name, media_type, content, parsed)
            document = json.dumps({**body, **answer}).encode()
        iri = (
            str(self._iris.mint_aggregate(tenant, iri_type_of(cls), rp_path))
            if replacing is None
            else replacing
        )
        key = checked_blob_key(secrets.token_hex(16))
        values = self._write.service_values(iri, principal, measured, name, media_type, key)
        write: Callable[[], Awaitable[tuple[Stored, set[str], Stored | None]]]
        if if_version is None:
            triples, references = await self._write.new_triples(tenant, cls, iri, document, values)
            self._documents.require_form(triples, represented_as)

            async def write() -> tuple[Stored, set[str], Stored | None]:
                added = await self._write.add(
                    tenant, principal, iri, triples, references, guard=guard, graph=graph
                )
                return (*added, None)

        else:
            version = if_version

            async def write() -> tuple[Stored, set[str], Stored | None]:
                return await self._write.replace(
                    tenant,
                    principal,
                    cls,
                    iri,
                    document,
                    lambda _: values,
                    if_version=version,
                    represented_as=represented_as,
                    guard=guard,
                    graph=graph,
                )

        return iri, *await self._put_and_write(tenant, principal, key, parts.file, write)

    async def change_document(  # noqa: PLR0913 -- what one document change names
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        document: bytes,
        if_version: str,
        *,
        represented_as: str = JSON,
        guard: ScopeGuard | None,
    ) -> tuple[Stored, Stored]:
        """Replace the document of the aggregate ``iri`` at ``if_version``, keeping its bytes, the values the service set and its filled slots; answers what was stored and the aggregate as it was before.

        Raises:
            InvalidBody: The document names a slot the service sets or a filled one, or the aggregate is not valid.
            NotFound: ``iri`` has no graph or is not of ``cls``.
            Conflict: ``iri`` is not at ``if_version``; nothing changed.
        """
        filled = self._file_hooks.filled(str(cls.name))
        refuse_service_slots(document, filled)
        return await self._write.change_document(
            tenant,
            principal,
            cls,
            iri,
            document,
            if_version,
            keeping=self._documents.slot_predicates(cls, filled),
            represented_as=represented_as,
            guard=guard,
        )

    async def _is_named(self, tenant: str, principal: Principal, key: str) -> bool:
        """Whether a graph of the tenant names ``key``: the write committed, so the blob stays (a cancel after the commit).

        A read that fails answers yes: a blob left for the sweep costs less than a committed file with no bytes.
        """
        try:
            async with self._tenancy.tenant_session(tenant, principal, guard=None) as session:
                return key in await session.named_file_keys([key])
        except (PersistenceError, ValueError) as error:
            self._log.warning(
                "could not tell whether a cancelled upload committed; its blob is left to the sweep",
                extra=log_extra(
                    LogContext(
                        step="upload-blob-check-failed",
                        tenant_id=tenant,
                        resource=key,
                        error_type=error_type(error),
                    )
                ),
                exc_info=traceable(error),
            )
            return True

    async def _put_and_write(
        self,
        tenant: str,
        principal: Principal,
        key: str,
        content: BinaryIO,
        write: Callable[[], Awaitable[tuple[Stored, set[str], Stored | None]]],
    ) -> tuple[Stored, Stored | None]:
        """Stream ``content`` (at its start) under ``key`` into the tenant's bucket, then ``write``; a failed write deletes it, a committed one the blobs it left. Answers what was stored and the replaced aggregate."""
        access, _ = await self._tenancy.records.get(tenant)
        bucket = access.database_name
        await self._files.write_from(bucket, key, content)
        try:
            stored, orphans, earlier = await write()
        except BaseException:  # a cancelled upload leaves no blob either (D-11)
            with anyio.CancelScope(shield=True):
                if not await self._is_named(tenant, principal, key):
                    await delete_blob(self._files, bucket, tenant, key, self._log)
            raise
        for stale in sorted(orphans):
            await delete_blob(self._files, bucket, tenant, stale, self._log)
        return stored, earlier

    async def content(
        self,
        tenant: str,
        principal: Principal,
        iri: str,
        sink: BinaryIO,
        *,
        guard: ScopeGuard | None,
    ) -> tuple[str, str | None, str]:
        """Write the bytes of the file the aggregate ``iri`` keeps to ``sink``; answer its media type, its file name (none when it has none) and the aggregate's version.

        Raises:
            NotFound: The aggregate has no graph, or its blob is missing ("the file's content is
                missing", logged); nothing has been written to ``sink``.
        """
        access, _ = await self._tenancy.records.get(tenant)
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            graph, _, version = await session.get_graph(iri)
        root = URIRef(iri)
        key = graph.value(root, v.FILE_KEY)
        missing = NotFound("the file's content is missing")
        if key is None:
            raise missing
        try:
            await self._files.read_into(access.database_name, str(key), sink)
        except NotFound:
            self._log.warning(
                "the blob of a stored file is missing",
                extra=log_extra(LogContext(step="content-missing", tenant_id=tenant, resource=iri)),
            )
            raise missing from None
        name, media = graph.value(root, FILE_NAME), graph.value(root, MEDIA_TYPE)
        return str(media or OCTET_STREAM), None if name is None else str(name), version
