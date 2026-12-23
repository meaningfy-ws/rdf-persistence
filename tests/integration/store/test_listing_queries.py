"""The any-of filter and the stamp sort of a listing, as their SPARQL runs on a real Fuseki (listing-queries TC-13)."""

import statistics
import time
import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import RDF, SKOS, XSD, Literal, URIRef

from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListPlan,
    ListProjection,
    ListRequest,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.vocabulary import CREATED, MODIFIED
from tests.integration.store.sessions import BOOK, book, session_for, title
from tests.toy import AUTHOR, TITLE, TOY_SCHEMA, WRITTEN_BY, author_iri

ANY_OF = ("rp-service-api", "A listing filter takes any of several values of one slot")
HELD_BY = ("rp-service-api", "A listing filters by the collections that hold its aggregates")
STAMP_SORT = ("rp-service-api", "A listing sorts by an aggregate's creation and modification times")

GENRE = URIRef("http://schema.org/genre")
PAGES = URIRef("http://schema.org/numberOfPages")
ISSUED = URIRef("http://purl.org/dc/terms/issued")
FICTION, POETRY, NONFICTION = (
    URIRef(f"http://schema.org/{name}") for name in ("Fiction", "Poetry", "NonFiction")
)
VIEW = load_schema(TOY_SCHEMA)

# book: (genres, author, issued); book 4 holds two of the asked genres
BOOKS = {
    1: ([FICTION], 1, "2020-01-01"),
    2: ([POETRY], 2, "2020-01-01"),
    3: ([NONFICTION], 3, "2020-01-01"),
    4: ([FICTION, POETRY], 3, "2021-01-01"),
}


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


def book_triples(n: int) -> list:
    genres, author, issued = BOOKS[n]
    root = URIRef(book(n))
    return [
        (root, RDF.type, BOOK),
        *title(book(n), f"b{n}"),
        *((root, GENRE, genre) for genre in genres),
        (root, WRITTEN_BY, URIRef(author_iri(author))),
        (root, ISSUED, Literal(issued, datatype=XSD.date)),
    ]


@pytest.fixture
async def shelf(empty: Session) -> Session:
    """Three authors, then the four books, each in its own commit on the ticking clock."""
    for n, name in {1: "Ann", 2: "Bo", 3: "Cy"}.items():
        iri = URIRef(author_iri(n))
        await empty.add_graph(
            str(iri), [(iri, RDF.type, AUTHOR), (iri, SKOS.prefLabel, Literal(name))]
        )
    for n in BOOKS:
        await empty.add_graph(book(n), book_triples(n))
    return empty


def plan_of(
    projection: ListProjection, *filters: Filter, sort: str | None = None, limit: int = 50
) -> ListPlan:
    plan = Listings(VIEW).plan(
        VIEW.get_class("Book"),
        ListRequest(limit=limit, offset=0, filters=list(filters) or None, sort=sort),
    )
    return plan.replaced(
        projection=projection,
        summary_predicates=[str(TITLE)],
        summary_stamps=[str(CREATED), str(MODIFIED)],
    )


def any_of(slot: str, *values: str) -> Filter:
    ordered = sorted(values)
    return Filter(slot=slot, value=ordered[0], any_of=ordered)


def numbers(pages: list[CataloguePage]) -> list[int]:
    return [uuid.UUID(str(root).rsplit("/", 1)[1]).int for page in pages for root, _ in page.items]


async def read_pages(session: Session, plan: ListPlan) -> list[CataloguePage]:
    pages = []
    while True:
        page = await session.catalogue.page(plan)
        pages.append(page)
        if page.next_after is None:
            return pages
        plan = plan.replaced(after=page.next_after)


PROJECTIONS = [ListProjection.BODY, ListProjection.SUMMARY, ListProjection.IRI]


@pytest.mark.spec(*ANY_OF)
@pytest.mark.parametrize("projection", PROJECTIONS, ids=lambda p: p.value)
async def test_two_genres_list_the_books_of_either_once_and_count_their_sum(shelf, projection):
    page = await shelf.catalogue.page(plan_of(projection, any_of("genre", "fiction", "poetry")))
    assert numbers([page]) == [1, 2, 4], "fiction or poetry; the book holding both is listed once"
    assert page.total == 3, "the total counts the books, not the matching values"


@pytest.mark.spec(*ANY_OF)
@pytest.mark.parametrize("projection", PROJECTIONS, ids=lambda p: p.value)
async def test_two_values_of_a_paths_last_hop_list_the_books_of_either_author(shelf, projection):
    page = await shelf.catalogue.page(plan_of(projection, any_of("written_by.label", "Ann", "Bo")))
    assert numbers([page]) == [1, 2], "the books whose author is named Ann or Bo"
    assert page.total == 2, "the total counts them"


@pytest.mark.spec(*ANY_OF)
async def test_an_any_of_filter_and_an_equality_filter_both_hold(shelf):
    plan = plan_of(
        ListProjection.BODY,
        any_of("genre", "fiction", "poetry"),
        Filter(slot="published", value="2020-01-01"),
    )
    page = await shelf.catalogue.page(plan)
    assert numbers([page]) == [1, 2], "of the three, those issued in 2020"
    assert page.total == 2, "the total follows"


@pytest.mark.spec(*ANY_OF)
async def test_the_values_keep_term_equality_an_integer_does_not_match_a_decimal(empty):
    for n, number in {1: Literal(1), 2: Literal("1.0", datatype=XSD.decimal)}.items():
        await empty.add_graph(
            book(n), [(URIRef(book(n)), RDF.type, BOOK), (URIRef(book(n)), PAGES, number)]
        )
    condition = Condition(
        predicate=str(PAGES), value="1", datatype=str(XSD.integer), any_of=["1", "2"]
    )
    plan = ListPlan(
        target=str(BOOK),
        targets=[str(BOOK)],
        limit=10,
        offset=0,
        projection=ListProjection.IRI,
        any_of=[condition],
    )
    page = await empty.catalogue.page(plan)
    assert numbers([page]) == [1], "the integer 1 matches; the decimal 1.0 does not"


@pytest.mark.spec(*STAMP_SORT)
@pytest.mark.parametrize("projection", PROJECTIONS[:2], ids=lambda p: p.value)
async def test_sorting_by_created_descending_lists_the_latest_commit_first(shelf, projection):
    page = await shelf.catalogue.page(plan_of(projection, sort="-created"))
    assert numbers([page]) == [4, 3, 2, 1], "the books, newest commit first"


@pytest.mark.spec(*STAMP_SORT)
@pytest.mark.parametrize("projection", PROJECTIONS[:2], ids=lambda p: p.value)
async def test_sorting_by_modified_puts_a_changed_book_first_and_the_others_by_creation(
    shelf, projection
):
    root = URIRef(book(2))
    _, _, version = await shelf.get_graph(book(2))
    await shelf.replace_graph(
        book(2), [(root, RDF.type, BOOK), *title(book(2), "changed")], version
    )
    page = await shelf.catalogue.page(plan_of(projection, sort="-modified"))
    assert numbers([page]) == [2, 4, 3, 1], (
        "the changed book, then the never-changed ones by their creation"
    )


@pytest.mark.spec(*STAMP_SORT)
async def test_a_keyset_walk_by_created_gives_each_book_once(shelf):
    pages = await read_pages(shelf, plan_of(ListProjection.SUMMARY, sort="-created", limit=1))
    assert numbers(pages) == [4, 3, 2, 1], "one book a page, newest first, none repeated or missing"


@pytest.mark.spec(*HELD_BY)
@pytest.mark.parametrize("projection", PROJECTIONS, ids=lambda p: p.value)
@pytest.mark.parametrize(
    ("held", "excluded", "expected"),
    [
        ([2, 4], None, [2, 4]),
        (None, [2, 4], [1, 3]),
        ([], None, []),
    ],
    ids=["held", "excluded", "held-none"],
)
async def test_held_and_excluded_iris_keep_or_drop_the_books_and_the_total_follows(
    shelf, projection, held, excluded, expected
):
    plan = plan_of(projection).replaced(
        held_iris=None if held is None else [book(n) for n in held],
        excluded_iris=None if excluded is None else [book(n) for n in excluded],
    )
    page = await shelf.catalogue.page(plan)
    assert numbers([page]) == expected, f"held {held}, excluded {excluded}"
    assert page.total == len(expected), "the total counts the books kept"


@pytest.mark.spec(*HELD_BY)
async def test_held_iris_and_iris_together_list_only_the_books_in_both(shelf):
    plan = plan_of(ListProjection.IRI).replaced(
        held_iris=[book(n) for n in (1, 2, 4)], iris=[book(n) for n in (2, 3, 4)]
    )
    page = await shelf.catalogue.page(plan)
    assert numbers([page]) == [2, 4], "held and asked for"
    assert page.total == 2, "the total follows"


@pytest.mark.spec(*HELD_BY)
async def test_a_keyset_walk_over_the_held_books_gives_each_once_in_order(shelf):
    plan = plan_of(ListProjection.SUMMARY, sort="-created", limit=1)
    pages = await read_pages(shelf, plan.replaced(held_iris=[book(n) for n in (1, 2, 4)]))
    assert numbers(pages) == [4, 2, 1], "one held book a page, newest first, none repeated"


MANY = 1_000


@pytest.mark.slow
@pytest.mark.spec(*HELD_BY)
@pytest.mark.parametrize("filter_name", ["held_iris", "excluded_iris"])
async def test_a_thousand_iris_in_the_filter_list_every_book_once_and_the_page_time_is_printed(
    empty, filter_name
):
    """RISK-1: the time per page of a long held or excluded list; printed, not asserted."""
    async with empty.transaction() as transaction:
        for n in range(1, MANY + 1):
            await transaction.add_graph(
                book(n), [(URIRef(book(n)), RDF.type, BOOK), *title(book(n), f"b{n}")]
            )
    listed = (
        [book(n) for n in range(1, MANY + 1)]
        if filter_name == "held_iris"
        else [book(n) for n in range(MANY + 1, 2 * MANY + 1)]
    )
    plan = plan_of(ListProjection.SUMMARY).replaced(**{filter_name: listed})
    pages, seconds = [], []
    while True:
        started = time.perf_counter()
        page = await empty.catalogue.page(plan)
        seconds.append(time.perf_counter() - started)
        pages.append(page)
        if page.next_after is None:
            break
        plan = plan.replaced(after=page.next_after)
    print(
        f"RISK-1 {filter_name}: n={MANY} pages={len(pages)} min={min(seconds):.3f}s "
        f"median={statistics.median(seconds):.3f}s max={max(seconds):.3f}s total={sum(seconds):.3f}s"
    )
    assert numbers(pages) == list(range(1, MANY + 1)), "every book once, in order"
    assert pages[0].total == MANY, "the total is right"


@pytest.mark.spec(*STAMP_SORT)
async def test_a_summary_page_shows_created_as_a_date_time_and_no_modified_on_an_unchanged_book(
    shelf,
):
    page = await shelf.catalogue.page(plan_of(ListProjection.SUMMARY, sort="created"))
    assert page.items, "the page lists the books"
    for root, graph in page.items:  # the page states a stamp about the root, not its graph
        created = graph.value(URIRef(root), CREATED)
        assert isinstance(created, Literal), f"{root} shows its creation time"
        assert created.datatype == XSD.dateTime, f"{root}'s creation time is a date and time"
        assert (URIRef(root), MODIFIED, None) not in graph, f"{root} was never changed"
