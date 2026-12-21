"""#963 under load: a page of the books a shelf holds, and of those it does not (performance-assessment D-1, D-3 rows H and X).

N of 2N books sit on one shelf. Everything is imported as quads (the ``serve`` form); the timed
operation is a page of 50 summaries. Run one file at a time with ``-s``; the lead takes the large sizes.
"""

import pytest
from rdflib import RDF, Graph, URIRef
from rdflib import Literal as Lit

from rdf_persistence import FusekiStore
from rdf_persistence.schema.services import vocabulary as v
from tests.perf.store import catalogue_fixture as fx
from tests.perf.store import profile_support
from tests.toy_service import ADA, TENANT_BODY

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


async def shelved(store: FusekiStore, toy, held: int) -> tuple[Served, str]:
    """A tenant of ``2 * held`` books and one shelf that holds the first ``held`` of them."""
    service, http = toy
    headers = service.bearer(ADA)
    made = await http.post("/libraries", json=TENANT_BODY, headers=headers)
    assert made.status_code == 201, made.text
    iri = str(made.json()["id"])
    catalogue = fx.entries((("books", fx.BOOK, 2 * held), ("authors", fx.AUTHOR, 1)), iri)
    root = service.kit.iris.mint_aggregate(iri, "shelf", "shelves")
    graph = Graph()
    graph.add((root, RDF.type, SHELF))
    graph.add((root, fx.LABEL, Lit("Shelf")))
    graph.add((root, fx.DESCRIPTION, Lit("A shelf.")))
    graph.add((root, v.MEMBER_CLASS, Lit("Book")))
    for member in [e.root for e in catalogue if e.type == fx.BOOK][:held]:
        graph.add((root, v.HAS_PART, member))
    entry = fx.Entry(root, SHELF, len(catalogue), graph)
    graph.add((entry.name, v.VERSION, Lit("1")))  # a read of the shelf needs its version
    catalogue.append(entry)
    database = service.kit.iris.resource_name(iri)
    await store.import_quads(
        database, fx.dataset(catalogue, iri).serialize(format="nquads").encode()
    )
    return Served(http, headers, str(made.headers["location"])), str(root)


async def measure(
    store: FusekiStore, toy, held: int, filter_name: str, expected: int, record_property
) -> None:
    served, shelf = await shelved(store, toy, held)

    async def page() -> None:
        answer = await served.http.get(
            f"{served.tenant}/books",
            params={filter_name: shelf, "fields": "", "limit": PAGE},
            headers=served.headers,
        )
        assert answer.status_code == 200, answer.text
        body = answer.json()
        assert len(body["items"]) == PAGE, "the page is full"
        assert body["total"] == expected, f"{filter_name} counts {expected} books"

    timing = await timed(page, RUNS, WARMUPS, record_property)
    print(
        f"{filter_name} store=fuseki size={held} runs={RUNS} "
        f"median_ms={timing.median:.1f} p95_ms={timing.p95:.1f}"
    )


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("held", SIZES)
async def test_a_held_page(store: FusekiStore, toy, held: int, record_property):
    await measure(store, toy, held, "held_by", held, record_property)


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("held", SIZES)
async def test_an_excluded_page(store: FusekiStore, toy, held: int, record_property):
    await measure(store, toy, held, "not_held_by", held, record_property)
