"""The file routes of a class with the ``StoredFile`` mixin: upload, content, replace, document change and delete (split-the-api-kit D-7, D-9; file-routes-per-class D-4).

``POST …/{rp_path}`` takes a ``multipart/form-data`` body, a ``file`` part and a ``document`` part;
``GET …/{aggregate_id}/content`` answers the stored bytes, ``PUT`` the same body replaces them,
``PUT …/{aggregate_id}`` takes the document alone as JSON and keeps the bytes, and
``DELETE …/{aggregate_id}`` removes the aggregate with the blobs only it names. A file class is
written by the service, so the generic create, replace and delete are not mounted for it: these take
their place. The member routes check the route's class first, through the ``DocumentApi`` they are
given, which this module names for that type only, under ``TYPE_CHECKING`` (D-4's ignored edge). The
routes reach the library only through the kit and ``rdf_persistence.api.services``.
"""

from collections.abc import AsyncIterator
from http import HTTPMethod, HTTPStatus
from typing import TYPE_CHECKING
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.file_openapi import DISPOSITION, NOSNIFF, FileOpenApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.negotiation import (
    ETAG,
    IF_MATCH,
    accepted_media_type,
    etag_of,
    matched_version,
    request_media_type,
)
from rdf_persistence.api.entrypoints.responses import chunks, spool
from rdf_persistence.api.entrypoints.router import _last_segment, limited_body, limited_stream
from rdf_persistence.api.services.multipart_upload import MULTIPART
from rdf_persistence.core.domain.media import ACCEPT, CONTENT_TYPE, JSON
from rdf_persistence.schema.services.schema_roots import is_stored_file

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi

CONTENT_LENGTH = "content-length"
FAMILY = "files"  # the name ``declined_routes`` takes for these routes
_ASCII_SAFE = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 !#$&'()*+,-.:;<=>?@[]^_`{|}~"
)


def content_disposition(name: str | None) -> str:
    """The ``Content-Disposition`` of a download: ``attachment``, with the file name as RFC 6266 and RFC 8187 give it.

    An ASCII ``filename`` (any other character is ``_``) and the UTF-8 ``filename*`` percent-encoded.
    """
    if not name:
        return "attachment"
    fallback = "".join(c if c in _ASCII_SAFE else "_" for c in name)
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(name, safe='')}"


class FileApi:
    """The file routes of one class of the schema."""

    def __init__(self, documents: "DocumentApi", rp_path: str) -> None:
        self._documents = documents
        self._kit = documents._kit
        self._cls = documents._cls
        self._rp_path = rp_path

    async def _multipart(self, request: Request) -> tuple[str, AsyncIterator[bytes]]:
        """The request's ``Content-Type`` and its body as chunks, once the route takes the type; the body is bounded by both limits.

        Raises:
            UnsupportedMediaType: The body is not ``multipart/form-data``.
            PayloadTooLarge: The body is over the class's file limit plus ``max_body_bytes`` (as the chunks are read).
        """
        content_type = request.headers.get(CONTENT_TYPE) or ""
        request_media_type(content_type, (MULTIPART,))
        limit = self._kit.file_classes.limit_of(self._cls) + self._kit.max_body_bytes
        return content_type, limited_stream(request, limit)

    async def upload(
        self, request: Request, caller: VerifiedCaller, access: CallerAccess
    ) -> Response:
        """Create an aggregate from the multipart body; answers it as a create does, 201 with ``Location`` and ``ETag``."""
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        iri, read = await self._kit.upload(
            access.tenant,
            caller.principal,
            self._cls,
            self._rp_path,
            *await self._multipart(
                request
            ),  # content type and body: the route keeps no name for the body
            represented_as=media_type,
            guard=self._kit.guard(caller, access),
        )
        location = f"{request.url.path.rstrip('/')}/{_last_segment(iri)}"
        return await self._documents._response(
            read, iri, media_type, status=HTTPStatus.CREATED, location=location
        )

    async def content(self, caller: VerifiedCaller, checked: Authorised) -> Response:
        """The bytes of the file ``checked`` names, with its stored media type and name.

        Raises:
            NotFound: Nothing of the route's class is stored at the IRI, or the blob is missing.
        """
        access, iri = checked.caller_access, checked.checked_target
        async with self._kit.collaboration(checked) as collaboration:
            await self._documents._require_stored(collaboration.session, iri)
        buffer = spool()
        try:
            media_type, name, version = await self._kit.content(
                access.tenant, caller.principal, iri, buffer, guard=self._kit.guard(caller, access)
            )
            size = buffer.tell()
            buffer.seek(0)
        except BaseException:
            buffer.close()
            raise
        return StreamingResponse(
            chunks(buffer),
            headers={
                CONTENT_LENGTH: str(size),
                CONTENT_TYPE: media_type,
                NOSNIFF: "nosniff",
                DISPOSITION: content_disposition(name),
                ETAG: etag_of(version),
            },
        )

    async def replace(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Replace the file and the document of the aggregate ``checked`` names, if ``If-Match`` is current; answers the document, 200.

        Raises:
            NotFound: Nothing of the route's class is stored at the IRI (after the body is read).
        """
        access, iri = checked.caller_access, checked.checked_target
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._documents._version_of(caller, access, iri)
        )
        _, read = await self._kit.upload(
            access.tenant,
            caller.principal,
            self._cls,
            self._rp_path,
            *await self._multipart(
                request
            ),  # content type and body: the route keeps no name for the body
            represented_as=media_type,
            replacing=iri,
            if_version=expected,
            guard=self._kit.guard(caller, access),
        )
        return await self._documents._response(read, iri, media_type)

    async def change(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Change the document of the aggregate ``checked`` names, keeping its bytes, if ``If-Match`` is current; answers the document, 200.

        Raises:
            UnsupportedMediaType: The body is not ``application/json``.
            PayloadTooLarge: The body is over ``max_body_bytes``.
            NotFound: Nothing of the route's class is stored at the IRI (after the body is read).
        """
        access, iri = checked.caller_access, checked.checked_target
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        request_media_type(request.headers.get(CONTENT_TYPE), (JSON,))
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._documents._version_of(caller, access, iri)
        )
        read = await self._kit.change_document(
            access.tenant,
            caller.principal,
            self._cls,
            iri,
            await limited_body(request, self._kit.max_body_bytes),
            expected,
            represented_as=media_type,
            guard=self._kit.guard(caller, access),
        )
        return await self._documents._response(read, iri, media_type)

    async def remove(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Delete the aggregate ``checked`` names and the blobs only it names, if ``If-Match`` is current.

        Raises:
            InUse: Another aggregate refers to it and its class refuses deletion; the referrers the
                caller may read are named.
            NotFound: Nothing of the route's class is stored at the IRI.
        """
        access, iri = checked.caller_access, checked.checked_target
        expected = await matched_version(
            request.headers.get(IF_MATCH), self._documents._version_of(caller, access, iri)
        )
        async with self._kit.collaboration(checked) as collaboration:
            await self._documents._require_stored(collaboration.session, iri)
            await self._kit.remove_with_files(
                access.tenant,
                caller.principal,
                iri,
                expected,
                readable=collaboration.readable_referrers,
                guard=self._kit.guard(caller, access),
            )
        return Response(status_code=HTTPStatus.NO_CONTENT)


def add_file_routes(  # noqa: PLR0913 - the router, the kit, the gate, the class's api, its paths and its stored-file class
    router: APIRouter,
    kit: ServiceKit,
    gate: Gate,
    cls: ClassDefinition,
    api: "DocumentApi",
    collection: str,
    rp_path: str,
    *,
    stored_file: str | None,
    declined: bool = False,
) -> list[tuple[str, str]]:
    """The upload, content, replace, document change and delete routes of a class with the ``StoredFile`` mixin (D-7).

    ``stored_file`` is the schema's stored-file class, found once for all the aggregates. Nothing is
    mounted for another class, or when ``declined``: the consumer declined the ``FAMILY`` or this
    class (D-11, file-routes-per-class D-3).

    Returns the ``(method, path)`` of each route mounted, the path relative to ``router``; none when
    nothing is mounted. ``install_service`` names them in the start-up error of a repeated route.
    """
    if declined or not is_stored_file(kit.view, cls, stored_file=stored_file):
        return []
    files = FileApi(api, rp_path)
    docs = FileOpenApi(kit.view, cls, rp_path, kit.write_set)
    member = f"{collection}/{{aggregate_id}}"
    as_caller = Depends(gate.caller)
    may_create = Depends(gate.tenant(Action.MODIFY))
    may_read = Depends(gate.aggregate(rp_path, Action.READ))
    may_modify = Depends(gate.aggregate(rp_path, Action.MODIFY))
    may_delete = Depends(gate.aggregate(rp_path, Action.DELETE))

    async def upload(
        request: Request, caller: VerifiedCaller = as_caller, access: CallerAccess = may_create
    ) -> Response:
        return await files.upload(request, caller, access)

    async def content(
        caller: VerifiedCaller = as_caller, checked: Authorised = may_read
    ) -> Response:
        return await files.content(caller, checked)

    async def replace(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_modify
    ) -> Response:
        return await files.replace(request, caller, checked)

    async def change(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_modify
    ) -> Response:
        return await files.change(request, caller, checked)

    async def remove(
        request: Request, caller: VerifiedCaller = as_caller, checked: Authorised = may_delete
    ) -> Response:
        return await files.remove(request, caller, checked)

    docs.upload().add_to(router, collection, HTTPMethod.POST, upload)
    docs.content().add_to(router, f"{member}/content", HTTPMethod.GET, content)
    docs.replace().add_to(router, f"{member}/content", HTTPMethod.PUT, replace)
    docs.change().add_to(router, member, HTTPMethod.PUT, change)
    docs.remove().add_to(router, member, HTTPMethod.DELETE, remove)
    return [
        (HTTPMethod.POST.value, collection),
        (HTTPMethod.GET.value, f"{member}/content"),
        (HTTPMethod.PUT.value, f"{member}/content"),
        (HTTPMethod.PUT.value, member),
        (HTTPMethod.DELETE.value, member),
    ]
