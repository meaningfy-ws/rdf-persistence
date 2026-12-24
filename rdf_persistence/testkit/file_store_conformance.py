"""The ``FileStore`` conformance suite: one set of cases, run against the fake and against Garage.

Each case takes a file store and the name of a fresh bucket. A divergence between the fake and
Garage is a bug in the fake. Run a case with ``run_case``, which creates the bucket and deletes it
(and any ``<bucket>-*`` the case made) afterwards.
"""

import io
import uuid
from collections.abc import Awaitable, Callable

import pytest

from rdf_persistence.core.domain.exceptions import Conflict, NotFound, TenantGone
from rdf_persistence.files.services.files import FileStore

KEY = "blob"
AWKWARD_KEY = "folder/ä b+c.bin"
BINARY = b"\x00\xff bytes \r\n"

Case = Callable[[FileStore, str], Awaitable[None]]


async def blob_comes_back_byte_for_byte(files: FileStore, bucket: str) -> None:
    await files.put(bucket, KEY, BINARY)
    assert await files.get(bucket, KEY) == BINARY


async def empty_blob_round_trips(files: FileStore, bucket: str) -> None:
    await files.put(bucket, KEY, b"")
    assert await files.get(bucket, KEY) == b""


async def key_with_special_characters_round_trips(files: FileStore, bucket: str) -> None:
    await files.put(bucket, AWKWARD_KEY, BINARY)
    assert await files.get(bucket, AWKWARD_KEY) == BINARY


async def put_replaces_the_blob(files: FileStore, bucket: str) -> None:
    await files.put(bucket, KEY, b"old")
    await files.put(bucket, KEY, b"new")
    assert await files.get(bucket, KEY) == b"new"


async def missing_blob_is_not_found(files: FileStore, bucket: str) -> None:
    with pytest.raises(NotFound):
        await files.get(bucket, KEY)


async def deleted_blob_is_gone_and_deleting_it_again_is_harmless(
    files: FileStore, bucket: str
) -> None:
    await files.put(bucket, KEY, b"x")
    await files.delete(bucket, KEY)
    await files.delete(bucket, KEY)
    with pytest.raises(NotFound):
        await files.get(bucket, KEY)


async def existing_bucket_is_conflict(files: FileStore, bucket: str) -> None:
    with pytest.raises(Conflict):
        await files.create_bucket(bucket)


async def buckets_are_listed_by_prefix_in_name_order(files: FileStore, bucket: str) -> None:
    second, first = f"{bucket}-b", f"{bucket}-a"
    await files.create_bucket(second)
    await files.create_bucket(first)
    assert await files.list_buckets(f"{bucket}-") == [first, second]
    assert await files.list_buckets(bucket) == [bucket, first, second], "the prefix is a prefix"


async def deleting_a_bucket_removes_its_blobs_and_the_bucket(files: FileStore, bucket: str) -> None:
    for key in (KEY, AWKWARD_KEY):
        await files.put(bucket, key, b"x")
    await files.delete_bucket(bucket)
    assert await files.list_buckets(bucket) == [], "the bucket is gone"
    with pytest.raises(TenantGone):
        await files.get(bucket, KEY)


async def deleting_a_missing_bucket_is_not_found(files: FileStore, bucket: str) -> None:
    with pytest.raises(NotFound):
        await files.delete_bucket(f"{bucket}-missing")


async def object_operations_on_a_missing_bucket_are_tenant_gone_and_create_nothing(
    files: FileStore, bucket: str
) -> None:
    missing = f"{bucket}-missing"
    with pytest.raises(TenantGone):
        await files.put(missing, KEY, b"x")
    with pytest.raises(TenantGone):
        await files.get(missing, KEY)
    with pytest.raises(TenantGone):
        await files.delete(missing, KEY)
    assert await files.list_buckets(missing) == [], "no bucket was created"


async def blobs_are_listed_in_key_order_with_their_modified_time(
    files: FileStore, bucket: str
) -> None:
    assert await files.list_blobs(bucket) == [], "an empty bucket lists nothing"
    for key in ("b", AWKWARD_KEY, "a"):
        await files.put(bucket, key, b"x")
    entries = await files.list_blobs(bucket)
    assert [entry.file_key for entry in entries] == sorted(["a", "b", AWKWARD_KEY])
    assert all(entry.modified.tzinfo is not None for entry in entries), "modified is timezone-aware"


async def listing_a_missing_bucket_is_tenant_gone(files: FileStore, bucket: str) -> None:
    with pytest.raises(TenantGone):
        await files.list_blobs(f"{bucket}-missing")


async def a_streamed_blob_comes_back_byte_for_byte(files: FileStore, bucket: str) -> None:
    await files.write_from(bucket, KEY, io.BytesIO(BINARY))
    sink = io.BytesIO()
    await files.read_into(bucket, KEY, sink)
    assert sink.getvalue() == BINARY


async def streaming_a_missing_blob_is_not_found(files: FileStore, bucket: str) -> None:
    with pytest.raises(NotFound):
        await files.read_into(bucket, KEY, io.BytesIO())


CASES: tuple[Case, ...] = (
    a_streamed_blob_comes_back_byte_for_byte,
    streaming_a_missing_blob_is_not_found,
    blob_comes_back_byte_for_byte,
    empty_blob_round_trips,
    key_with_special_characters_round_trips,
    put_replaces_the_blob,
    missing_blob_is_not_found,
    deleted_blob_is_gone_and_deleting_it_again_is_harmless,
    existing_bucket_is_conflict,
    buckets_are_listed_by_prefix_in_name_order,
    deleting_a_bucket_removes_its_blobs_and_the_bucket,
    deleting_a_missing_bucket_is_not_found,
    object_operations_on_a_missing_bucket_are_tenant_gone_and_create_nothing,
    blobs_are_listed_in_key_order_with_their_modified_time,
    listing_a_missing_bucket_is_tenant_gone,
)


async def run_case(case: Case, files: FileStore) -> None:
    """Run one case in a fresh bucket, then delete it and every ``<bucket>-*`` the case left."""
    bucket = f"conf-{uuid.uuid4().hex}"
    await files.create_bucket(bucket)
    try:
        await case(files, bucket)
    finally:
        for name in await files.list_buckets(bucket):
            await files.delete_bucket(name)
