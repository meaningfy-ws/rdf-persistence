"""The end-to-end proof: the toy library served over Fuseki, Garage and Zitadel.

Real JWT access tokens of the machine users (JWT-profile grant) are verified against the Zitadel
container's keys. Only public names are used (``assert_public_imports`` checks this very file).
"""

import hashlib
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from rdflib import Graph

from rdf_persistence import Grant, GrantSet, Page, TenantSummary
from rdf_persistence.api import TenantCreate
from rdf_persistence.testkit import assert_isomorphic, assert_public_imports
from tests.e2e.world import LIBRARIAN, World, dune, running_world
from tests.fixtures.library.domain.generated.library import Library
from tests.toy_service import assert_problem, body_of

pytestmark = pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")

JSON, JSON_LD, TURTLE = "application/json", "application/ld+json", "text/turtle"
READER, OUTSIDER, ADMIN = "reader", "outsider", "admin"
SCAN_BYTES = b"%PDF-1.7 a scanned copy of Dune"
SCAN_MEDIA_TYPE = "application/pdf"


@pytest.fixture
async def world(fuseki, garage, zitadel_project) -> AsyncIterator[World]:
    async with running_world(fuseki, garage, zitadel_project) as running:
        yield running


@dataclass(frozen=True)
class Shelf:
    """A library the librarian made, with the reader granted ``reader``, and one book in it."""

    tenant: str
    path: str
    book: str
    book_iri: str
    etag: str


async def grants_of(world: World, tenant: str) -> tuple[GrantSet, str]:
    answer = await world.http.get(f"{tenant}/grants", headers=world.callers.as_(LIBRARIAN))
    assert answer.status_code == 200, answer.text
    return GrantSet.model_validate(answer.json()), answer.headers["etag"]


@pytest.fixture
async def shelf(world: World) -> Shelf:
    http, callers = world.http, world.callers
    root = body_of(Library.model_construct(description="Books for all.", city="Ghent"))
    created = await http.post(
        "/libraries",
        json=TenantCreate(label="Ghent", root=root).model_dump(mode="json"),
        headers=callers.as_(LIBRARIAN),
    )
    assert created.status_code == 201, created.text
    tenant_iri = TenantSummary.model_validate(created.json()).id
    path = created.headers["location"]
    granted, etag = await grants_of(world, path)
    readers = GrantSet(
        grants=[
            *(granted.grants or []),
            Grant(assignee=callers.principals[READER], target=tenant_iri, role=READER),
        ]
    )
    put = await http.put(
        f"{path}/grants",
        json=readers.model_dump(mode="json", exclude_none=True),
        headers=callers.as_(LIBRARIAN, **{"If-Match": etag}),
    )
    assert put.status_code == 200, put.text
    book = await http.post(f"{path}/books", json=body_of(dune()), headers=callers.as_(LIBRARIAN))
    assert book.status_code == 201, book.text
    return Shelf(
        tenant_iri, path, book.headers["location"], book.json()["id"], book.headers["etag"]
    )


async def triples(world: World, shelf: Shelf, who: str, media_type: str) -> Graph:
    """The book as ``who`` reads it in ``media_type``, parsed to RDF."""
    answer = await world.http.get(shelf.book, headers=world.callers.as_(who, Accept=media_type))
    assert answer.status_code == 200, f"{media_type}: {answer.text}"
    if media_type == TURTLE:
        return Graph().parse(data=answer.text, format="turtle")
    if media_type == JSON:  # plain JSON is JSON-LD with the context the Link header names
        context_url = answer.headers["link"].split(">")[0].lstrip("<")
        assert context_url.endswith("/context.jsonld"), "the Link names the generated context"
        context = (await world.http.get("/context.jsonld")).json()["@context"]
        document = {"@context": context, **answer.json()}
    else:
        document = answer.json()
    return Graph().parse(data=json.dumps(document), format="json-ld")


@pytest.mark.spec(
    "rp-package-boundaries", "Consumers use the public API only", "a name used by the toy library"
)
def test_this_file_and_the_composition_root_use_only_public_names() -> None:
    assert_public_imports(__file__)
    assert_public_imports(Path(__file__).parent.parent / "library_app.py")


@pytest.mark.spec(
    "rp-service-api",
    "Plain JSON by default, RDF serialisations on request",
    "the same book three ways",
)
async def test_the_book_is_the_same_three_ways(world, shelf) -> None:
    as_json = await triples(world, shelf, LIBRARIAN, JSON)
    assert_isomorphic(as_json, await triples(world, shelf, LIBRARIAN, JSON_LD))
    assert_isomorphic(as_json, await triples(world, shelf, LIBRARIAN, TURTLE))


@pytest.mark.spec(
    "rp-testkit",
    "Adapters are tested against real containers",
    "the end-to-end proof",
    confidence="medium",
)
async def test_a_reader_reads_the_book_the_librarian_made(world, shelf) -> None:
    reader = await triples(world, shelf, READER, TURTLE)
    assert_isomorphic(reader, await triples(world, shelf, LIBRARIAN, TURTLE))


@pytest.mark.spec(
    "rp-access", "Access is decided per tenant and per aggregate", "a reader may not modify"
)
async def test_a_reader_may_not_modify_and_the_book_is_unchanged(world, shelf) -> None:
    before = await triples(world, shelf, LIBRARIAN, TURTLE)
    refused = await world.http.put(
        shelf.book,
        json=body_of(dune("Defaced")),
        headers=world.callers.as_(READER, **{"If-Match": shelf.etag}),
    )
    assert_problem(refused, 403, "forbidden")
    assert refused.headers["content-type"] == "application/problem+json", "a problem response"
    reread = await world.http.get(shelf.book, headers=world.callers.as_(LIBRARIAN))
    assert reread.headers["etag"] == shelf.etag, "the version is unchanged"
    assert_isomorphic(before, await triples(world, shelf, LIBRARIAN, TURTLE))


async def test_a_reader_may_not_delete_the_book(world, shelf) -> None:
    refused = await world.http.delete(
        shelf.book, headers=world.callers.as_(READER, **{"If-Match": shelf.etag})
    )
    assert_problem(refused, 403, "forbidden")


@pytest.mark.spec("rp-access", "Tenants without a grant stay hidden", "an outsider")
async def test_an_outsider_finds_neither_the_library_nor_its_book(world, shelf) -> None:
    for url in (shelf.path, shelf.book):
        answer = await world.http.get(url, headers=world.callers.as_(OUTSIDER))
        assert_problem(answer, 404, "not-found")


async def test_a_global_admin_reads_but_cannot_modify(world, shelf) -> None:
    read = await world.http.get(shelf.book, headers=world.callers.as_(ADMIN))
    assert read.status_code == 200, read.text
    refused = await world.http.put(
        shelf.book,
        json=body_of(dune("Defaced")),
        headers=world.callers.as_(ADMIN, **{"If-Match": shelf.etag}),
    )
    assert_problem(refused, 403, "forbidden")


@pytest.mark.spec("rp-service-api", "Writes are versioned", "a stale replace")
async def test_a_stale_replace_is_409_and_the_current_etag_replaces(world, shelf) -> None:
    http, librarian = world.http, world.callers.as_(LIBRARIAN, **{"If-Match": shelf.etag})
    first = await http.put(shelf.book, json=body_of(dune("First")), headers=librarian)
    stale = await http.put(shelf.book, json=body_of(dune("Second")), headers=librarian)
    assert first.status_code == 200, first.text
    assert first.headers["etag"] != shelf.etag, "a new version"
    assert_problem(stale, 409, "conflict")
    current = world.callers.as_(LIBRARIAN, **{"If-Match": first.headers["etag"]})
    third = await http.put(shelf.book, json=body_of(dune("Third")), headers=current)
    assert third.status_code == 200, third.text
    assert third.headers["etag"] not in (shelf.etag, first.headers["etag"]), "and another version"


@pytest.mark.spec(
    "rp-file-store", "Files are kept byte for byte, per tenant, over S3", "round trip"
)
async def test_a_scan_file_is_kept_in_the_tenants_bucket_and_referenced(world, shelf) -> None:
    http, callers = world.http, world.callers
    created = await http.post(
        f"{shelf.path}/scan-files",
        params={"label": "Dune, scanned", "file_name": "dune.pdf", "scan_of": shelf.book_iri},
        content=SCAN_BYTES,
        headers=callers.as_(LIBRARIAN, **{"Content-Type": SCAN_MEDIA_TYPE}),
    )
    assert created.status_code == 201, created.text
    name = created.headers["location"].rsplit("/", 1)[-1]
    file_url = f"{shelf.path}/scan-files/{name}"
    record = await http.get(created.headers["location"], headers=callers.as_(LIBRARIAN))
    assert record.json()["sha256"] == hashlib.sha256(SCAN_BYTES).hexdigest(), "the record"
    assert record.json()["scan_of"] == shelf.book_iri, "refers to its book"
    as_reader = await http.get(file_url, headers=callers.as_(READER))
    assert as_reader.content == SCAN_BYTES, "the reader gets the exact bytes"
    assert_problem(
        await http.put(file_url, content=b"x", headers=callers.as_(READER)), 403, "forbidden"
    )
    assert_problem(await http.get(file_url, headers=callers.as_(OUTSIDER)), 404, "not-found")
    (bucket,) = await world.files.list_buckets(f"{world.prefix}-")
    assert await world.files.get(bucket, name) == SCAN_BYTES, "and the bucket holds them"


@pytest.mark.spec("rp-service-api", "Listings are filtered and paged", "a page of books")
async def test_a_page_of_books(world, shelf) -> None:
    http, headers = world.http, world.callers.as_(LIBRARIAN)
    ids = [shelf.book_iri]
    for label in ("Emma", "Ulysses", "Kim"):
        added = await http.post(f"{shelf.path}/books", json=body_of(dune(label)), headers=headers)
        assert added.status_code == 201, added.text
        ids.append(added.json()["id"])
    answer = await http.get(f"{shelf.path}/books?limit=2&offset=2", headers=headers)
    assert answer.status_code == 200, answer.text
    page = Page.model_validate(answer.json())
    assert [item["id"] for item in page.items] == sorted(ids)[2:4], "third and fourth by IRI"
    assert (page.total, page.limit, page.offset) == (4, 2, 2), "the position in the whole listing"


@pytest.mark.spec("rp-tenancy", "Each tenant has its own database", "create then delete")
async def test_deleting_the_book_and_the_library_removes_the_database_and_the_bucket(
    world, shelf
) -> None:
    http, callers, prefix = world.http, world.callers, f"{world.prefix}-"

    async def own_databases() -> list[str]:
        return [n for n in await world.store.list_datasets() if n.startswith(prefix)]

    assert len(await own_databases()) == 3, "the system, the application and the tenant's database"
    assert len(await world.files.list_buckets(prefix)) == 1, "the tenant's bucket"

    gone = await http.delete(shelf.book, headers=callers.as_(LIBRARIAN, **{"If-Match": shelf.etag}))
    assert gone.status_code == 204, gone.text
    assert (await http.get(shelf.book, headers=callers.as_(LIBRARIAN))).status_code == 404, (
        "the librarian can no longer read the deleted book"
    )

    _, record_etag = await grants_of(world, shelf.path)
    dropped = await http.delete(
        shelf.path, headers=callers.as_(LIBRARIAN, **{"If-Match": record_etag})
    )
    assert dropped.status_code == 204, dropped.text
    assert (await http.get(shelf.path, headers=callers.as_(READER))).status_code == 404, (
        "the reader can no longer read the deleted library"
    )
    assert len(await own_databases()) == 2, "the system and the application database remain"
    assert await world.files.list_buckets(prefix) == [], "the bucket is gone"
