"""Profile of #252 b, c and d on a real Fuseki: a delete, a refused cascade, a referrers page (performance-assessment D-1, D-3).

Each test prints one line per figure (run the file alone with ``-s``). The referrers page at 10,000
and the refused cascade at 499 assert a time budget (listing-query-cost DEC-5); the rest assert only
that the operation answered right. The data is imported as quads, never written through the API.
"""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
import pytest
from rdflib import Literal

from rdf_persistence import FusekiStore
from rdf_persistence.api import ToolkitSettings
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.schema.services import vocabulary as v
from tests.perf.store import catalogue_fixture as fx
from tests.perf.store.profile_support import Timing, timed
from tests.toy_service import ADA, TENANT_BODY, ToyService, drop_databases, unique_prefix

pytestmark = [
    pytest.mark.spec(none="design decision D-1"),
    pytest.mark.slow,
]

SIZES = [pytest.param(n, id=f"n{n}") for n in (1000, 10_000, 100_000)]  # DEC-11
CASCADE_SIZES = [
    pytest.param(m, id=f"n{m}") for m in (10, 100, 499)
]  # 499 members and the shelf: max_roots
DELETES = 23  # 3 warm-ups and 20 runs, each of a book of its own (D-2)
PAGE = 50
PAGE_MEDIAN_MS = 300  # DEC-5: a page of referrers at 10,000, as the plain page's budget
CASCADE_MEDIAN_MS = 10_400  # DEC-5: the after median at 499 (8656 ms) times 1.2


@dataclass(frozen=True)
class Tenant:
    """A tenant made through the API: the service, its client and headers, the tenant's path and IRI."""

    service: ToyService
    http: httpx.AsyncClient
    headers: dict[str, str]
    path: str
    iri: str


def catalogue_of(classes: fx.Classes, tenant: str, *, written: bool) -> list[fx.Entry]:
    """The fixture's entries with no ``sequel_of`` and, unless ``written``, no ``written_by``.

    The fixture refers entries to one another; here only what a test means to refer to stays, so a
    book to delete is referred to by nothing. ``written_by`` of an author is always dropped.
    """
    found = fx.entries(classes, tenant)
    for entry in found:
        # the version a read and an ``If-Match`` need; the catalogue fixture is only listed
        entry.graph.add((entry.name, v.VERSION, Literal(f"fixture-{entry.number}")))
        entry.graph.remove((None, fx.SEQUEL_OF, None))
        if not written or entry.type == fx.AUTHOR:
            entry.graph.remove((None, fx.WRITTEN_BY, None))
    return found


def report(suspect: str, size: int, runs: int, timing: Timing) -> None:
    print(
        f"{suspect} store=fuseki size={size} runs={runs} "
        f"median_ms={timing.median:.1f} p95_ms={timing.p95:.1f}"
    )


@pytest.fixture
async def toy(store: FusekiStore) -> AsyncIterator[tuple[ToyService, httpx.AsyncClient]]:
    prefix = unique_prefix()
    # A relay round on its timer would add queries to the timed requests; commits still wake it.
    toolkit = ToolkitSettings(events=EventSettings(relay_interval_seconds=3600))
    service = ToyService(store, prefix=prefix, toolkit=toolkit)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield service, http
    await drop_databases(store, prefix)


async def tenant_with(
    store: FusekiStore,
    toy: tuple[ToyService, httpx.AsyncClient],
    classes: fx.Classes,
    *,
    written: bool,
) -> tuple[Tenant, list[fx.Entry]]:
    """A tenant made through the API, then the entries of ``classes`` written into its database."""
    service, http = toy
    headers = service.bearer(ADA)
    made = await http.post("/libraries", json=TENANT_BODY, headers=headers)
    assert made.status_code == 201, made.text
    iri = str(made.json()["id"])
    found = catalogue_of(classes, iri, written=written)
    database = service.kit.iris.resource_name(iri)
    await store.import_quads(database, fx.dataset(found, iri).serialize(format="nquads").encode())
    return Tenant(service, http, headers, str(made.headers["location"]), iri), found


def path_of(tenant: Tenant, entry: fx.Entry, rp_path: str) -> str:
    return f"{tenant.path}/{rp_path}/{str(entry.root).rsplit('/', 1)[1]}"


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("size", SIZES)
async def test_a_delete(
    store: FusekiStore,
    toy,
    monkeypatch: pytest.MonkeyPatch,
    record_property,
    size: int,
) -> None:
    """#252 b: ``DELETE`` of one book that is on no shelf and referred to by none, a new one each run."""
    tenant, found = await tenant_with(store, toy, (("books", fx.BOOK, size),), written=False)
    books = [path_of(tenant, entry, "books") for entry in found[:DELETES]]
    versions = []
    for book in books:
        read = await tenant.http.get(book, headers=tenant.headers)
        assert read.status_code == 200, read.text
        versions.append(read.headers["etag"])

    opened: list[float] = []  # seconds to open ``kit.collaboration``, one entry per delete
    real = tenant.service.kit.collaboration

    @asynccontextmanager
    async def collaboration(authorised):
        started = time.perf_counter()
        async with real(authorised) as inside:
            opened.append(time.perf_counter() - started)
            yield inside

    monkeypatch.setattr(tenant.service.kit, "collaboration", collaboration)
    pending = iter(zip(books, versions, strict=True))

    async def delete() -> None:
        book, version = next(pending)
        answer = await tenant.http.delete(book, headers={**tenant.headers, "If-Match": version})
        assert answer.status_code == 204, answer.text

    timing = await timed(delete, runs=20, warmups=3, record_property=record_property)
    assert len(opened) == DELETES, "each delete opened the collaboration once"
    report("delete", size, 20, timing)
    print(f"delete collaboration_ms={sum(opened[3:]) * 1000:.1f} over 20 runs (open only)")


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("size", SIZES)
async def test_a_referrers_page(store: FusekiStore, toy, record_property, size: int) -> None:
    """#252 d: the first page of the referrers of one author that ``size`` books are written by."""
    classes = (("books", fx.BOOK, size), ("authors", fx.AUTHOR, 1))
    tenant, found = await tenant_with(store, toy, classes, written=True)
    author = path_of(tenant, found[-1], "authors")

    async def page() -> None:
        answer = await tenant.http.get(f"{author}/referrers?limit={PAGE}", headers=tenant.headers)
        assert answer.status_code == 200, answer.text
        body = answer.json()
        assert len(body["referrers"]) == PAGE, "the page is full"
        assert body["total"] == size, "every book refers to the author"

    timing = await timed(page, runs=20, warmups=3, record_property=record_property)
    report("referrers", size, 20, timing)
    if size == 10_000:
        assert timing.median <= PAGE_MEDIAN_MS, f"median {timing.median:.0f} ms of a referrers page"


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("members", CASCADE_SIZES)
async def test_a_refused_cascade(store: FusekiStore, toy, record_property, members: int) -> None:
    """#252 c: ``DELETE`` of a shelf of ``members`` authors with ``cascade=members``, each author written a book of."""
    classes = (("books", fx.BOOK, members), ("authors", fx.AUTHOR, members))
    tenant, found = await tenant_with(store, toy, classes, written=True)
    authors = [str(entry.root) for entry in found if entry.type == fx.AUTHOR]
    made = await tenant.http.post(
        f"{tenant.path}/shelves",
        json={
            "label": "Shelf",
            "description": "A shelf of authors.",
            "member_class": "Author",
            "has_part": authors,
        },
        headers=tenant.headers,
    )
    assert made.status_code == 201, made.text
    shelf = f"{tenant.path}/shelves/{str(made.json()['id']).rsplit('/', 1)[1]}"
    version = (await tenant.http.get(shelf, headers=tenant.headers)).headers["etag"]

    async def refused() -> None:
        answer = await tenant.http.delete(
            f"{shelf}?cascade=members", headers={**tenant.headers, "If-Match": version}
        )
        assert answer.status_code == 409, answer.text
        assert answer.json()["type"].endswith("problems/in-use"), answer.text

    timing = await timed(refused, runs=5, warmups=1, record_property=record_property)
    stored = await tenant.http.get(shelf, headers=tenant.headers)
    assert stored.status_code == 200, "the shelf is still stored"
    report("refused-cascade", members, 5, timing)
    if members == 499:
        assert timing.median <= CASCADE_MEDIAN_MS, f"median {timing.median:.0f} ms of a refusal"
