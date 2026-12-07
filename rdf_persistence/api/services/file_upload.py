"""Storing an uploaded file with its aggregate, and reading its content back (split-the-api-kit D-9 steps 2 to 5).

``FileUpload.upload`` parses the multipart body (``multipart_upload``), reads the document as
``Aggregates.create`` does, adds the values only the service may set, puts the bytes in the tenant's
bucket and writes the aggregate in a session checked for the caller; a refused write deletes the
bytes again. The kit builds one ``FileUpload`` at each call from its public attributes.
"""

import asyncio
import logging
import secrets
from typing import cast

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, Literal, URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.multipart_upload import (
    OCTET_STREAM,
    parsed_upload,
    refuse_service_slots,
)
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import InvalidBody, NotFound, PersistenceError
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.files.domain.blob_keys import checked_blob_key
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session_scope import Clock, utc_now
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_structure import iri_type_of
from rdf_persistence.tenancy.services.tenancy import Tenancy

FILE_NAME = v.predicate("file_name")
MEDIA_TYPE = v.predicate("media_type")
BYTE_SIZE = v.predicate("byte_size")
SHA256 = v.predicate("sha256")
UPLOADED = v.predicate("uploaded")
UPLOADED_BY = v.predicate("uploaded_by")


def file_limit(settings: ServiceSettings) -> int:
    """The most bytes a file may hold: the setting ``max_file_bytes``, which ``ServiceSettings`` defaults."""
    assert settings.max_file_bytes is not None, "ServiceSettings defaults it"
    return settings.max_file_bytes


class FileUpload:
    """Stores the file of a ``StoredFile`` aggregate with its document, and reads it back."""

    def __init__(  # noqa: PLR0913 - the ports and bounds one upload needs
        self,
        documents: Documents,
        tenancy: Tenancy,
        files: FileStore,
        iris: Iris,
        log: logging.Logger,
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
        self._max_file_bytes = max_file_bytes
        self._max_document_bytes = max_document_bytes
        self._now = now

    async def upload(  # noqa: PLR0913 - what one upload names
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        rp_path: str,
        content_type: str,
        body: bytes,
        *,
        represented_as: str = JSON,
        replacing: str | None = None,
        if_version: str | None = None,
        guard: ScopeGuard | None,
    ) -> tuple[str, Stored]:
        """Store the multipart ``body`` as a new aggregate of ``cls`` served at ``rp_path``, or, with ``replacing``, over that aggregate at ``if_version``.

        Answers the aggregate's IRI and what was stored. The bytes are put in the tenant's bucket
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
        document, content, name, media_type, measured = await asyncio.to_thread(
            parsed_upload,
            content_type,
            body,
            max_file_bytes=self._max_file_bytes,
            max_document_bytes=self._max_document_bytes,
        )
        del body  # the parts hold what is needed; the raw body is not kept across the write
        refuse_service_slots(document)
        iri = (
            str(self._iris.mint_aggregate(tenant, iri_type_of(cls), rp_path))
            if replacing is None
            else replacing
        )
        key = checked_blob_key(secrets.token_hex(16))
        values = self._service_values(iri, principal, measured, name, media_type, key)
        triples, named = await self._triples(
            tenant, principal, cls, iri, document, values, creating=replacing is None, guard=guard
        )
        self._documents.require_form(triples, represented_as)
        access, _ = await self._tenancy.get(tenant)
        bucket = access.database_name
        await self._files.put(bucket, key, content)
        try:
            stored, orphans = await self._write(
                tenant, principal, cls, iri, (triples, named), if_version, guard=guard
            )
        except Exception:
            await self._delete(bucket, tenant, key)
            raise
        for stale in sorted(orphans):
            await self._delete(bucket, tenant, stale)
        return iri, stored

    async def _triples(  # noqa: PLR0913 - the aggregate's place, the document and the service's values
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        document: bytes,
        values: list[Triple],
        *,
        creating: bool,
        guard: ScopeGuard | None,
    ) -> tuple[list[Triple], set[URIRef]]:
        """The validated triples of the document with the service's ``values``, and the subjects it names.

        Raises:
            InvalidBody: The aggregate is not valid, or a new one names its parts.
            NotFound: A replaced aggregate has no graph or is not of ``cls``.
        """
        kind = cls if creating else await self._stored_class(tenant, principal, cls, iri, guard)
        graph, named = await self._documents.parse(
            document, JSON, kind, iri, creating=creating, tenant=tenant
        )
        for triple in values:
            graph.add(triple)
        await self._documents.validate(graph)
        if creating and named:
            raise InvalidBody(f"a new {cls.name} cannot name its parts, found {min(named)}")
        return cast(list[Triple], list(graph)), named

    async def _write(  # noqa: PLR0913 - the aggregate's place, what to write and the caller's guard
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        written: tuple[list[Triple], set[URIRef]],
        if_version: str | None,
        *,
        guard: ScopeGuard | None,
    ) -> tuple[Stored, set[str]]:
        """Write the aggregate in a session checked for ``guard``: a new graph, or, with ``if_version``, the replacement of the stored one.

        Answers what was stored and the blobs the replaced aggregate named that no graph names now.
        """
        triples, named = written
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            old: set[str] = set()
            if if_version is None:
                await session.add_graph(iri, triples)
            else:
                found = await session.stored_graph(iri)
                self._require_replaceable(found, cls, named, iri)
                old = {str(k) for k in found[0].objects(predicate=v.FILE_KEY)}
                kept = self._documents.internal_values(found[0], triples)
                kept = [t for t in kept if t[1] != v.FILE_KEY]
                await session.replace_graph(iri, [*triples, *kept], if_version)
            return await session.get_graph(iri), old - await session.named_file_keys(old)

    async def content(
        self, tenant: str, principal: Principal, iri: str, *, guard: ScopeGuard | None
    ) -> tuple[bytes, str, str | None, str]:
        """The bytes of the file the aggregate ``iri`` keeps, its media type, its file name (none when it has none) and the aggregate's version.

        Raises:
            NotFound: The aggregate has no graph, or its blob is missing ("the file's content is
                missing", logged).
        """
        access, _ = await self._tenancy.get(tenant)
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            graph, _, version = await session.get_graph(iri)
        root = URIRef(iri)
        key = graph.value(root, v.FILE_KEY)
        missing = NotFound("the file's content is missing")
        if key is None:
            raise missing
        try:
            data = await self._files.get(access.database_name, str(key))
        except NotFound:
            self._log.warning(
                "the blob of a stored file is missing",
                extra=log_extra(LogContext(step="content-missing", tenant_id=tenant, resource=iri)),
            )
            raise missing from None
        name, media = graph.value(root, FILE_NAME), graph.value(root, MEDIA_TYPE)
        return data, str(media or OCTET_STREAM), None if name is None else str(name), version

    async def _stored_class(
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        guard: ScopeGuard | None,
    ) -> ClassDefinition:
        """The class the aggregate ``iri`` is stored as.

        Raises:
            NotFound: The aggregate has no graph, or is not of ``cls`` or a class derived from it.
        """
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            found = await session.stored_graph(iri)
        types = [str(t) for t in found[0].objects(URIRef(iri), RDF.type)]
        if not self._documents.serves(cls, types):
            raise NotFound(f"no graph {found[1]}")
        return self._documents.stored_class(cls, types)

    def _require_replaceable(
        self, found: Stored, cls: ClassDefinition, named: set[URIRef], iri: str
    ) -> None:
        """The aggregate ``found`` is of ``cls`` and the document names no part it lacks."""
        types = (str(t) for t in found[0].objects(URIRef(iri), RDF.type))
        if not self._documents.serves(cls, types):
            raise NotFound(f"no graph {found[1]}")
        if foreign := named - set(found[0].subjects()):
            raise InvalidBody(f"{min(foreign)} is not a part of the aggregate {iri}")

    def _service_values(  # noqa: PLR0913 - the six values the service sets
        self,
        iri: str,
        principal: Principal,
        measured: tuple[int, str],
        name: str | None,
        media_type: str,
        key: str,
    ) -> list[Triple]:
        """The statements the service makes about the file's aggregate: size, digest, time, uploader, type, key and name."""
        root = URIRef(iri)
        size, digest = measured
        values: list[Triple] = [
            (root, BYTE_SIZE, Literal(size)),
            (root, SHA256, Literal(digest)),
            (root, UPLOADED, Literal(self._now())),
            (root, UPLOADED_BY, URIRef(principal.id)),
            (root, MEDIA_TYPE, Literal(media_type)),
            (root, v.FILE_KEY, Literal(key)),
        ]
        if name is not None:
            values.append((root, FILE_NAME, Literal(name)))
        return values

    async def _delete(self, bucket: str, tenant: str, key: str) -> None:
        """Delete a blob, best effort: a failure is logged and the sweep removes it later."""
        try:
            await self._files.delete(bucket, key)
        except (PersistenceError, ValueError):
            self._log.warning(
                "a blob could not be deleted; the live-tenant sweep removes it later",
                extra=log_extra(
                    LogContext(step="upload-blob-delete-failed", tenant_id=tenant, resource=key)
                ),
                exc_info=True,
            )
