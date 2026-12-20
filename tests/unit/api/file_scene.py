"""The scene and the bodies the file-route tests share: a tenant with a book over the toy, and one scan's upload."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from pydantic import BaseModel

from rdf_persistence import InvalidBody, Principal
from rdf_persistence.collaboration.services.aggregate_validators import AggregateReader
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from tests.fixtures.library.domain.generated.books import Book
from tests.fixtures.library.domain.generated.scans import Scan
from tests.scene import Scene
from tests.toy_service import ToyService

PDF = "application/pdf"
FLAT = IriPolicy(aggregate_template="{tenant}/{id}")  # a book and a scan of one id share an IRI
BOUNDARY = "xBOUNDARYx"


@asynccontextmanager
async def served(**service: object) -> AsyncIterator[Scene]:
    """A tenant with a book, over the toy served under a flat IRI policy."""
    toy = ToyService(iri_policy=FLAT, **service)  # type: ignore[arg-type]
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


async def blobs(scene: Scene) -> list[str]:
    """The keys of every blob the toy's file store holds."""
    files = scene.service.files
    return [
        b.file_key for name in await files.list_buckets("") for b in await files.list_blobs(name)
    ]


def document(scene: Scene, **more: object) -> dict:
    return {
        "label": "Dune, scanned",
        "description": "A scanned copy.",
        "scan_of": scene.book_iri,
        **more,
    }


async def send(
    scene: Scene,
    method: str = "POST",
    url: str | None = None,
    *,
    who: str = "ada",
    data: bytes = b"%PDF-1.7 a scan",
    name: str = "dune.pdf",
    doc: dict | None = None,
    **headers: str,
) -> httpx.Response:
    """The multipart body of one scan, sent as ``who``; ``headers`` are added (``If-Match``)."""
    return await scene.http.request(
        method,
        url or f"{scene.tenant}/scans",
        files={"file": (name, data, PDF)},
        data={"document": json.dumps(document(scene) if doc is None else doc)},
        headers=scene.headers(who, **headers),
    )


async def uploaded(scene: Scene, **more: object) -> httpx.Response:
    response = await send(scene, **more)  # type: ignore[arg-type]
    assert response.status_code == 201, response.text
    return response


def multipart_part(name: str, content: bytes, disposition: str = "") -> bytes:
    head = f'Content-Disposition: form-data; name="{name}"{disposition}\r\n\r\n'
    return f"--{BOUNDARY}\r\n{head}".encode() + content + b"\r\n"


def raw_body(
    scene: Scene, *, file_part: str = "file", disposition: str = "", extra: bool = False
) -> bytes:
    """A well-formed upload body, with the named variations; ``extra`` adds a third part."""
    parts = [
        multipart_part("document", json.dumps(document(scene)).encode()),
        multipart_part(file_part, b"x", disposition or '; filename="a.pdf"'),
    ]
    if extra:
        parts.append(multipart_part("file", b"y", '; filename="b.pdf"'))
    return b"".join(parts) + f"--{BOUNDARY}--\r\n".encode()


CSV = b"title,author\n"
CSV_ISBN = b"isbn,title\n"


async def header_has_isbn(
    old: BaseModel | None, new: Book, principal: Principal, reader: AggregateReader
) -> None:
    """Refuse a book whose scans' header lacks the column ``isbn`` (the file is read at each write)."""
    for iri in await reader.find(Scan, scan_of=new.id):
        content = await reader.file_content(iri)
        if content is not None and "isbn" not in content.split(b"\n")[0].decode().split(","):
            raise InvalidBody("the scan's header lacks the column isbn")
