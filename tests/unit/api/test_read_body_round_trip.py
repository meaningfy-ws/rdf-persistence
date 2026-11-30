"""A read body goes back unchanged (generic-write-contract PD-1, DEC-2; spec rp-service-api).

For every client-written class of the toy, and the tenant root: a JSON read, PUT back with its ``ETag``,
is accepted and stores the same triples; the same body is accepted as the only operation of a batch; a
``type`` naming an unrelated class is refused.
"""

import json
from collections.abc import Awaitable, Callable

import httpx
import pytest
from rdflib import Graph

from rdf_persistence.core.domain.media import JSON, TURTLE
from rdf_persistence.schema.services.schema_structure import is_service_written, stored_file_class
from rdf_persistence.testkit import assert_isomorphic
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, ToyService
from tests.unit.api.cascade_shelves import AUTHOR_BODY, SHELF_BODY

Made = Callable[[str, dict], Awaitable[str]]  # (rp_path, body) -> the IRI of the aggregate created
LABELLED = {"label": "A", "description": "Described."}


def _client_written() -> list[tuple[str, str]]:
    """``(rp_path, class name)`` of every class a client writes through the generic routes."""
    kit = ToyService().kit
    stored = stored_file_class(kit.view)
    return [
        (rp_path, cls.name)
        for rp_path, cls in kit.documents.aggregates.items()
        if not is_service_written(kit.view, cls, stored_file=stored)
    ]


async def _audit_result(made: Made) -> dict:
    return {**LABELLED, "of_audit": await made("audits", LABELLED)}


async def _audit_finding(made: Made) -> dict:
    audit = await made("audits", LABELLED)
    result = await made("audit-results", {**LABELLED, "of_audit": audit})
    return {**LABELLED, "of_result": result}


async def _display(made: Made) -> dict:
    return {**LABELLED, "features": [await made("books", DUNE_BODY)]}


async def _loan(made: Made) -> dict:
    return {**LABELLED, "lends": await made("magazines", LABELLED)}


async def _plain(body: dict) -> dict:
    return body


# The body each class is created from: Book carries a chapter and a note, so its parts carry ``type``.
BUILDERS: dict[str, Callable[[Made], Awaitable[dict]]] = {
    "books": lambda made: _plain(DUNE_BODY),
    "shelves": lambda made: _plain(SHELF_BODY),
    "book-collections": lambda made: _plain({**LABELLED, "member_class": "Book"}),
    "displays": _display,
    "authors": lambda made: _plain(AUTHOR_BODY),
    "magazines": lambda made: _plain(LABELLED),
    "pamphlets": lambda made: _plain(LABELLED),
    "loans": _loan,
    "reviews": lambda made: _plain(LABELLED),
    "audits": lambda made: _plain(LABELLED),
    "audit-results": _audit_result,
    "audit-findings": _audit_finding,
}
CLASSES = _client_written()


class Reads:
    """The tenant of a scene, with the aggregates a test creates and reads back."""

    def __init__(self, scene: Scene) -> None:
        self.scene, self.http = scene, scene.http
        self.headers = scene.headers("ada")

    async def made(self, rp_path: str, body: dict) -> str:
        created = await self.http.post(
            f"{self.scene.tenant}/{rp_path}", json=body, headers=self.headers
        )
        assert created.status_code == 201, f"{rp_path}: {created.text}"
        return str(created.json()["id"])

    async def of(self, rp_path: str, cls: str) -> tuple[str, httpx.Response]:
        """The URL of one aggregate of the class, created from its builder, and its JSON read."""
        builder = BUILDERS.get(rp_path)
        if builder is None:
            pytest.fail(f"{cls} ({rp_path}) is client-written and has no body builder")
        iri = await self.made(rp_path, await builder(self.made))
        return await self.read(f"{self.scene.tenant}/{rp_path}/{iri.rsplit('/', 1)[1]}")

    async def read(self, url: str) -> tuple[str, httpx.Response]:
        got = await self.http.get(url, headers=self.headers)
        assert got.status_code == 200, got.text
        return url, got

    async def turtle(self, url: str) -> Graph:
        got = await self.http.get(url, headers={**self.headers, "Accept": TURTLE})
        assert got.status_code == 200, got.text
        return Graph().parse(data=got.text, format="turtle")

    async def put(
        self, url: str, read: httpx.Response, content: bytes | None = None
    ) -> httpx.Response:
        return await self.http.put(
            url,
            content=read.content if content is None else content,
            headers={**self.headers, "If-Match": read.headers["etag"], "Content-Type": JSON},
        )


@pytest.fixture
async def reads(scene: Scene) -> Reads:
    return Reads(scene)


@pytest.mark.parametrize(("rp_path", "cls"), CLASSES)
async def test_a_read_body_put_back_is_accepted_and_stores_the_same_triples(
    reads: Reads, rp_path: str, cls: str
) -> None:
    url, read = await reads.of(rp_path, cls)
    before = await reads.turtle(url)

    answer = await reads.put(url, read)

    assert answer.status_code == 200, f"{cls}: {answer.text}"
    assert_isomorphic(await reads.turtle(url), before)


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
