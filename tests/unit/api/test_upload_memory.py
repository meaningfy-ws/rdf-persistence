"""An upload holds a bounded amount of memory: the parse and the put of a large file (file-routes-per-class D-10)."""

import json
import tracemalloc
from collections.abc import AsyncIterator
from typing import BinaryIO

import pytest

from rdf_persistence.testkit import FakeFileStore
from tests.toy_service import principal_of
from tests.unit.api.file_scene import BOUNDARY, document, served

pytestmark = pytest.mark.spec(
    "rp-file-store", "An upload holds a bounded amount of memory", "a large upload without checks"
)

MIB = 1024 * 1024
FILE_BYTES = 10 * MIB
CHUNK = 64 * 1024
BUDGET = 4 * MIB
FORM = f"multipart/form-data; boundary={BOUNDARY}"


class DroppingStore(FakeFileStore):
    """A file store that reads a streamed blob chunk by chunk and keeps only its length."""

    def __init__(self) -> None:
        super().__init__()
        self.written = 0

    async def write_from(self, bucket: str, key: str, source: BinaryIO) -> None:
        while chunk := source.read(CHUNK):
            self.written += len(chunk)


async def body_of(doc: dict, size: int) -> AsyncIterator[bytes]:
    """An upload body of a ``size``-byte file, made chunk by chunk: the test never holds it."""
    head = f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="document"\r\n\r\n'
    yield head.encode() + json.dumps(doc).encode() + b"\r\n"
    yield f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n\r\n'.encode()
    for _ in range(size // CHUNK):
        yield b"x" * CHUNK
    yield f"\r\n--{BOUNDARY}--\r\n".encode()


async def what_the_file_adds(*, validated: bool) -> tuple[int, int, list[int]]:
    """The peak memory a 10 MiB upload adds to a 64 KiB one's, the bytes the store got, the sizes the validator saw.

    The aggregate's own validation (SHACL) needs a few MiB whatever the file is: the difference is
    what the file costs.
    """
    seen: list[int] = []

    async def see(name: str | None, media_type: str, content: bytes) -> None:
        seen.append(len(content))

    store = DroppingStore()
    rules = {"Scan": [see]} if validated else {}
    async with served(files=store, file_validators=rules, max_file_bytes=32 * MIB) as scene:
        kit, cls = scene.service.kit, scene.service.kit.documents.aggregates["scans"]

        async def peak_of_upload(size: int) -> int:
            tracemalloc.start()
            try:
                baseline = tracemalloc.get_traced_memory()[0]
                await kit.upload(
                    scene.tenant_iri,
                    principal_of("ada"),
                    cls,
                    "scans",
                    FORM,
                    body_of(document(scene), size),
                    guard=None,
                )
                return tracemalloc.get_traced_memory()[1] - baseline
            finally:
                tracemalloc.stop()

        await peak_of_upload(CHUNK)  # a first upload warms the caches the peak should not count
        small = await peak_of_upload(CHUNK)
        store.written = 0
        seen.clear()
        large = await peak_of_upload(FILE_BYTES)
    return large - small, store.written, seen


@pytest.mark.parametrize(
    ("validated", "budget"),
    [(False, BUDGET), (True, BUDGET + FILE_BYTES)],
    ids=["no-validator", "a-validator"],
)
async def test_tc_3_2a_b_the_parse_and_the_put_hold_a_bounded_amount_of_memory(
    validated: bool, budget: int
) -> None:
    extra, written, seen = await what_the_file_adds(validated=validated)
    assert written == FILE_BYTES, "the whole file reached the store"
    assert seen == ([FILE_BYTES] if validated else []), "the validator sees the file once, if any"
    assert extra < budget, f"the file added {extra} bytes at the peak, over the {budget} budget"
