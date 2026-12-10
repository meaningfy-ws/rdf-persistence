"""Steps of ``file_routes.feature``: a scan uploaded, read back and refused over REST (rp-service-api)."""

import asyncio
import hashlib
import json
from collections.abc import Awaitable

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from tests.scene import Scene
from tests.toy_service import ToyService

REQUIREMENT = "The router serves a file's content"
pytestmark = pytest.mark.spec("rp-service-api", REQUIREMENT, "a scan is uploaded and read back")
SPEC_SCENARIOS = {
    "A file route on an aggregate of another class": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "a file route on an aggregate of another class"
    ),
    "A file over the limit is refused": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "a file over the limit is refused"
    ),
    "The client may not set the digest": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "the client may not set the digest"
    ),
    "The title of a scan is changed": pytest.mark.spec(
        "rp-service-api",
        "A file's document is changed without its bytes",
        "the title of a scan is changed",
    ),
}

scenarios("file_routes.feature")

LIBRARIAN = "ada"
PDF = "application/pdf"
FLAT = IriPolicy(aggregate_template="{tenant}/{id}")  # a book and a scan of one id share an IRI
KILOBYTE = 1024


class Run:
    """One service, a tenant with a book, and the answer last seen."""

    def __init__(self) -> None:
        self.toy: ToyService
        self.scene: Scene
        self.answer: httpx.Response
        self.stored_scan: httpx.Response
        self.sent = b""

    def do[T](self, step: Awaitable[T]) -> T:
        return asyncio.run(step)

    def start(self, **service: int) -> None:
        self.toy = ToyService(iri_policy=FLAT, **service)

        async def set_up() -> Scene:
            await self.toy.kit.tenancy.ensure_system_database()
            async with self.toy.client() as http:
                return await Scene.set_up(self.toy, http)

        self.scene = self.do(set_up())

    async def post(self, data: bytes, **more: str) -> httpx.Response:
        scene = self.scene
        document = {"label": "Dune, scanned", "description": "A scan.", "scan_of": scene.book_iri}
        async with self.toy.client() as http:
            return await http.post(
                f"{scene.tenant}/scans",
                files={"file": ("dune.pdf", data, PDF)},
                data={"document": json.dumps({**document, **more})},
                headers=scene.headers(LIBRARIAN),
            )

    async def stored(self) -> tuple[int, int]:
        """How many scans are listed and how many blobs the file store holds."""
        scene, files = self.scene, self.toy.files
        async with self.toy.client() as http:
            listing = await http.get(f"{scene.tenant}/scans", headers=scene.headers(LIBRARIAN))
        blobs = [b for name in await files.list_buckets("") for b in await files.list_blobs(name)]
        return listing.json()["total"], len(blobs)


@pytest.fixture
def run() -> Run:
    return Run()


@given("a book b1 in a tenant")
def _book(run: Run) -> None:
    run.start()


@given(parsers.parse("a book b1 in a tenant that takes files of at most {limit:d} bytes"))
def _limited(run: Run, limit: int) -> None:
    run.start(max_file_bytes=limit)


@when("the librarian posts a 120 kB PDF scan of b1")
def _post_pdf(run: Run) -> None:
    run.sent = bytes(range(256)) * (120 * KILOBYTE // 256)
    run.answer = run.do(run.post(run.sent))


@when(parsers.parse("the librarian posts a scan of b1 of {size:d} bytes"))
def _post_big(run: Run, size: int) -> None:
    run.answer = run.do(run.post(b"x" * size))


@when("the librarian posts a scan of b1 whose document holds a sha256")
def _post_digest(run: Run) -> None:
    run.answer = run.do(run.post(b"x", sha256="0" * 64))


@when("the librarian deletes b1 through the scans route with b1's ETag")
def _delete_other(run: Run) -> None:
    scene = run.scene
    url = f"{scene.tenant}/scans/{scene.book.rsplit('/', 1)[1]}"

    async def delete() -> httpx.Response:
        async with run.toy.client() as http:
            headers = scene.headers(LIBRARIAN, **{"If-Match": scene.book_etag})
            return await http.delete(url, headers=headers)

    run.answer = run.do(delete())


@given("a scan of b1 is stored")
def _stored_scan(run: Run) -> None:
    run.sent = b"%PDF-1.7 a scan"
    run.stored_scan = run.do(run.post(run.sent))
    assert run.stored_scan.status_code == 201, run.stored_scan.text


@when("the librarian puts the scan's document with a new title and its ETag")
def _change_title(run: Run) -> None:
    scene, scan = run.scene, run.stored_scan
    document = {"label": "Dune, rescanned", "description": "A scan.", "scan_of": scene.book_iri}

    async def change() -> httpx.Response:
        async with run.toy.client() as http:
            headers = scene.headers(LIBRARIAN, **{"If-Match": scan.headers["etag"]})
            return await http.put(scan.headers["location"], json=document, headers=headers)

    run.answer = run.do(change())


@then(parsers.parse("the answer is {status:d}"))
def _status(run: Run, status: int) -> None:
    assert run.answer.status_code == status, run.answer.text


@then("the answer is 422 naming sha256")
def _names_digest(run: Run) -> None:
    assert run.answer.status_code == 422, run.answer.text
    assert "sha256" in run.answer.json()["detail"], "the refused slot is named"


@then("the scan's byte size is 122880 and its digest is the PDF's")
def _metadata(run: Run) -> None:
    body = run.answer.json()
    assert body["byte_size"] == 122_880, "the size is the bytes sent"
    assert body["sha256"] == hashlib.sha256(run.sent).hexdigest(), "the digest is the bytes'"


@then("the scan's content is the same bytes as application/pdf, not to be sniffed")
def _content(run: Run) -> None:
    async def read() -> httpx.Response:
        async with run.toy.client() as http:
            url = f"{run.answer.headers['location']}/content"
            return await http.get(url, headers=run.scene.headers(LIBRARIAN))

    read_back = run.do(read())
    assert read_back.content == run.sent, "the same bytes"
    assert read_back.headers["content-type"] == PDF, "the stored media type"
    assert read_back.headers["x-content-type-options"] == "nosniff", "the browser may not sniff"


@then("the scan has the new title, with its digest and its content unchanged")
def _retitled(run: Run) -> None:
    body = run.answer.json()
    assert body["label"] == "Dune, rescanned", "the title is the new one"
    assert body["sha256"] == hashlib.sha256(run.sent).hexdigest(), "the digest is the bytes'"
    assert run.answer.headers["etag"] != run.stored_scan.headers["etag"], "the version moved"

    async def read() -> httpx.Response:
        async with run.toy.client() as http:
            url = f"{run.stored_scan.headers['location']}/content"
            return await http.get(url, headers=run.scene.headers(LIBRARIAN))

    assert run.do(read()).content == run.sent, "the same bytes"


@then("b1 is unchanged")
def _unchanged(run: Run) -> None:
    async def read() -> httpx.Response:
        async with run.toy.client() as http:
            return await http.get(run.scene.book, headers=run.scene.headers(LIBRARIAN))

    assert run.do(read()).headers["etag"] == run.scene.book_etag, "the book kept its version"


@then("no scan and no blob is stored")
def _nothing(run: Run) -> None:
    assert run.do(run.stored()) == (0, 0), "no scan is listed and no blob is kept"
