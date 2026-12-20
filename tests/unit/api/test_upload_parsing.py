"""Where an upload's body is parsed and hashed (split-the-api-kit DD-27, review findings F6 and F7)."""

import asyncio
import hashlib
import logging
from email.parser import BytesFeedParser
from typing import Any, cast

import pytest

from rdf_persistence.api.services.file_hooks import FileHooks
from rdf_persistence.api.services.file_upload import FileUpload
from rdf_persistence.api.services.multipart_upload import parse_multipart
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.files.services.file_classes import FileClasses
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import TOY_SCHEMA

pytestmark = pytest.mark.spec("rp-service-api", "The router serves a file's content")

BOUNDARY = "xBOUNDARYx"
CONTENT_TYPE = f"multipart/form-data; boundary={BOUNDARY}"
SETTINGS = ServiceSettings(
    base="https://example.org/",
    prefix="acme",
    tenant_segment="libraries",
    creator_role="owner",
    roles_claim="roles",
)
LIMITS = {"max_file_bytes": 10_000, "max_document_bytes": 1000}


def body_with(document: bytes) -> bytes:
    def part(name: str, content: bytes) -> bytes:
        head = f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
        return head.encode() + content + b"\r\n"

    return part("document", document) + part("file", b"x" * 4096) + f"--{BOUNDARY}--\r\n".encode()


def test_the_body_is_fed_to_the_parser_as_its_own_chunk_never_joined_to_the_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = body_with(b'{"label": "Dune"}')
    fed: list[bytes] = []
    original = BytesFeedParser.feed

    def spy(self: BytesFeedParser, data: bytes) -> None:
        fed.append(data)
        original(self, data)

    monkeypatch.setattr(
        BytesFeedParser, "feed", spy
    )  # X2: a pass-through spy on what the parser is fed
    parse_multipart(CONTENT_TYPE, body, **LIMITS)
    assert any(chunk is body for chunk in fed), (
        "the body object itself reached the parser, not a copy joined to the header"
    )


def test_the_digest_is_computed_off_the_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    # A document naming a service slot is refused right after the parse, so no port is reached.
    body = body_with(b'{"byte_size": 1}')
    on_loop: list[bool] = []
    original = hashlib.sha256

    def spy(*args: Any, **kwargs: Any) -> Any:
        try:
            asyncio.get_running_loop()
            on_loop.append(True)
        except RuntimeError:
            on_loop.append(False)
        return original(*args, **kwargs)

    monkeypatch.setattr(hashlib, "sha256", spy)  # X2: a pass-through spy on where the digest runs
    view = load_schema(TOY_SCHEMA)
    upload = FileUpload(
        cast(Any, None),
        cast(Any, None),
        cast(Any, None),
        cast(Any, None),
        logging.getLogger("t"),
        FileClasses(view, SETTINGS),
        FileHooks(view),
        **LIMITS,
    )

    async def run() -> None:
        with pytest.raises(InvalidBody):
            await upload.upload(
                "t", cast(Any, None), view.get_class("Scan"), "p", CONTENT_TYPE, body, guard=None
            )

    asyncio.run(run())
    assert on_loop == [False], (
        "the digest was computed once, in a worker thread with no running loop"
    )
