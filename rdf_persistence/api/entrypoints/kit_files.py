"""The kit's work with a stored file: its upload and content, and the removal of an aggregate with the blobs only it names (split-the-api-kit D-2, D-9).

``ServiceKit`` keeps ``upload``, ``content`` and ``remove_with_files`` as delegates. The part reads the kit's public attributes at each call.
"""

import logging
from collections.abc import AsyncIterable, Callable, Sequence
from typing import TYPE_CHECKING, BinaryIO

from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel
from rdflib import RDF, URIRef

from rdf_persistence.api.entrypoints.file_commit import tell_committed
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import FileChange, FileCommit
from rdf_persistence.api.services import file_removal
from rdf_persistence.api.services.file_upload import FileUpload
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.decoding import traceable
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
        callbacks: Sequence[Callable[..., object]],
        kind: ClassDefinition,
        iri: str,
        version: str,
        change: FileChange,
        earlier: Stored | None,
    ) -> None:
        """Tell ``callbacks`` of the committed ``change``; ``earlier``, the aggregate of ``kind`` before it, is decoded only when there is one to tell."""
        if not callbacks:
            return
        commit = FileCommit(
            tenant=tenant,
            aggregate=iri,
            version=version,
            principal=principal,
            change=change,
            previous=None if earlier is None else self._previous(tenant, iri, kind, earlier),
        )
        await tell_committed(callbacks, commit, self._log)

    def _previous(
        self, tenant: str, iri: str, kind: ClassDefinition, earlier: Stored
    ) -> BaseModel | None:
        """The earlier aggregate as the model of its stored class; None when it does not decode (logged)."""
        graph, tracked_in, _ = earlier
        kit = self._kit
        try:
            types = [str(t) for t in graph.objects(URIRef(iri), RDF.type)]
            name = str(kit.documents.stored_class(kind, types).name)
            return kit.mapper.from_graph(kit.models.named(name), iri, graph, tracked_in)
        except Exception as error:  # noqa: BLE001 -- the write is committed; a callback still runs (RISK-5)
            self._log.warning(
                "the earlier aggregate does not decode",
                exc_info=traceable(error),
                extra=log_extra(
                    LogContext(
                        step="previous-undecoded",
                        tenant_id=tenant,
                        resource=iri,
                        error_type=error_type(error),
                    )
                ),
            )
            return None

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
        iri, stored, earlier = await self._uploads(self._kit.file_classes.limit_of(cls)).upload(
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
        callbacks = self._kit.file_hooks.callbacks_of(str(cls.name))
        await self._committed(tenant, principal, callbacks, cls, iri, stored[2], change, earlier)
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
        stored, earlier = await self._uploads(0).change_document(
            tenant,
            Principal(id=principal),
            cls,
            iri,
            document,
            if_version,
            represented_as=represented_as,
            guard=guard,
        )
        callbacks = self._kit.file_hooks.callbacks_of(str(cls.name))
        await self._committed(
            tenant, principal, callbacks, cls, iri, stored[2], FileChange.DOCUMENT, earlier
        )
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

        The ``after_removal`` callbacks of a file's class run once it is removed and its blobs are deleted.

        Raises:
            NotFound: The tenant or the aggregate does not exist.
            Conflict: The aggregate is not at ``if_version``; nothing changed.
        """
        kit = self._kit
        removed = await file_removal.remove_with_files(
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
        try:
            served = kit.documents.served_class(
                str(t) for t in removed[0].objects(URIRef(iri), RDF.type)
            )
        except StoredDataInvalid:  # of no served class, so no callback is registered for it
            return
        callbacks = kit.file_hooks.removal_callbacks_of(str(served.name))
        await self._committed(
            tenant, principal, callbacks, served, iri, if_version, FileChange.REMOVE, removed
        )
