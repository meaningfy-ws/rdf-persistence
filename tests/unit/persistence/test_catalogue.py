"""The SPARQL Catalogue over the fake store: the projections of a page and the keyset walk (catalogue-port D-2, D-3)."""

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
)
from rdf_persistence.persistence.services.list_request import PAGE, list_request
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.fixtures.library.domain.generated.books import Genre
from tests.toy import BOOK_CLASS, TENANT, TOY_SCHEMA, book_iri, dune, graph_of, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-catalogue", "Reads that find aggregates go through the Catalogue", confidence="medium"
)

EX_SECRET = "https://example.org/ns/library#secret"
LABELS = {1: "Dune", 2: "Emma", 3: "Ulysses", 4: "Candide", 5: "Beloved"}
NONFICTION = (2, 4)


def number_of(root: object) -> int:
    return next(n for n in range(1, 400) if book_iri(n) == str(root))


def plan_of(*params: tuple[str, str], **update: object) -> ListPlan:
    view = load_schema(TOY_SCHEMA)
    plan = Listings(view).plan(view.get_class("Book"), list_request(list(params)))
    return plan.model_copy(update={"projection": ListProjection.IRI, **update})


@pytest.fixture
async def books(toy_session: Session) -> Session:
    """Five books with one chapter each; the label and genre orders differ from the IRI order."""
    for n, label in LABELS.items():
        genre = Genre.NONFICTION if n in NONFICTION else Genre.FICTION
        book = dune(book_iri(n), chapters=1).model_copy(
            update={"label": label, "genre": genre.value}
        )
        await toy_session.add_graph(book.id, toy_mapper().to_triples(book))
    return toy_session


@pytest.mark.spec(
    "rp-catalogue",
    "Reads that find aggregates go through the Catalogue",
    "existing listings answer as before",
    confidence="medium",
)
@pytest.mark.parametrize(
    ("params", "numbers", "total"),
    [
        ([], [1, 2, 3, 4, 5], 5),
        ([("limit", "2"), ("offset", "2")], [3, 4], 5),
        ([("limit", "2"), ("offset", "9")], [], 5),
        ([("sort", "-id")], [5, 4, 3, 2, 1], 5),
        ([("sort", "label")], [5, 4, 1, 2, 3], 5),
        ([("genre", "nonfiction")], [2, 4], 2),
        ([("genre", "nonfiction"), ("label", "Dune")], [], 0),
    ],
    ids=["all", "second-page", "past-the-end", "by-iri-descending", "by-label", "filtered", "none"],
)
async def test_an_iri_page_holds_the_roots_in_order_and_counts_the_whole_listing(
    books, params, numbers, total
):
    page = await books.catalogue.page(plan_of(*params))
    assert [number_of(root) for root, _ in page.items] == numbers, "the roots, in the plan's order"
    assert page.total == total, "the total counts every match, not the page"


async def test_an_iri_page_carries_no_triples(books):
    page = await books.catalogue.page(plan_of(("limit", "2")))
    assert [len(graph) for _, graph in page.items] == [0, 0], "an item is its root and nothing else"


async def test_a_graph_page_holds_each_aggregates_whole_graph_and_no_total(books):
    page = await books.catalogue.page(plan_of(("limit", "2"), projection=ListProjection.GRAPH))
    assert [number_of(root) for root, _ in page.items] == [1, 2], "the roots, in the plan's order"
    assert page.total is None, "a graph page counts nothing"
    for root, graph in page.items:
        assert (root, RDF.type, BOOK_CLASS) in graph, "the root's own statements"
        assert len({s for s in graph.subjects() if s != root}) >= 1, "and its owned parts'"


@pytest.mark.spec(
    "rp-catalogue", "Reads that find aggregates go through the Catalogue", confidence="medium"
)
@pytest.mark.spec("rp-catalogue", "Many aggregates are read by IRI", confidence="medium")
@pytest.mark.parametrize(
    ("asked", "hidden", "extra", "numbers"),
    [
        ([3, 1], (), [], [1, 3]),
        ([3, 1, 99], (), [], [1, 3]),
        ([3, 1], (1,), [], [3]),
        ([3, 1, 2], (), [("genre", "nonfiction")], [2]),
        ([], (), [], []),
    ],
    ids=["any-of", "one-not-stored", "one-hidden", "and-the-filters", "none-asked"],
)
@pytest.mark.parametrize("projection", [ListProjection.IRI, ListProjection.BODY])
async def test_iris_narrow_a_page_to_the_roots_asked_for(
    books, projection, asked, hidden, extra, numbers
):
    plan = plan_of(
        *extra,
        projection=projection,
        iris=[book_iri(n) for n in asked],
        hidden_graphs=[graph_of(book_iri(n)) for n in hidden] or None,
    )
    page = await books.catalogue.page(plan)
    assert sorted(number_of(root) for root, _ in page.items) == numbers, (
        "only the roots asked for that the filters and the caller's access leave"
    )
    assert page.total == len(numbers), "the total counts them alone"


@pytest.mark.spec(
    "rp-catalogue", "A cursor walks a listing without repeating or skipping", confidence="medium"
)
@pytest.mark.parametrize(
    ("params", "hidden", "pages", "total"),
    [
        ([], (), [[1, 2], [3, 4], [5]], 5),
        ([("sort", "-label")], (), [[3, 2], [1, 4], [5]], 5),
        ([], (2,), [[1, 3], [4, 5]], 4),
    ],
    ids=["by-iri", "by-label-descending", "one-hidden"],
)
async def test_a_body_page_is_a_keyset_page_of_whole_graphs(books, params, hidden, pages, total):
    plan = plan_of(
        ("limit", "2"),
        *params,
        projection=ListProjection.BODY,
        hidden_graphs=[graph_of(book_iri(n)) for n in hidden] or None,
    )
    read = [await books.catalogue.page(plan)]
    while read[-1].next_after is not None and len(read) <= len(pages):
        read.append(await books.catalogue.page(plan.replaced(after=read[-1].next_after)))
    assert [[number_of(root) for root, _ in page.items] for page in read] == pages, (
        "each page past the one before, in the plan's order, every aggregate once"
    )
    assert [page.offset for page in read] == [2 * n for n in range(len(pages))], (
        "each page sits after the matches before it"
    )
    assert {page.total for page in read} == {total}, "every page counts the whole listing"
    assert [page.next_after is not None for page in read] == [True] * (len(pages) - 1) + [False], (
        "only a page with more behind it says where to resume"
    )
    for root, graph in (item for page in read for item in page.items):
        assert (root, RDF.type, BOOK_CLASS) in graph, "an item holds its root's statements"
        assert {s for s in graph.subjects() if s != root}, "and its owned parts'"


@pytest.fixture
async def crowd(toy_session: Session) -> Session:
    """One more book than a walk page holds; each is only a root typed as a book."""
    for n in range(1, PAGE + 2):
        await toy_session.add_graph(book_iri(n), [(URIRef(book_iri(n)), RDF.type, BOOK_CLASS)])
    return toy_session


async def test_a_walk_pages_by_iri_keyset_and_leaves_no_aggregate_out(crowd):
    pages = [page async for page in crowd.catalogue.walk(plan_of())]
    assert [len(page.items) for page in pages] == [PAGE, 1], "a full page, then the rest"
    assert [page.next_after is not None for page in pages] == [True, False], (
        "only the page with more behind it says where to resume"
    )
    assert [str(root) for page in pages for root, _ in page.items] == sorted(
        book_iri(n) for n in range(1, PAGE + 2)
    ), "every aggregate once, in IRI order"
    assert all(page.total is None for page in pages), "a walk counts nothing"


@pytest.mark.spec(
    "rp-catalogue",
    "Reads that find aggregates go through the Catalogue",
    "existing listings answer as before",
    confidence="medium",
)
async def test_find_walks_the_catalogue_and_returns_every_iri_in_order(crowd):
    assert await crowd.find(type(dune(book_iri(1)))) == sorted(
        book_iri(n) for n in range(1, PAGE + 2)
    ), "find reads every page, whatever their number"


async def test_a_graph_walk_holds_each_aggregates_whole_graph(books):
    pages = [page async for page in books.catalogue.walk(plan_of(projection=ListProjection.GRAPH))]
    assert len(pages) == 1, "five aggregates are one page"
    assert [number_of(root) for root, _ in pages[0].items] == [1, 2, 3, 4, 5], "in IRI order"
    assert all(len(graph) > 1 for _, graph in pages[0].items), "each with its whole graph"


@pytest.mark.spec("rp-catalogue", "Reads that find aggregates go through the Catalogue")
@pytest.mark.parametrize("reading", ["page", "walk"])
async def test_a_hidden_graph_of_a_root_with_two_aggregate_graphs_reaches_no_item(reading):
    """D-33 S1-2: the graph projection's second read leaves out the caller's hidden graphs too."""
    store = FakeStore()
    root, hidden = book_iri(1), "https://example.org/hidden-graph"
    async with fake_session(
        store, tenant_iri=TENANT, listings=Listings(load_schema(TOY_SCHEMA))
    ) as session:
        await session.add_graph(root, [(URIRef(root), RDF.type, BOOK_CLASS)])
        registry = DEFAULT_IRIS.registry(TENANT)
        await store.update(
            FAKE_DATABASE,
            f"INSERT DATA {{ GRAPH {term(URIRef(hidden))} {{ {term(URIRef(root))} "
            f'{term(URIRef(EX_SECRET))} "secret" }} '
            f"GRAPH {term(registry)} {{ {term(URIRef(hidden))} {term(v.REGISTRY_KIND)} "
            f"{term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ; "
            f"{term(v.REGISTRY_OWNED_BY)} {term(URIRef(root))} }} }}",
        )
        plan = plan_of(projection=ListProjection.GRAPH, hidden_graphs=[hidden])
        if reading == "page":
            items = (await session.catalogue.page(plan)).items
        else:
            items = [i async for page in session.catalogue.walk(plan) for i in page.items]
        assert [str(r) for r, _ in items] == [root], (
            "the root is still listed through its other graph"
        )
        assert not list(items[0][1].triples((None, URIRef(EX_SECRET), None))), (
            "no triple of the hidden graph reaches the item"
        )


@pytest.mark.parametrize(
    "update",
    [
        {"sort_by": "https://example.org/ns/library#label"},
        {"descending": True},
        {"projection": ListProjection.BODY},
    ],
    ids=["sorted", "descending", "body"],
)
async def test_a_walk_refuses_a_plan_it_cannot_page_by_iri(books, update):
    with pytest.raises(ValueError, match="walk"):
        [page async for page in books.catalogue.walk(plan_of(**update))]
