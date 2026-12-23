"""The SPARQL Catalogue's queries on a real Fuseki: the IRI and graph projections, ``iris`` and the keyset walk."""

import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import RDF, RDFS, XSD, Literal, URIRef

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
)
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v
from tests.integration.store.sessions import BOOK, TENANT, book, session_for, title
from tests.toy import TITLE, WRITTEN_BY, author_iri

pytestmark = pytest.mark.spec(
    "rp-catalogue", "Reads that find aggregates go through the Catalogue", confidence="medium"
)


@pytest.fixture
async def store(fuseki) -> AsyncIterator[FusekiStore]:
    async with FusekiStore(fuseki.url, fuseki.user, fuseki.password) as client:
        yield client


@pytest.fixture
async def empty(store: FusekiStore) -> AsyncIterator[Session]:
    database = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(database)
    yield session_for(store, database)
    await store.drop_dataset(database)


@pytest.fixture
async def session(empty: Session) -> Session:
    for n in (1, 2, 3):
        await empty.add_graph(
            book(n), [(URIRef(book(n)), RDF.type, BOOK), *title(book(n), f"b{n}")]
        )
    return empty


def plan_of(projection: ListProjection, limit: int = 2, **update: object) -> ListPlan:
    return ListPlan(
        target=str(BOOK),
        targets=[str(BOOK)],
        limit=limit,
        offset=0,
        projection=projection,
        **update,
    )


@pytest.mark.spec(
    "rp-catalogue",
    "Reads that find aggregates go through the Catalogue",
    "existing listings answer as before",
    confidence="medium",
)
async def test_an_iri_page_holds_the_roots_and_the_total_of_the_whole_listing(session):
    page = await session.catalogue.page(plan_of(ListProjection.IRI))
    assert [str(root) for root, _ in page.items] == [book(1), book(2)], "the page, in IRI order"
    assert page.total == 3, "the whole listing, not the page"


async def test_a_graph_page_narrowed_by_iris_holds_each_whole_graph_and_no_total(session):
    plan = plan_of(
        ListProjection.GRAPH,
        iris=[book(3), book(1), book(99)],
        hidden_graphs=[str(graph_iri(book(1)))],
    )
    page = await session.catalogue.page(plan)
    assert [str(root) for root, _ in page.items] == [book(3)], (
        "the one asked for that is stored and not hidden"
    )
    assert (URIRef(book(3)), RDF.type, BOOK) in page.items[0][1], "with its graph"
    assert page.total is None, "a graph page counts nothing"


async def test_the_graph_projection_gives_each_root_its_whole_graph(session):  # RISK-11, Q-26
    shared = (URIRef("https://example.org/shared"), RDFS.label, Literal("shared"))
    for n in (4, 5):
        await session.add_graph(
            book(n), [(URIRef(book(n)), RDF.type, BOOK), *title(book(n), f"b{n}"), shared]
        )
    page = await session.catalogue.page(plan_of(ListProjection.GRAPH, iris=[book(5), book(4)]))
    assert [str(root) for root, _ in page.items] == [book(4), book(5)], "both, in IRI order"
    for root, graph in page.items:
        assert shared in graph, f"{root} keeps the subject another root of the page states too"
        assert (URIRef(root), RDF.type, BOOK) in graph, f"{root} keeps its own triples"


def summary_plan_of(**update: object) -> ListPlan:
    return plan_of(
        ListProjection.SUMMARY, summary_predicates=[str(TITLE), str(WRITTEN_BY)], **update
    )


async def test_a_summary_page_holds_the_roots_their_summary_statements_and_the_total(session):
    page = await session.catalogue.page(summary_plan_of())
    assert [str(root) for root, _ in page.items] == [book(1), book(2)], "the page, in IRI order"
    assert page.total == 3, "the whole listing, not the page"
    assert set(page.items[0][1].predicates()) == {RDF.type, TITLE}, (
        "the type and the summary predicates the book holds, nothing more"
    )


@pytest.mark.parametrize(
    ("sort_by", "numbers"),
    [(TITLE, [6, 5, 4]), (WRITTEN_BY, [5, 6, 4])],
    ids=["language-string-slot", "iri-valued-slot"],
)
async def test_a_summary_page_sorts_a_language_string_or_iri_slot_by_its_text(
    session, sort_by, numbers
):
    for n, (lang_title, author) in {4: ("z", 3), 5: ("m", 1), 6: ("a", 2)}.items():
        await session.add_graph(
            book(n),
            [
                (URIRef(book(n)), RDF.type, BOOK),
                (URIRef(book(n)), TITLE, Literal(lang_title, lang="en")),
                (URIRef(book(n)), WRITTEN_BY, URIRef(author_iri(author))),
            ],
        )
    plan = summary_plan_of(sort_by=str(sort_by), iris=[book(n) for n in (4, 5, 6)], limit=3)
    page = await session.catalogue.page(plan)
    assert [str(root) for root, _ in page.items] == [book(n) for n in numbers], (
        "the store orders by the smallest text of the slot"
    )


ISSUED = URIRef("http://purl.org/dc/terms/issued")
# Books 4 to 6 share a date (equal sort values), 7 has a later one, 8 and the first three none;
# the authors and the language-tagged titles follow no order of the IRIs.
PUBLISHED = {4: "2020-01-01", 5: "2020-01-01", 6: "2020-01-01", 7: "2021-06-30"}
AUTHOR_OF = {4: 3, 5: 1, 6: 3, 7: 2, 8: 1}
TITLE_OF = {4: "e", 5: "b", 6: "e", 7: "a", 8: "c"}


@pytest.fixture
async def dated(session: Session) -> Session:
    """The three books of ``session`` and five more with a date, an author and a title each (8 has no date)."""
    for n in range(4, 9):
        root = URIRef(book(n))
        triples = [
            (root, RDF.type, BOOK),
            (root, WRITTEN_BY, URIRef(author_iri(AUTHOR_OF[n]))),
            (root, TITLE, Literal(TITLE_OF[n], lang="en")),
        ]
        if n in PUBLISHED:
            triples.append((root, ISSUED, Literal(PUBLISHED[n], datatype=XSD.date)))
        await session.add_graph(book(n), triples)
    return session


async def read_pages(session: Session, plan: ListPlan) -> list[CataloguePage]:
    """Every page of ``plan``, each asked after the previous one's ``next_after``."""
    pages = []
    while True:
        page = await session.catalogue.page(plan)
        pages.append(page)
        if page.next_after is None:
            return pages
        plan = plan.replaced(after=page.next_after)


def numbers(pages: list[CataloguePage]) -> list[int]:
    return [uuid.UUID(str(root).rsplit("/", 1)[1]).int for page in pages for root, _ in page.items]


@pytest.mark.spec(
    "rp-catalogue", "A cursor walks a listing without repeating or skipping", "equal sort values"
)
@pytest.mark.parametrize(
    ("sort_by", "descending", "expected"),
    [
        (ISSUED, False, [1, 2, 3, 8, 4, 5, 6, 7]),
        (ISSUED, True, [7, 4, 5, 6, 1, 2, 3, 8]),
        (WRITTEN_BY, False, [1, 2, 3, 5, 8, 7, 4, 6]),
        (TITLE, False, [7, 5, 1, 2, 3, 8, 4, 6]),
    ],
    ids=["date-equal-values", "date-descending", "iri-valued-slot", "language-string-slot"],
)
async def test_a_keyset_walk_on_fuseki_gives_each_book_once_in_the_total_order(
    dated, sort_by, descending, expected
):
    plan = summary_plan_of(sort_by=str(sort_by), descending=descending, limit=3)
    pages = await read_pages(dated, plan)
    assert numbers(pages) == expected, "the key, then the IRI; no book twice or missing"
    assert [p.offset for p in pages] == [0, 3, 6], "each page's offset counts the matches up to it"


@pytest.mark.spec(
    "rp-catalogue",
    "A cursor walks a listing without repeating or skipping",
    "a full-body walk sorted by a slot",
)
@pytest.mark.parametrize(
    ("sort_by", "descending", "expected"),
    [
        (ISSUED, False, [1, 2, 3, 8, 4, 5, 6, 7]),
        (ISSUED, True, [7, 4, 5, 6, 1, 2, 3, 8]),
        (WRITTEN_BY, False, [1, 2, 3, 5, 8, 7, 4, 6]),
        (TITLE, True, [4, 6, 8, 3, 2, 1, 5, 7]),
    ],
    ids=["date-equal-values", "date-descending", "iri-valued-slot", "language-string-descending"],
)
async def test_a_body_keyset_walk_on_fuseki_gives_each_book_once_with_its_graph(
    dated, sort_by, descending, expected
):  # typed-ts-client DD-11, RISK-11: _BODY_PAGE is its own query text, read here by Fuseki
    plan = plan_of(ListProjection.BODY, limit=3, sort_by=str(sort_by), descending=descending)
    pages = await read_pages(dated, plan)
    assert numbers(pages) == expected, "the key, then the IRI; no book twice or missing"
    assert [p.offset for p in pages] == [0, 3, 6], "each page's offset counts the matches up to it"
    assert {p.total for p in pages} == {8}, "every page counts the whole listing"
    assert all((root, RDF.type, BOOK) in graph for p in pages for root, graph in p.items), (
        "each item holds its whole graph"
    )


@pytest.mark.spec(
    "rp-catalogue",
    "A cursor walks a listing without repeating or skipping",
    "a walk with a create and a delete in between",
)
@pytest.mark.parametrize("sort_by", [None, TITLE], ids=["by-iri", "by-title"])
async def test_a_walk_with_a_create_and_a_delete_between_pages_meets_each_book_present_throughout_once(
    empty, sort_by
):  # D-10, RISK-4
    versions = {}
    for n in (2, 4, 6, 8):  # B, D, F and H, their titles in the order of their IRIs
        versions[n] = await empty.add_graph(book(n), lettered(n))
    plan = summary_plan_of(sort_by=str(sort_by) if sort_by else None, limit=2)
    first = await empty.catalogue.page(plan)
    assert numbers([first]) == [2, 4], "the first page holds B and D"
    await empty.add_graph(book(3), lettered(3))  # C: before the position
    await empty.add_graph(book(5), lettered(5))  # E: after it
    await empty.remove(book(6), versions[6])  # F
    rest = await read_pages(empty, plan.replaced(after=first.next_after))
    assert numbers(rest) == [5, 8], (
        "E, new but past the position, and H; neither C nor F, no repeat"
    )


def lettered(n: int) -> list:
    """The triples of the book ``n``, titled by the letter that orders like its IRI."""
    root = URIRef(book(n))
    return [(root, RDF.type, BOOK), (root, TITLE, Literal(chr(ord("a") + n - 1)))]


@pytest.mark.spec("rp-catalogue", "A cursor walks a listing without repeating or skipping")
async def test_a_two_graph_root_is_reached_once(store, session):  # D-7, INV-5
    root, extra = URIRef(book(1)), URIRef("https://example.org/second-graph")
    await store.update(
        session.database,
        f"INSERT DATA {{ GRAPH {term(extra)} {{ {term(root)} {term(RDF.type)} {term(BOOK)} }} "
        f"GRAPH {term(DEFAULT_IRIS.registry(TENANT))} {{ {term(extra)} {term(v.REGISTRY_KIND)} "
        f"{term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ; "
        f"{term(v.REGISTRY_OWNED_BY)} {term(root)} }} }}",
    )
    pages = await read_pages(session, summary_plan_of(limit=1))  # a page boundary at the root
    assert numbers(pages) == [1, 2, 3], "every book once, though one has two graphs"
    assert {page.total for page in pages} == {3}, "the two graphs count as one aggregate"


async def test_a_walk_resumes_after_the_position_it_is_given(session):
    after = KeysetPosition(after_root=book(1))
    pages = [p async for p in session.catalogue.walk(plan_of(ListProjection.IRI, after=after))]
    assert [str(root) for page in pages for root, _ in page.items] == [book(2), book(3)], (
        "the roots past the position, in IRI order"
    )
