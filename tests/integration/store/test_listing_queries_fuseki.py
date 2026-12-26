"""The any-of filter, the stamp sort and the member join of a listing, as their SPARQL runs on a real Fuseki (listing-queries TC-13)."""

import statistics
import time
import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from rdflib import RDF, SKOS, XSD, Literal, URIRef

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListPlan,
    ListProjection,
    ListRequest,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.vocabulary import CREATED, MODIFIED
from tests.fixtures.library.domain.generated.books import Author, Genre
from tests.integration.store.sessions import BOOK, TENANT, book, session_for, title
from tests.scene import Scene
from tests.toy import AUTHOR, TITLE, TOY_SCHEMA, WRITTEN_BY, author_iri, graph_of, poetry, shelf_iri
from tests.toy_service import (
    ADA,
    RITA,
    ToyService,
    body_of,
    drop_databases,
    dune_book,
    nesting_shelf,
    principal_of,
    unique_prefix,
)

ANY_OF = ("rp-service-api", "A listing filter takes any of several values of one slot")
HELD_BY = ("rp-service-api", "A listing filters by the collections that hold its aggregates")
THROUGH = ("rp-service-api", "A listing filters through references")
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


SHELF = URIRef("https://example.org/ns/library#Shelf")


async def shelf_naming(session: Session, *members: URIRef | Literal) -> str:
    """A shelf whose ``has_part`` is ``members``; returns its IRI."""
    iri = shelf_iri(1)
    root = URIRef(iri)
    await session.add_graph(
        iri, [(root, RDF.type, SHELF), *((root, v.HAS_PART, member) for member in members)]
    )
    return iri


@pytest.mark.spec(*HELD_BY)
@pytest.mark.parametrize("projection", PROJECTIONS, ids=lambda p: p.value)
@pytest.mark.parametrize(
    ("side", "expected"),
    [("held_join", [3]), ("excluded_join", [4])],
    ids=["held", "excluded"],
)
async def test_the_joined_page_lists_no_member_whose_own_graph_is_hidden(
    shelf, store, projection, side, expected
):
    """Books 1, 2 and 3 are on the shelf; the own graphs of 1 and 2 are hidden, and 2 is also typed
    in a second graph that is not: neither page shows or counts it (INV-2)."""
    iri = await shelf_naming(shelf, *(URIRef(book(n)) for n in (1, 2, 3)))
    root, extra = URIRef(book(2)), URIRef("https://example.org/second-graph")
    await store.update(
        shelf.database,
        f"INSERT DATA {{ GRAPH {term(extra)} {{ {term(root)} {term(RDF.type)} {term(BOOK)} }} "
        f"GRAPH {term(DEFAULT_IRIS.registry(TENANT))} {{ {term(extra)} {term(v.REGISTRY_KIND)} "
        f"{term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ; "
        f"{term(v.REGISTRY_OWNED_BY)} {term(root)} }} }}",
    )
    source = MemberSource(source_collection=iri, source_graph=str(graph_iri(iri)))
    limit = 50 if projection is ListProjection.IRI else 1  # an iri page gives no cursor
    plan = plan_of(projection, limit=limit).replaced(
        hidden_graphs=[str(graph_iri(book(n))) for n in (1, 2)],
        **{side: MemberJoin(join_sources=[source])},
    )
    pages = await read_pages(shelf, plan)
    assert numbers(pages) == expected, "the pages by cursor"
    assert {page.total for page in pages} == {len(expected)}, "the total on every page"


@pytest.mark.spec(*HELD_BY)
async def test_head_graph_samples_the_literal_of_a_shelf_that_holds_one_among_iris(empty):
    loose = Literal("loose")
    iri = await shelf_naming(empty, *(URIRef(book(n)) for n in range(1, 21)), loose)
    graph, _, _ = await empty.head_graph(iri, sample=v.HAS_PART)
    assert list(graph.objects(URIRef(iri), v.HAS_PART)) == [loose], "one sample, the literal"
    assert (URIRef(iri), RDF.type, SHELF) in graph, "the other statements are read"


@pytest.fixture
async def scene(store: FusekiStore) -> AsyncIterator[Scene]:
    """The toy app over the real store: a tenant of ada's with one book, Dune, and the reader rita."""
    prefix = unique_prefix()
    service = ToyService(store, prefix=prefix)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield await Scene.set_up(service, http)
    await drop_databases(store, prefix)


async def created(scene: Scene, path: str, body) -> str:
    answer = await scene.http.post(
        f"{scene.tenant}/{path}", json=body_of(body), headers=scene.headers(ADA)
    )
    assert answer.status_code == 201, answer.text
    return str(answer.json()["id"])


async def made_book(scene: Scene, label: str, genre: Genre = Genre.FICTION) -> str:
    return await created(scene, "books", dune_book(label).model_copy(update={"genre": genre}))


async def hide_from_rita(scene: Scene, *iris: str) -> None:
    """Prohibit rita from reading the own graph of each of ``iris``."""
    held = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))
    bans = [
        Prohibition(assignee=principal_of(RITA), target=graph_of(iri), action=Action.READ)
        for iri in iris
    ]
    grants = GrantSet.model_validate(held.json()).grants
    scene.access_etag = await scene.set_grants(GrantSet(grants=grants, prohibitions=bans))


async def listed(scene: Scene, who: str, **query: str) -> list[str]:
    """The IRIs of the books ``who`` is listed for ``query``, on one page that the total counts."""
    answer: httpx.Response = await scene.http.get(
        f"{scene.tenant}/books", params=query, headers=scene.headers(who)
    )
    assert answer.status_code == 200, answer.text
    body = answer.json()
    iris = [str(item["id"]) for item in body["items"]]
    assert body["total"] == len(iris), "the total counts the books listed"
    return sorted(iris)


async def two_authors(scene: Scene) -> tuple[str, str, str, str]:
    """Herbert, his book, a book of Austen's and the sequel of hers, which has no author."""
    authors = [
        await created(scene, "authors", Author.model_construct(label=name, description="d"))
        for name in ("Frank Herbert", "Jane Austen")
    ]
    his, hers = [
        await created(scene, "books", dune_book(label).model_copy(update={"written_by": author}))
        for label, author in zip(("Messiah", "Emma"), authors, strict=True)
    ]
    sequel = await created(
        scene, "books", dune_book("Emma 2").model_copy(update={"sequel_of": hers})
    )
    return authors[0], his, hers, sequel


@pytest.mark.spec(*THROUGH, "one reference")
async def test_a_text_of_one_author_lists_no_book_of_another(scene):
    _, his, hers, sequel = await two_authors(scene)
    assert await listed(scene, ADA, **{"written_by.label~": "HERB"}) == [his]
    assert await listed(scene, ADA, **{"written_by.label~": "aust"}) == [hers]
    assert await listed(scene, ADA, **{"sequel_of.written_by.label~": "herb"}) == []
    assert await listed(scene, ADA, **{"sequel_of.written_by.label~": "aust"}) == [sequel]


@pytest.mark.spec(*THROUGH, "a hidden referenced aggregate")
async def test_a_text_of_a_hidden_author_lists_no_book(scene):
    """Else a caller could test, text by text, what an author they may not read holds."""
    herbert, _, hers, _ = await two_authors(scene)
    await hide_from_rita(scene, herbert)
    assert await listed(scene, RITA, **{"written_by.label~": "herb"}) == []
    assert await listed(scene, RITA, **{"written_by.label~": "aust"}) == [hers]


@pytest.mark.spec(*HELD_BY)
async def test_a_ruled_shelf_holds_and_leaves_out_by_its_rule_as_each_caller_may_read(scene):
    dune = scene.book_iri
    first, second, banned = [await made_book(scene, n, Genre.POETRY) for n in ("p1", "p2", "p3")]
    prose = await made_book(scene, "f")
    rule = nesting_shelf(nests=False).model_copy(update={"membership_rule": poetry()})
    ruled = await created(scene, "shelves", rule)
    await hide_from_rita(scene, banned)

    assert await listed(scene, ADA, held_by=ruled) == sorted([first, second, banned])
    assert await listed(scene, ADA, not_held_by=ruled) == sorted([dune, prose])
    assert await listed(scene, RITA, held_by=ruled) == sorted([first, second])
    assert await listed(scene, RITA, not_held_by=ruled) == sorted([dune, prose])


@pytest.mark.spec(*HELD_BY)
async def test_a_deep_held_page_ends_a_cycle_and_hides_what_the_caller_may_not_read(scene, store):
    """A names a, two, B and C; B names b and A; C, which rita may not read, names c. ``two`` is
    also typed in a second graph and its own graph is hidden from rita (INV-2)."""
    a, b, c, two = [await made_book(scene, n) for n in ("a", "b", "c", "two")]
    sub_c = await created(scene, "shelves", nesting_shelf("C", [c]))
    sub_b = await created(scene, "shelves", nesting_shelf("B", [b]))
    top = await created(scene, "shelves", nesting_shelf("A", [a, two, sub_b, sub_c]))
    kit = scene.service.kit
    root, extra = URIRef(two), URIRef("https://example.org/second-graph")
    # a write refuses a cycle, so B is made to name A in the store itself
    await store.update(
        await kit.bucket_of(scene.tenant_iri),
        f"INSERT DATA {{ GRAPH {term(URIRef(graph_of(sub_b)))} {{ "
        f"{term(URIRef(sub_b))} {term(v.HAS_PART)} {term(URIRef(top))} }} "
        f"GRAPH {term(extra)} {{ {term(root)} {term(RDF.type)} {term(BOOK)} }} "
        f"GRAPH {term(URIRef(str(kit.iris.registry(scene.tenant_iri))))} {{ "
        f"{term(extra)} {term(v.REGISTRY_KIND)} "
        f"{term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ; "
        f"{term(v.REGISTRY_OWNED_BY)} {term(root)} }} }}",
    )
    await hide_from_rita(scene, sub_c, two)

    assert await listed(scene, ADA, held_by=top, deep="true") == sorted([a, b, c, two])
    assert await listed(scene, RITA, held_by=top, deep="true") == sorted([a, b])
