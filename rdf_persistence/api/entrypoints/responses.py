"""The answers of the routes: headers, and bodies built from the generated models or from the documents."""

from collections.abc import AsyncIterator
from http import HTTPStatus
from tempfile import SpooledTemporaryFile
from typing import BinaryIO, cast

import anyio.to_thread
from fastapi import Response
from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel
from rdflib import RDF, URIRef

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.api.entrypoints.negotiation import ETAG, LINK, LOCATION, VARY, etag_of
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.media import ACCEPT, JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page

CONTEXT_REL = "http://www.w3.org/ns/json-ld#context"
SPOOL_BYTES = 16 * 1024 * 1024
"""What a dump, a restore or a file download holds in memory; the rest goes to a temporary file."""
CHUNK_BYTES = 64 * 1024


def spool() -> BinaryIO:
    """A buffer that holds ``SPOOL_BYTES`` in memory and the rest on disk; the caller closes it."""
    return cast(BinaryIO, SpooledTemporaryFile(max_size=SPOOL_BYTES))


async def chunks(buffer: BinaryIO) -> AsyncIterator[bytes]:
    """The bytes in ``buffer``, read in a thread a chunk at a time; ``buffer`` is closed when the stream ends or is dropped."""
    try:
        while chunk := await anyio.to_thread.run_sync(buffer.read, CHUNK_BYTES):
            yield chunk
    finally:
        buffer.close()


def _context_link(context_url: str) -> str:
    return f'<{context_url}>; rel="{CONTEXT_REL}"'


def model_response(
    model: BaseModel,
    *,
    status: HTTPStatus = HTTPStatus.OK,
    version: str | None = None,
    location: str | None = None,
) -> Response:
    """``model`` as a JSON answer, with the ``ETag`` of ``version`` and the ``Location`` it has, if given."""
    headers = {}
    if version is not None:
        headers[ETAG] = etag_of(version)
    if location is not None:
        headers[LOCATION] = location
    return Response(
        model.model_dump_json(exclude_none=True),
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
