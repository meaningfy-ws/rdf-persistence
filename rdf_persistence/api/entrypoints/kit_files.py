"""The kit's work with a stored file: its upload and content, and the removal of an aggregate with the blobs only it names (split-the-api-kit D-2, D-9).

``ServiceKit`` keeps ``upload``, ``content`` and ``remove_with_files`` as delegates. The part reads the kit's public attributes at each call.
"""

import logging
from collections.abc import AsyncIterable
from typing import TYPE_CHECKING, BinaryIO

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.api.entrypoints.file_commit import tell_committed
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import FileChange, FileCommit
from rdf_persistence.api.services import file_removal
from rdf_persistence.api.services.file_upload import FileUpload
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


UploadBody = bytes | AsyncIterable[bytes]
"""A multipart body: its bytes, or its chunks as they arrive."""


class KitFiles:
    """What a consumer's route does with an aggregate's blobs; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit", log: logging.Logger) -> None:
        self._kit = kit
        self._log = log

    def _uploads(self, file_limit: int) -> FileUpload:
        """The upload service, bounding a file at ``file_limit`` bytes."""
        kit = self._kit
        return FileUpload(
            kit.documents,
            kit.tenancy,
            kit.files,
            kit.iris,
            self._log,
            kit.file_classes,
            kit.file_hooks,
            max_file_bytes=file_limit,
            max_document_bytes=kit.max_body_bytes,
        )

    async def _committed(
        self,
        tenant: str,
        principal: str,
        cls: ClassDefinition,
        iri: str,
        stored: Stored,
        change: FileChange,
    ) -> None:
        """Tell the ``after_commit`` callbacks of ``cls`` of the commit, once the file is stored."""
        commit = FileCommit(
            tenant=tenant,
            aggregate=iri,
            version=stored[2],
            principal=principal,
            change=change,
        )
        await tell_committed(self._kit.file_hooks, str(cls.name), commit, self._log)

    async def upload(
        self,
        tenant: str,
        principal: str,
        cls: ClassDefinition,
        rp_path: str,
        content_type: str,
        body: UploadBody,
        *,
        represented_as: str = JSON,
        replacing: str | None = None,
        if_version: str | None = None,
        guard: ScopeGuard | None,
    ) -> tuple[str, Stored]:
        """Store the ``multipart/form-data`` ``body`` (its bytes, or the chunks of it as they arrive; its ``Content-Type`` header value ``content_type``) as a new ``cls`` aggregate served at ``rp_path``, or over ``replacing`` at ``if_version``.

        The body holds exactly a ``file`` part and a ``document`` part (the JSON of the class's own
        slots). The service sets ``file_name``, ``media_type``, ``byte_size``, ``sha256``,
        ``uploaded``, ``uploaded_by`` and ``file_key``; a document naming one is refused. The bytes
        are put in the tenant's bucket, then the aggregate is written in a session checked for
        ``guard`` (``None``: system reach); a refused write deletes the bytes, and a replacement
        deletes the old blob once committed. Answers the IRI and what was stored. The caller bounds
        the body (``limited_body``); the parts are bounded again by the class's file limit and ``max_body_bytes``.

        Raises:
            InvalidBody: The body is not valid multipart, a part is missing or another is there, the
                document names a slot the service sets, or the aggregate is not valid.
            PayloadTooLarge: The file or the document is over its bound.
            NotFound: ``replacing`` is not an aggregate of ``cls``.
            Conflict: ``replacing`` is not at ``if_version``; nothing changed.
            StoreUnavailable: The object store failed; nothing was created.
        """
        iri, stored = await self._uploads(self._kit.file_classes.limit_of(cls)).upload(
            tenant,
            Principal(id=principal),
            cls,
            rp_path,
            content_type,
            body,
            represented_as=represented_as,
            replacing=replacing,
            if_version=if_version,
            guard=guard,
        )
        change = FileChange.UPLOAD if replacing is None else FileChange.REPLACE
        await self._committed(tenant, principal, cls, iri, stored, change)
        return iri, stored

    async def change_document(
        self,
        tenant: str,
        principal: str,
        cls: ClassDefinition,
        iri: str,
        document: bytes,
        if_version: str,
        *,
        represented_as: str = JSON,
        guard: ScopeGuard | None,
    ) -> Stored:
        """Replace the document of the file aggregate ``iri`` at ``if_version`` with the JSON ``document``, keeping its bytes and the values the service set (``file_name``, ``media_type``, ``byte_size``, ``sha256``, ``uploaded``, ``uploaded_by``, ``file_key``) and its loaded graphs.

        The aggregate is read, checked as a ``cls`` and written in one session checked for ``guard``
        (``None``: system reach); the aggregate validators run, no file validator does. The caller
        bounds the body (``limited_body``). Answers what was stored.

        Raises:
            InvalidBody: The document is not valid JSON of the class, names a slot the service sets,
                or the aggregate is not valid.
            NotFound: ``iri`` is not an aggregate of ``cls``.
            Conflict: ``iri`` is not at ``if_version``; nothing changed.
        """
        # no bytes are read or stored, so no file limit applies: 0 is never compared
        stored = await self._uploads(0).change_document(
            tenant,
            Principal(id=principal),
            cls,
            iri,
            document,
            if_version,
            represented_as=represented_as,
            guard=guard,
        )
        await self._committed(tenant, principal, cls, iri, stored, FileChange.DOCUMENT)
        return stored

    async def content(
        self, tenant: str, principal: str, iri: str, sink: BinaryIO, *, guard: ScopeGuard | None
    ) -> tuple[str, str | None, str]:
        """Write the bytes of the file the aggregate ``iri`` keeps to ``sink``; answer its media type, its file name (``None`` when it has none) and the aggregate's version, read for ``guard``.

        It checks no class: check the aggregate is a file of the route's class first.

        Raises:
            NotFound: The aggregate does not exist, or its blob is missing; ``sink`` is untouched.
        """
        # reading stores nothing, so no file limit applies: 0 is never compared
        return await self._uploads(0).content(
            tenant, Principal(id=principal), iri, sink, guard=guard
        )

    async def remove_with_files(
        self,
        tenant: str,
        principal: str,
        iri: str,
        if_version: str,
        *,
        readable: Readable | None = None,
        guard: ScopeGuard | None = None,
    ) -> None:
        """Remove the aggregate ``iri`` at ``if_version`` and delete the blobs only it names in
        ``rp:fileKey``. A blob that cannot be deleted is logged; the sweep removes it later.

        A consumer route that has a caller should pass ``guard(caller, access)`` as ``guard``, as the
        generic delete does: the session then checks the caller's rights, and a delete rule's reader
        hides the aggregates the caller may not read (``None``: system reach).

        A consumer route should pass its collaboration's ``readable_referrers`` as ``readable``, to
        have the referrers the caller may read named when the removal is refused as in use; without
        it the refusal names nobody over HTTP (it counts every referrer as hidden).

        It removes whatever aggregate ``iri`` names and checks no class: with an IRI policy whose
        aggregate template names neither the type nor the path, check the type of what is stored
        there before calling it with an id from a request.

        Raises:
            NotFound: The tenant or the aggregate does not exist.
            Conflict: The aggregate is not at ``if_version``; nothing changed.
        """
        kit = self._kit
        await file_removal.remove_with_files(
            kit.tenancy,
            kit.files,
            tenant,
            Principal(id=principal),
            iri,
            if_version,
            kit.mapper,
            readable=readable,
            guard=guard,
        )
