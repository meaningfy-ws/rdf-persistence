"""How an upload's body is stream-parsed: the digest, a base64 part, the spool (file-routes-per-class D-10)."""

import base64
import hashlib
from collections.abc import AsyncIterator

import pytest

from rdf_persistence.api.services.multipart_stream import parse_stream
from rdf_persistence.core.domain.exceptions import InvalidBody

pytestmark = pytest.mark.spec("rp-file-store", "An upload holds a bounded amount of memory")

BOUNDARY = "xBOUNDARYx"
CONTENT_TYPE = f"multipart/form-data; boundary={BOUNDARY}"
LIMITS = {"max_file_bytes": 100_000, "max_document_bytes": 1000}
DOCUMENT = b'{"label": "Dune"}'
DATA = bytes(range(256)) * 40


def body_of(file_headers: str, file_bytes: bytes) -> bytes:
    head = f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="document"\r\n\r\n'.encode()
    file_head = f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="file"{file_headers}\r\n\r\n'
    return (
        head
        + DOCUMENT
        + b"\r\n"
        + file_head.encode()
        + file_bytes
        + f"\r\n--{BOUNDARY}--\r\n".encode()
    )


async def chunks_of(body: bytes, size: int) -> AsyncIterator[bytes]:
    for start in range(0, len(body), size):
        yield body[start : start + size]


@pytest.mark.parametrize("size", [1, 5, 64, 100_000], ids=lambda n: f"{n}-byte-chunks")
async def test_the_digest_and_size_are_of_the_file_whatever_the_chunking(size: int) -> None:
    body = body_of('; filename="a.bin"', DATA)
    parts = await parse_stream(CONTENT_TYPE, chunks_of(body, size), **LIMITS)
    with parts.file:
        assert parts.file.read() == DATA, "the spool holds the file's bytes from its start"
    assert (parts.size, parts.sha256) == (len(DATA), hashlib.sha256(DATA).hexdigest()), (
        "the size and the SHA-256 are the file's, whatever the chunking"
    )


@pytest.mark.parametrize("size", [1, 3, 4, 7, 100_000], ids=lambda n: f"{n}-byte-chunks")
async def test_tc_3_2d_a_base64_file_part_is_stored_decoded_and_digested_decoded(
    size: int,
) -> None:
    encoded = base64.encodebytes(DATA).replace(b"\n", b"\r\n")  # wrapped at 76 characters
    body = body_of("\r\nContent-Transfer-Encoding: base64", encoded)
    parts = await parse_stream(CONTENT_TYPE, chunks_of(body, size), **LIMITS)
    with parts.file:
        assert parts.file.read() == DATA, "the decoded bytes are stored"
    assert (parts.size, parts.sha256) == (len(DATA), hashlib.sha256(DATA).hexdigest()), (
        "the size and the digest are of the decoded bytes"
    )


@pytest.mark.spec(
    "rp-file-store",
    "An upload holds a bounded amount of memory",
    "a boundary RFC 2046 does not allow",
)
@pytest.mark.parametrize(
    ("boundary", "taken"),
    [
        pytest.param("b" * 70, True, id="70-is-allowed"),
        pytest.param("b" * 71, False, id="71-is-refused"),
        pytest.param("b" * 300, False, id="300-is-refused"),
        pytest.param("", False, id="empty-is-refused"),
    ],
)
async def test_a_boundary_of_one_to_seventy_characters_is_taken(boundary: str, taken: bool) -> None:
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"\r\n\r\n'.encode()
        + DOCUMENT
        + f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="file"\r\n\r\n'.encode()
        + b"data"
        + f"\r\n--{boundary}--\r\n".encode()
    )
    content_type = f'multipart/form-data; boundary="{boundary}"'
    if taken:
        parts = await parse_stream(content_type, chunks_of(body, 64), **LIMITS)
        parts.file.close()
    else:
        with pytest.raises(InvalidBody):
            await parse_stream(content_type, chunks_of(body, 64), **LIMITS)


@pytest.mark.parametrize(
    ("encoding", "payload"),
    [
        pytest.param("base64", b"not base64 !!", id="bad-base64"),
        pytest.param("base64", b"QUJDRA", id="truncated-base64"),
        pytest.param("quoted-printable", b"a=3Db", id="unsupported-encoding"),
    ],
)
async def test_a_file_part_that_does_not_decode_is_refused(encoding: str, payload: bytes) -> None:
    body = body_of(f"\r\nContent-Transfer-Encoding: {encoding}", payload)
    with pytest.raises(InvalidBody):
        await parse_stream(CONTENT_TYPE, chunks_of(body, 7), **LIMITS)


@pytest.mark.spec(
    "rp-service-api", "The router serves a file's content", "a media type no header can carry"
)
@pytest.mark.parametrize(
    ("media_type", "taken"),
    [
        pytest.param("text/plain; title=\u00ff", True, id="U+00FF-is-taken"),
        pytest.param("text/plain; title=\u0100", False, id="U+0100-is-refused"),
    ],
)
async def test_a_media_type_no_header_can_carry_is_refused(media_type: str, taken: bool) -> None:
    body = body_of(f"\r\nContent-Type: {media_type}", b"data")
    if taken:
        parts = await parse_stream(CONTENT_TYPE, chunks_of(body, 64), **LIMITS)
        parts.file.close()
        assert "\u00ff" in parts.media_type, "a character a header can carry is kept"
    else:
        with pytest.raises(InvalidBody, match="media type"):
            await parse_stream(CONTENT_TYPE, chunks_of(body, 64), **LIMITS)


@pytest.mark.spec(
    "rp-service-api", "The router serves a file's content", "a media type that ends in a space"
)
async def test_a_space_at_the_end_of_a_media_type_is_dropped() -> None:
    body = body_of("\r\nContent-Type: text/plain ", b"data")
    parts = await parse_stream(CONTENT_TYPE, chunks_of(body, 64), **LIMITS)
    parts.file.close()
    assert parts.media_type == "text/plain", "the space, which no header can end in, is not kept"
