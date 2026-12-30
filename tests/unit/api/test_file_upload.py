"""The parsing of an upload and its file-name rule, at unit level (split-the-api-kit D-9 steps 1 and 2)."""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from rdf_persistence.api.services.file_write import FileWrite
from rdf_persistence.api.services.multipart_stream import parse_stream
from rdf_persistence.api.services.multipart_upload import (
    MAX_NAME_BYTES,
    SERVICE_SLOTS,
    checked_file_name,
    refuse_service_slots,
)
from rdf_persistence.core.domain.exceptions import InvalidBody, PayloadTooLarge
from rdf_persistence.schema.services.vocabulary import metamodel
from tests.toy_service import principal_of
from tests.unit.api.file_scene import BOUNDARY as ROUTE_BOUNDARY
from tests.unit.api.file_scene import blobs, document, raw_body, send, served, uploaded
from tests.unit.api.graphql_files import SCAN_TAG, content, scans_with

pytestmark = pytest.mark.spec("rp-service-api", "The router serves a file's content")

BOUNDARY = "xBOUNDARYx"
CONTENT_TYPE = f"multipart/form-data; boundary={BOUNDARY}"
DOCUMENT = b'{"label": "Dune"}'
LIMITS = {"max_file_bytes": 1000, "max_document_bytes": 100}


def part(name: str, content: bytes, disposition: str = "", ctype: str | None = None) -> bytes:
    """One part of a multipart body: its headers, a blank line and its bytes."""
    head = f'Content-Disposition: form-data; name="{name}"{disposition}\r\n'
    head += f"Content-Type: {ctype}\r\n" if ctype else ""
    return f"--{BOUNDARY}\r\n{head}\r\n".encode() + content + b"\r\n"


def body_of(*parts: bytes, closed: bool = True) -> bytes:
    return b"".join(parts) + (f"--{BOUNDARY}--\r\n".encode() if closed else b"")


def named(filename: str) -> bytes:
    """A valid upload whose ``file`` part names itself by the RFC 8187 ``filename*`` (``%``-escapes decode)."""
    return body_of(
        part("document", DOCUMENT),
        part("file", b"x", f"; filename*=UTF-8''{filename}", "text/plain"),
    )


VALID = body_of(
    part("document", DOCUMENT),
    part("file", b"\r\n\r\x00\n", '; filename="a.pdf"', "application/pdf"),
)


async def parse(
    body: bytes, content_type: str = CONTENT_TYPE, *, chunk: int = 7
) -> tuple[bytes, bytes, str | None, str]:
    """The document, the file's bytes, its name and media type of ``body``, fed ``chunk`` bytes at a time."""

    async def chunks() -> AsyncIterator[bytes]:
        for start in range(0, len(body), chunk):
            yield body[start : start + chunk]

    parts = await parse_stream(content_type, chunks(), **LIMITS)
    with parts.file:
        return parts.document, parts.file.read(), parts.name, parts.media_type


async def test_a_valid_body_gives_its_two_parts_byte_for_byte() -> None:
    assert await parse(VALID) == (
        DOCUMENT,
        b"\r\n\r\x00\n",
        "a.pdf",
        "application/pdf",
    ), "the document, the file's bytes, its name and its media type"


async def test_a_file_part_without_a_type_or_name_is_an_octet_stream_with_no_name() -> None:
    body = body_of(part("document", DOCUMENT), part("file", b"x"))
    assert (await parse(body))[2:] == (None, "application/octet-stream")


# TC-5.2k: a body the parser or the part rule refuses is a 422
MALFORMED = [
    pytest.param(b"just some text", id="not-multipart"),
    pytest.param(
        body_of(part("document", DOCUMENT), part("file", b"x"), closed=False),
        id="no-closing-boundary",
    ),
    pytest.param(
        body_of(part("document", DOCUMENT), part("file", b"x"), part("file", b"y")),
        id="a-third-part",
    ),
    pytest.param(body_of(part("document", DOCUMENT), part("other", b"x")), id="a-part-named-other"),
    pytest.param(body_of(part("file", b"x")), id="no-document"),
]


@pytest.mark.parametrize("body", MALFORMED)
async def test_tc_5_2k_a_malformed_body_is_refused(body: bytes) -> None:
    with pytest.raises(InvalidBody):
        await parse(body)


async def test_a_content_type_with_a_line_break_is_refused() -> None:
    with pytest.raises(InvalidBody):
        await parse(VALID, CONTENT_TYPE + "\r\nX-Evil: 1")


@pytest.mark.parametrize(
    ("size", "part_name", "fits"),
    [
        pytest.param(100, "document", True, id="document-at-the-limit"),
        pytest.param(101, "document", False, id="document-over"),
        pytest.param(1000, "file", True, id="file-at-the-limit"),
        pytest.param(1001, "file", False, id="file-over"),
    ],
)
async def test_a_part_over_its_bound_is_too_large(size: int, part_name: str, fits: bool) -> None:
    sent = {"document": DOCUMENT, "file": b"x", part_name: b"x" * size}
    body = body_of(part("document", sent["document"]), part("file", sent["file"]))
    if fits:
        assert await parse(body), "a part at its bound is taken"
    else:
        with pytest.raises(PayloadTooLarge):
            await parse(body)


# TC-5.2n and the one rule for a file name: (the name, what it becomes, or None when refused)
NAMES = [
    pytest.param("rapport.pdf", "rapport.pdf", id="plain"),
    pytest.param("C%3A%5Cdocs%5Crapport.pdf", "rapport.pdf", id="stripped-of-a-windows-path"),
    pytest.param("..%2F..%2Fetc%2Fpasswd", "passwd", id="stripped-of-a-unix-path"),
    pytest.param("a" * MAX_NAME_BYTES, "a" * MAX_NAME_BYTES, id="at-255-bytes"),
    pytest.param("a" * (MAX_NAME_BYTES + 1), None, id="over-255-bytes"),
    pytest.param("%C3%A9" * 128, None, id="over-255-bytes-in-utf-8-though-128-characters"),
    pytest.param("a%0D%0Ab.pdf", None, id="carriage-return-line-feed"),
    pytest.param("a%00b.pdf", None, id="nul"),
    pytest.param("a%7Fb.pdf", None, id="delete"),
]


@pytest.mark.parametrize(("filename", "kept"), NAMES)
async def test_tc_5_2n_a_file_name_is_stripped_of_its_path_or_refused(
    filename: str, kept: str | None
) -> None:
    if kept is None:
        with pytest.raises(InvalidBody):
            await parse(named(filename))
    else:
        assert (await parse(named(filename)))[2] == kept


def test_a_name_that_is_only_a_path_is_no_name() -> None:
    assert checked_file_name("docs/") is None, "nothing is left of it"


@pytest.mark.parametrize("slot", SERVICE_SLOTS)
def test_tc_5_2b_a_document_naming_a_slot_the_service_sets_is_refused_by_name(slot: str) -> None:
    with pytest.raises(InvalidBody, match=slot):
        refuse_service_slots(b'{"label": "Dune", "%s": "x"}' % slot.encode())


@pytest.mark.parametrize(
    "document",
    [b'{"label": "Dune"}', b"[1]", b"not json", b"[" * 200_000 + b"]" * 200_000],
    ids=["an-object", "a-list", "not-json", "nested-past-the-parser"],
)
def test_a_document_without_such_a_slot_is_left_to_the_parser(document: bytes) -> None:
    refuse_service_slots(document)


@pytest.mark.spec(
    "rp-file-store",
    "A file class takes the media type from the extension",
    "the extension wins over the client's type",
)
@pytest.mark.parametrize(
    ("path", "doc", "stored"),
    [
        ("catalogue-files", {"label": "Catalogue"}, "text/turtle"),
        ("scans", None, "application/pdf"),
    ],
    ids=["tag", "no-tag"],
)
async def test_tc_2_2d_e_the_tag_decides_whether_the_extension_wins(
    path: str, doc: dict | None, stored: str
) -> None:
    async with served() as scene:
        created = await uploaded(
            scene,
            url=f"{scene.tenant}/{path}",
            name="cat.ttl",
            doc=doc,
            data=b"<urn:a> <urn:p> <urn:b> .",
        )
        assert created.json()["media_type"] == stored, (
            f"{path} stores {stored} for cat.ttl sent as PDF"
        )


@pytest.mark.spec(
    "rp-file-store",
    "A file class takes the media type from the extension",
    "a SPARQL query file",
)
async def test_a_sparql_query_file_is_stored_and_downloaded_with_its_media_type(
    tmp_path: Path,
) -> None:
    tagged = f"{SCAN_TAG}      rp_media_type_from_extension: true\n"
    query = b"SELECT (COUNT(*) AS ?n) { ?s ?p ?o }"
    async with served(schema=scans_with(tmp_path, SCAN_TAG, tagged)) as scene:
        created = await uploaded(scene, name="count.rq", data=query)
        assert created.json()["media_type"] == "application/sparql-query", "though sent as PDF"
        read = await content(scene, created.json()["id"])
        old = await uploaded(scene, name="count.zzz", data=query)
        replaced = await send(
            scene,
            "PUT",
            f"{old.headers['location']}/content",
            name="count.rq",
            data=query,
            **{"If-Match": old.headers["etag"]},
        )
    assert old.json()["media_type"] == "application/octet-stream", "a file stored without the type"
    assert replaced.json()["media_type"] == "application/sparql-query", "its bytes replaced"
    assert read.content == query, "the bytes as sent"
    assert read.headers["content-type"] == "application/sparql-query", "the stored type"
    assert read.headers["content-disposition"].startswith("attachment"), "never shown inline"
    assert read.headers["x-content-type-options"] == "nosniff", "and never sniffed"


@pytest.mark.spec(
    "rp-file-store", "A file replacement takes one session", "one session per replacement"
)
async def test_tc_1_5g_a_replacement_and_a_document_change_each_open_one_tenant_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with served() as scene:
        created = await uploaded(scene)
        kit, cls = scene.service.kit, scene.service.kit.documents.aggregates["scans"]
        iri, who = created.json()["id"], principal_of("ada")
        async with kit.session(scene.tenant_iri, who) as session:
            version = (await session.get_graph(iri))[2]
        opened: list[str] = []
        real = kit.tenancy.tenant_session

        def spy(*args: Any, **kwargs: Any) -> Any:
            if args[1].id == who:  # the event relay's own sessions are the toolkit's
                opened.append("session")
            return real(*args, **kwargs)

        monkeypatch.setattr(kit.tenancy, "tenant_session", spy)
        form = f"multipart/form-data; boundary={ROUTE_BOUNDARY}"
        _, replaced = await kit.upload(
            scene.tenant_iri,
            who,
            cls,
            "scans",
            form,
            raw_body(scene),
            replacing=iri,
            if_version=version,
            guard=None,
        )
        assert opened == ["session"], "the bytes replacement opened one session"
        opened.clear()
        await kit.change_document(
            scene.tenant_iri,
            who,
            cls,
            iri,
            json.dumps(document(scene, label="Again")).encode(),
            replaced[2],
            guard=None,
        )
        assert opened == ["session"], "the document change opened one session"


@pytest.mark.spec(
    "rp-file-store",
    "A cancelled upload leaves no blob",
    "the client goes away during the write",
)
@pytest.mark.parametrize("replacing", [False, True], ids=["new", "replacement"])
async def test_tc_3_4a_an_upload_cancelled_in_its_write_session_leaves_no_blob(
    monkeypatch: pytest.MonkeyPatch, replacing: bool
) -> None:
    async with served() as scene:
        created = await uploaded(scene)
        kit, cls = scene.service.kit, scene.service.kit.documents.aggregates["scans"]
        who = principal_of("ada")
        iri = created.json()["id"]
        async with kit.session(scene.tenant_iri, who) as session:
            version = (await session.get_graph(iri))[2]
        before = await blobs(scene)
        entered, never = asyncio.Event(), asyncio.Event()

        async def waits(*args: Any, **kwargs: Any) -> None:
            entered.set()
            await never.wait()  # the write session awaits the store

        monkeypatch.setattr(FileWrite, "replace" if replacing else "add", waits)  # X3
        call = asyncio.create_task(
            kit.upload(
                scene.tenant_iri,
                who,
                cls,
                "scans",
                f"multipart/form-data; boundary={ROUTE_BOUNDARY}",
                raw_body(scene),
                replacing=iri if replacing else None,
                if_version=version if replacing else None,
                guard=None,
            )
        )
        await entered.wait()
        assert len(await blobs(scene)) == len(before) + 1, "the new blob is in the store"
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call
        assert await blobs(scene) == before, "the cancelled upload's blob is deleted"


@pytest.mark.spec(
    "rp-file-store",
    "A cancelled upload leaves no blob",
    "the client goes away after the commit",
)
@pytest.mark.parametrize("replacing", [False, True], ids=["new", "replacement"])
async def test_tc_3_4f_an_upload_cancelled_after_its_commit_keeps_its_blob(
    monkeypatch: pytest.MonkeyPatch, replacing: bool
) -> None:
    async with served() as scene:
        created = await uploaded(scene)
        kit, cls = scene.service.kit, scene.service.kit.documents.aggregates["scans"]
        who = principal_of("ada")
        iri = created.json()["id"]
        async with kit.session(scene.tenant_iri, who) as session:
            version = (await session.get_graph(iri))[2]
        before = await blobs(scene)
        entered, never = asyncio.Event(), asyncio.Event()
        name = "replace" if replacing else "add"
        real = getattr(FileWrite, name)

        async def commits_then_waits(*args: Any, **kwargs: Any) -> Any:
            await real(*args, **kwargs)  # the write commits
            entered.set()
            await never.wait()  # then the answer is awaited

        monkeypatch.setattr(FileWrite, name, commits_then_waits)  # X3
        call = asyncio.create_task(
            kit.upload(
                scene.tenant_iri,
                who,
                cls,
                "scans",
                f"multipart/form-data; boundary={ROUTE_BOUNDARY}",
                raw_body(scene),
                replacing=iri if replacing else None,
                if_version=version if replacing else None,
                guard=None,
            )
        )
        await entered.wait()
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call
        assert len(await blobs(scene)) == len(before) + 1, "the committed upload's blob is kept"


def test_the_refused_slots_are_the_stored_file_slots_that_are_not_internal() -> None:
    view = metamodel()
    wanted = {
        name
        for name in view.class_slots("StoredFile")
        if "internal" not in view.get_slot(name).annotations
    }
    assert set(SERVICE_SLOTS) == wanted, "the list follows rp_files.yaml"
