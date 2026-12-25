"""#963 under load: a page of the books a shelf holds, and of those it does not (performance-assessment D-1, D-3 rows H and X).

N of 2N books sit on one shelf: named by it, named by ten sub-shelves of it (``deep``), or met by its
rule. The books are imported as quads (the ``serve`` form); the timed operation is a page of 50
summaries. Run one file at a time with ``-s``; the lead takes the large sizes.
"""

import time

import pytest
from rdflib import RDF, Graph, URIRef
from rdflib import Literal as Lit

from rdf_persistence import FusekiStore
from rdf_persistence.schema.services import vocabulary as v
from tests.perf.store import catalogue_fixture as fx
from tests.perf.store import profile_support
from tests.toy import poetry
from tests.toy_service import ADA, TENANT_BODY, body_of, nesting_shelf

Served, timed = profile_support.Served, profile_support.timed
toy = profile_support.toy  # the fixture, found by name

pytestmark = [
    pytest.mark.slow,
    pytest.mark.spec(none="design decision D-1"),
]

PAGE = 50
RUNS, WARMUPS = 20, 3
SHELF = URIRef(fx.LIB + "Shelf")
SIZES = [pytest.param(n, id=f"n{n}") for n in (1000, 10000, 100000)]
PAGE_MEDIAN_MS = 300  # DEC-5: a page of a held or excluded shelf, as the plain page's budget
BUDGETED = 10_000  # DEC-5: a larger size is reported, never asserted
SUB_SHELVES = 10
GENRE, POETRY = (URIRef(f"http://schema.org/{name}") for name in ("genre", "Poetry"))


def shelf_entry(
    service, tenant: str, number: int, members: list[URIRef], *, nests: bool = False
) -> fx.Entry:
    """A shelf of books that names ``members``, as stored."""
    root = service.kit.iris.mint_aggregate(tenant, "shelf", "shelves")
    graph = Graph()
    graph.add((root, RDF.type, SHELF))
    graph.add((root, fx.LABEL, Lit("Shelf")))
    graph.add((root, fx.DESCRIPTION, Lit("A shelf.")))
    graph.add((root, v.MEMBER_CLASS, Lit("Book")))
    if nests:
        graph.add((root, v.NESTS, Lit(True)))
    for member in members:
        graph.add((root, v.HAS_PART, member))
    entry = fx.Entry(root, SHELF, number, graph)
    graph.add((entry.name, v.VERSION, Lit("1")))  # a read of the shelf needs its version
    return entry


async def shelved(
    store: FusekiStore, toy, held: int, shape: str, sub_shelves: int = SUB_SHELVES
) -> tuple[Served, str]:
    """A tenant of ``2 * held`` books and one shelf that holds the first ``held`` of them: by name
    (``named``), through ``sub_shelves`` sub-shelves (``deep``) or by its rule (``ruled``)."""
    service, http = toy
    headers = service.bearer(ADA)
    made = await http.post("/libraries", json=TENANT_BODY, headers=headers)
    assert made.status_code == 201, made.text
    iri, tenant = str(made.json()["id"]), str(made.headers["location"])
    catalogue = fx.entries((("books", fx.BOOK, 2 * held), ("authors", fx.AUTHOR, 1)), iri)
    books = [e for e in catalogue if e.type == fx.BOOK][:held]
    members = [e.root for e in books]
    shelves: list[fx.Entry] = []
    if shape == "ruled":
        for book in books:
            book.graph.add((book.root, GENRE, POETRY))
    else:
        if shape == "deep":
            size = held // sub_shelves
            shelves = [
                shelf_entry(service, iri, len(catalogue) + k, members[k * size : (k + 1) * size])
                for k in range(sub_shelves)
            ]
            members = [sub.root for sub in shelves]
        number = len(catalogue) + len(shelves)
        shelves.append(shelf_entry(service, iri, number, members, nests=shape == "deep"))
    database = service.kit.iris.resource_name(iri)
    await store.import_quads(
        database, fx.dataset(catalogue + shelves, iri).serialize(format="nquads").encode()
    )
    if shape != "ruled":
        return Served(http, headers, tenant), str(shelves[-1].root)
    body = nesting_shelf(nests=False).model_copy(update={"membership_rule": poetry()})
    created = await http.post(f"{tenant}/shelves", json=body_of(body), headers=headers)
    assert created.status_code == 201, created.text
    return Served(http, headers, tenant), str(created.json()["id"])


async def measure(
    store: FusekiStore, toy, held: int, filter_name: str, record_property, shape: str = "named"
) -> float:
    """The median of a page of 50 books ``filter_name`` keeps, in milliseconds; printed."""
    served, shelf = await shelved(store, toy, held, shape)
    deep = {"deep": "true"} if shape == "deep" else {}

    async def page() -> None:
        answer = await served.http.get(
            f"{served.tenant}/books",
            params={filter_name: shelf, "fields": "", "limit": PAGE, **deep},
            headers=served.headers,
        )
        assert answer.status_code == 200, answer.text
        body = answer.json()
        assert len(body["items"]) == PAGE, "the page is full"
        assert body["total"] == held, f"{filter_name} counts {held} books"  # half are on the shelf

    timing = await timed(page, RUNS, WARMUPS, record_property)
    print(
        f"{filter_name} shape={shape} store=fuseki size={held} runs={RUNS} "
        f"median_ms={timing.median:.1f} p95_ms={timing.p95:.1f}"
    )
    return timing.median


async def budgeted(
    store: FusekiStore, toy, held: int, filter_name: str, record_property, shape: str = "named"
) -> None:
    median = await measure(store, toy, held, filter_name, record_property, shape)
    if held <= BUDGETED:
        assert median <= PAGE_MEDIAN_MS, f"median {median:.0f} ms of a page at {held}"


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("held", SIZES)
async def test_a_held_page(store: FusekiStore, toy, held: int, record_property):
    await budgeted(store, toy, held, "held_by", record_property)


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("held", SIZES)
async def test_an_excluded_page(store: FusekiStore, toy, held: int, record_property):
    await budgeted(store, toy, held, "not_held_by", record_property)


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("held", SIZES)
@pytest.mark.parametrize("shape", ["deep", "ruled"])
async def test_a_deep_or_ruled_held_page(
    store: FusekiStore, toy, shape: str, held: int, record_property
):
    await budgeted(store, toy, held, "held_by", record_property, shape)


MANY_SUB_SHELVES, BOOKS_EACH = 1_000, 10


@pytest.mark.slow
@pytest.mark.timeout(600)
async def test_a_deep_page_of_a_thousand_sub_shelves(store: FusekiStore, toy, monkeypatch):
    """RISK-7: the time, store requests and query length of one page; reported, nothing asserted."""
    held = MANY_SUB_SHELVES * BOOKS_EACH
    served, shelf = await shelved(store, toy, held, "deep", MANY_SUB_SHELVES)
    sent: list[int] = []  # the body length of each request to the store
    failures: list[str] = []
    send = store._send

    async def counted(*args, **kwargs):
        sent.append(len(kwargs.get("content") or b""))
        begun = time.perf_counter()
        try:
            return await send(*args, **kwargs)
        except Exception as error:
            failures.append(
                f"after {time.perf_counter() - begun:.3f}s of a {sent[-1]} byte request: "
                f"{error!r} from {error.__cause__!r}"
            )
            raise

    monkeypatch.setattr(store, "_send", counted)
    started = time.perf_counter()
    answer = await served.http.get(
        f"{served.tenant}/books",
        params={"held_by": shelf, "deep": "true", "fields": "", "limit": PAGE},
        headers=served.headers,
    )
    seconds = time.perf_counter() - started
    body = answer.json()
    print(
        f"RISK-7 sub_shelves={MANY_SUB_SHELVES} books_each={BOOKS_EACH} "
        f"status={answer.status_code} total={body.get('total')} items={len(body.get('items', []))} "
        f"seconds={seconds:.3f} requests={len(sent)} longest_query_bytes={max(sent, default=0)} "
        f"all_query_bytes={sum(sent)} failures={failures}"
    )
