"""The answers of the routes: headers, and bodies built from the generated models or from the documents."""

from collections.abc import AsyncIterator
from http import HTTPStatus
from tempfile import SpooledTemporaryFile
from typing import Any, BinaryIO, cast
from urllib.parse import quote

import anyio.to_thread
from fastapi import Response
from fastapi.responses import StreamingResponse
from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel
from rdflib import RDF, URIRef
from starlette.types import Receive, Scope, Send

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.api.entrypoints.negotiation import ETAG, LINK, LOCATION, VARY, etag_of
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.media import ACCEPT, JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page

CONTEXT_REL = "http://www.w3.org/ns/json-ld#context"
CONTENT_DISPOSITION = "Content-Disposition"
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


SPOOL_BYTES = 16 * 1024 * 1024
"""What a dump, a restore or a file download holds in memory; the rest goes to a temporary file."""
CHUNK_BYTES = 64 * 1024


def spool() -> BinaryIO:
    """A buffer that holds ``SPOOL_BYTES`` in memory and the rest on disk; the caller closes it."""
    return cast(BinaryIO, SpooledTemporaryFile(max_size=SPOOL_BYTES))


async def chunks(buffer: BinaryIO) -> AsyncIterator[bytes]:
    """The bytes in ``buffer``, read in a thread a chunk at a time."""
    while chunk := await anyio.to_thread.run_sync(buffer.read, CHUNK_BYTES):
        yield chunk


class SpoolResponse(StreamingResponse):
    """A download of the bytes in ``buffer`` (at its start); the response closes ``buffer`` however it ends.

    A client that is gone before the first chunk raises before the body is iterated and Starlette
    then runs no background task, so the close is in the response's own ``finally`` (D-11).
    """

    def __init__(self, buffer: BinaryIO, **options: Any) -> None:
        super().__init__(chunks(buffer), **options)
        self._buffer = buffer

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._buffer.close()


def _context_link(context_url: str) -> str:
    return f'<{context_url}>; rel="{CONTEXT_REL}"'


def model_response(
    model: BaseModel,
    *,
    status: HTTPStatus = HTTPStatus.OK,
    version: str | None = None,
    location: str | None = None,
    as_any: bool = False,
) -> Response:
    """``model`` as a JSON answer, with the ``ETag`` of ``version`` and the ``Location`` it has, if given.

    ``as_any`` dumps each nested model by its own class, not the declared one (a comment of an extension keeps its slots).
    """
    headers = {}
    if version is not None:
        headers[ETAG] = etag_of(version)
    if location is not None:
        headers[LOCATION] = location
    return Response(
        model.model_dump_json(exclude_none=True, serialize_as_any=as_any),
        status_code=status,
        media_type=JSON,
        headers=headers,
    )


async def document_response(
    context_url: str,
    documents: Documents,
    read: Stored,
    root: URIRef,
    cls: ClassDefinition,
    media_type: str,
    *,
    status: HTTPStatus = HTTPStatus.OK,
    location: str | None = None,
) -> Response:
    """An aggregate ``read`` from the store as ``media_type``, with its ``ETag``.

    Plain JSON points at the generated context by a ``Link`` header to ``context_url``, so it is also
    JSON-LD.
    """
    stored, graph, version = read
    headers = {ETAG: etag_of(version), VARY: ACCEPT}
    if media_type == JSON:
        headers[LINK] = _context_link(context_url)
    if location is not None:
        headers[LOCATION] = location
    served = documents.rendered_class(map(str, stored.objects(root, RDF.type)), cls)
    body = await documents.render(stored, graph, served, media_type)
    return Response(body, status_code=status, media_type=media_type, headers=headers)


def page_response(context_url: str, page: Page | MemberPage, media_type: str) -> Response:
    """A page of aggregates as ``media_type``; plain JSON points at the generated context by a ``Link`` header."""
    headers = {VARY: ACCEPT}
    if media_type == JSON:
        headers[LINK] = _context_link(context_url)
    return Response(page.model_dump_json(exclude_none=True), media_type=media_type, headers=headers)
