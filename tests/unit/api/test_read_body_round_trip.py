"""A read body goes back unchanged (generic-write-contract PD-1, DEC-2; spec rp-service-api).

For every client-written class of the toy, and the tenant root: a JSON read, PUT back with its ``ETag``,
is accepted and stores the same triples; the same body is accepted as the only operation of a batch; a
``type`` naming an unrelated class is refused.
"""

import json

import pytest

from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.testkit import assert_isomorphic
from tests.read_bodies import CLASSES, Reads
from tests.scene import Scene
from tests.toy_service import DUNE_BODY

pytestmark = pytest.mark.spec(
    "rp-service-api", "A read body goes back unchanged", "a type of another class"
)


@pytest.fixture
async def reads(scene: Scene) -> Reads:
    return Reads(scene)


@pytest.mark.spec(
    "rp-service-api", "A read body goes back unchanged", "every class written by clients"
)
@pytest.mark.parametrize(("rp_path", "cls"), CLASSES)
async def test_a_read_body_put_back_is_accepted_and_stores_the_same_triples(
    reads: Reads, rp_path: str, cls: str
) -> None:
    url, read = await reads.of(rp_path, cls)
    before = await reads.turtle(url)

    answer = await reads.put(url, read)

    assert answer.status_code == 200, f"{cls}: {answer.text}"
    assert_isomorphic(await reads.turtle(url), before)


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged")
@pytest.mark.parametrize("media_type", [JSON, JSON_LD])
@pytest.mark.parametrize("number", [10**21, -(10**21)])
async def test_a_read_body_with_a_large_whole_number_is_accepted_back(
    scene: Scene, number: int, media_type: str
) -> None:
    headers = scene.headers("ada", **{"Accept": media_type, "Content-Type": media_type})
    body = {**DUNE_BODY, "chapters": [{"number": number}]}
    made = await scene.http.post(f"{scene.tenant}/books", json=body, headers=scene.headers("ada"))
    assert made.status_code == 201, made.text
    url = made.headers["location"]
    read = await scene.http.get(url, headers=headers)

    answer = await scene.http.put(
        url, content=read.content, headers={**headers, "If-Match": read.headers["etag"]}
    )

    assert answer.status_code == 200, answer.text
    again = await scene.http.get(url, headers=scene.headers("ada"))
    assert again.json()["chapters"][0]["number"] == number


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged", "in a batch")
@pytest.mark.parametrize(("rp_path", "cls"), CLASSES)
async def test_a_read_body_is_accepted_as_the_only_operation_of_a_batch(
    reads: Reads, rp_path: str, cls: str
) -> None:
    url, read = await reads.of(rp_path, cls)
    operation = {
        "method": "PUT",
        "rp_path": rp_path,
        "id": url.rsplit("/", 1)[1],
        "if_match": read.headers["etag"],
        "body": read.json(),
    }

    answer = await reads.http.post(
        f"{reads.scene.tenant}/rp-transactions",
        json={"operations": [operation]},
        headers=reads.headers,
    )

    assert answer.status_code == 200, f"{cls}: {answer.text}"


@pytest.mark.spec("rp-service-api", "A read body goes back unchanged", "the tenant root")
async def test_the_tenant_root_read_body_put_back_is_accepted_and_stores_the_same_triples(
    reads: Reads,
) -> None:
    url, read = await reads.read(reads.scene.tenant)
    before = await reads.turtle(url)

    answer = await reads.put(url, read)

    assert answer.status_code == 200, answer.text
    assert_isomorphic(await reads.turtle(url), before)


async def test_a_body_typed_as_an_unrelated_class_is_refused(reads: Reads) -> None:
    url, read = await reads.of("books", "Book")

    typed_author = json.dumps({**read.json(), "type": "Author"}).encode()
    answer = await reads.put(url, read, content=typed_author)

    assert answer.status_code == 422, f"a Book typed Author: {answer.text}"
