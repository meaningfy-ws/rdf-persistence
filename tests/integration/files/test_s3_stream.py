"""S3FileStore streams a blob against Garage: a large round trip, a write after the tenant is gone, a missing key."""

import hashlib
import io
import os

import pytest

from rdf_persistence.core.domain.exceptions import NotFound, TenantGone
from rdf_persistence.files.adapters.s3 import S3FileStore
from rdf_persistence.testkit.file_store_conformance import run_case

pytestmark = pytest.mark.spec("rp-file-store", "The file store streams a blob", confidence="medium")

MEBIBYTES = 20


@pytest.fixture
def files(garage, toolkit) -> S3FileStore:
    return S3FileStore(
        garage.endpoint, garage.key_id, garage.secret, garage.region, http=toolkit.http
    )


@pytest.mark.spec("rp-file-store", "The file store streams a blob", "a streamed round trip")
async def test_a_twenty_mebibyte_spool_comes_back_with_the_same_digest(files):  # TC-3.1a
    payload = os.urandom(MEBIBYTES * 1024 * 1024)

    async def round_trip(files, bucket):
        await files.write_from(bucket, "big", io.BytesIO(payload))
        sink = io.BytesIO()
        await files.read_into(bucket, "big", sink)
        assert sink.tell() == len(payload), "the sink holds the full length"
        assert hashlib.sha256(sink.getvalue()).digest() == hashlib.sha256(payload).digest(), (
            "the bytes come back identical"
        )

    await run_case(round_trip, files)


@pytest.mark.spec(
    "rp-file-store", "The file store streams a blob", "a streamed put after the tenant is gone"
)
async def test_a_streamed_write_after_the_bucket_is_deleted_is_tenant_gone_and_creates_none(
    files,
):  # TC-3.1b
    async def write_after_delete(files, bucket):
        await files.delete_bucket(bucket)
        with pytest.raises(TenantGone):
            await files.write_from(bucket, "k", io.BytesIO(b"late"))
        assert await files.list_buckets(bucket) == [], "the write created no bucket"
        await files.create_bucket(bucket)  # so that run_case has a bucket to clean up

    await run_case(write_after_delete, files)


async def test_reading_a_missing_key_into_a_sink_is_not_found(files):  # TC-3.1c
    async def read_missing(files, bucket):
        sink = io.BytesIO()
        with pytest.raises(NotFound):
            await files.read_into(bucket, "absent", sink)
        assert sink.getvalue() == b"", "nothing reached the sink"

    await run_case(read_missing, files)
