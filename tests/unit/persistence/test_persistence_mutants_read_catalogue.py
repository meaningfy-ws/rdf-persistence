"""The SPARQL Catalogue: pages, walks, members and the ranked lookup and search (assurance-retrofit 5.5)."""

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.persistence.services import catalogue_queries as q
from rdf_persistence.persistence.services.catalogue import members_plan
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    KeysetPosition,
    ListPlan,
    ListProjection,
    LookupPlan,
)
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.persistence.services.lookup_query import is_empty
from rdf_persistence.persistence.services.sparql_catalogue import SparqlCatalogue
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.search_seed import BOOK, BOOK_ROWS, LABEL, REGISTRY, plan, root, seed

pytestmark = pytest.mark.spec(
    "rp-catalogue", "Reads that find aggregates go through the Catalogue", confidence="medium"
)

DATASET = "d"
TITLE = "http://example.org/title"
CREATED = "http://example.org/created"


@pytest.fixture
async def catalogue() -> SparqlCatalogue:
    """Books 1 to 3 labelled so that the label order differs from the IRI order, and book 4 without."""
    store = FakeStore()
    await store.create_dataset(DATASET)
    for n, label in ((1, "word c"), (2, "word a"), (3, "word b")):
        await seed(store, DATASET, REGISTRY, root(n), BOOK, (LABEL, Literal(label)))
    await seed(store, DATASET, REGISTRY, root(4), BOOK)
    return SparqlCatalogue(store, DATASET, REGISTRY)


def list_plan(**changes: object) -> ListPlan:
    return ListPlan(**({"target": str(BOOK), "limit": 2, "offset": 1} | changes))


@pytest.mark.parametrize(
    ("projection", "sort_by", "numbers"),
    [
        (ListProjection.GRAPH, str(LABEL), [3, 1]),
        (ListProjection.IRI, None, [2, 3]),
    ],
    ids=["graph-by-label", "iri"],
)
async def test_a_page_keeps_its_offset_and_order(catalogue, projection, sort_by, numbers) -> None:
    page = await catalogue.page(
        list_plan(projection=projection, sort_by=sort_by, offset=2 if sort_by else 1)
    )

    assert [str(found) for found, _ in page.items] == [root(n) for n in numbers], "the page"
    assert page.offset == (2 if sort_by else 1), "the page says where it starts"


async def test_an_iri_walk_resumes_after_its_position_and_reads_no_graph(catalogue) -> None:
    walk = catalogue.walk(
        list_plan(projection=ListProjection.IRI, after=KeysetPosition(after_root=root(2)))
    )

    [page] = [page async for page in walk]

    assert [str(found) for found, _ in page.items] == [root(3), root(4)], "past the position"
    assert [len(graph) for _, graph in page.items] == [0, 0], "no graph is read"
    assert page.offset == 0, "a walk counts no offset"


async def test_a_walk_of_exactly_one_page_is_one_page() -> None:
    store = FakeStore()
    await store.create_dataset(DATASET)
    for n in range(PAGE):
        await seed(store, DATASET, REGISTRY, root(n), BOOK)
    walk = SparqlCatalogue(store, DATASET, REGISTRY).walk(list_plan(projection=ListProjection.IRI))

    pages = [page async for page in walk]

    assert [(len(page.items), page.next_after) for page in pages] == [(PAGE, None)], "nothing more"


@pytest.mark.parametrize(
    ("text", "part"),
    [
        (lambda: q.roots_query(REGISTRY, list_plan(), 7, 3), "LIMIT 7 OFFSET 3"),
        (lambda: q.walk_query(REGISTRY, list_plan(), None), f"LIMIT {PAGE + 1}"),
        (lambda: q.body_query(REGISTRY, list_plan()), "LIMIT 3"),
        (
            lambda: q.summary_query(REGISTRY, list_plan(summary_stamps=[CREATED])),
            f"VALUES ?p {{ <{CREATED}> }}",
        ),
    ],
    ids=["roots-window", "walk-one-more", "keyset-one-more", "summary-stamps"],
)
def test_a_catalogue_query_asks_for_what_it_is_given(text, part: str) -> None:
    assert part in " ".join(text().split()), "the query holds it"


def test_the_members_plan_reads_the_graphs_of_the_heads_by_their_types() -> None:
    heads = [
        AggregateHead(head_iri=root(2), head_types=["urn:t:b"], head_version="1"),
        AggregateHead(head_iri=root(1), head_types=["urn:t:c", "urn:t:a"], head_version="1"),
    ]

    assert members_plan(heads, ["urn:hidden"]) == ListPlan(
        target="urn:t:a",
        targets=["urn:t:a", "urn:t:b", "urn:t:c"],
        limit=2,
        offset=0,
        hidden_graphs=["urn:hidden"],
        iris=[root(2), root(1)],
        projection=ListProjection.GRAPH,
    ), "every type, every head, no sort"


@pytest.mark.parametrize(
    ("parts", "empty"),
    [
        ({}, True),
        ({"candidates": [root(1)]}, False),
        ({"rows": BOOK_ROWS}, False),
        ({"candidates": [root(1)], "rows": BOOK_ROWS}, False),
    ],
    ids=["nothing", "an-iri", "slots", "both"],
)
def test_a_lookup_is_empty_only_with_neither_iri_nor_slot(parts, empty: bool) -> None:
    assert is_empty(LookupPlan(lookup_text="x", limit=5, **parts)) is empty, "nothing to match"


async def test_a_lookup_ranks_by_label_with_the_unlabelled_last(catalogue) -> None:
    found = await catalogue.lookup(
        LookupPlan(
            lookup_text="word",
            types=[str(BOOK)],
            candidates=[root(4)],
            rows=BOOK_ROWS,
            limit=10,
        )
    )

    assert [str(r) for r in found] == [root(4), root(2), root(3), root(1)], "rank, then label"


async def test_a_search_orders_by_label(catalogue) -> None:
    hits = await catalogue.search(plan("word"))

    assert hits.hit_roots == [root(2), root(3), root(1)], "by label, not by IRI"


async def test_a_search_puts_the_unlabelled_after_the_labelled() -> None:
    store = FakeStore()
    await store.create_dataset(DATASET)
    description = URIRef("http://example.org/description")
    await seed(store, DATASET, REGISTRY, root(1), BOOK, (description, Literal("word")))
    await seed(
        store,
        DATASET,
        REGISTRY,
        root(2),
        BOOK,
        (description, Literal("word")),
        (LABEL, Literal("z")),
    )

    hits = await SparqlCatalogue(store, DATASET, REGISTRY).search(plan("word"))

    assert hits.hit_roots == [root(2), root(1)], "a root with no label sorts last"


async def test_a_lookup_puts_the_unlabelled_after_the_labelled() -> None:
    store = FakeStore()
    await store.create_dataset(DATASET)
    description = URIRef("http://example.org/description")
    await seed(store, DATASET, REGISTRY, root(1), BOOK, (description, Literal("word")))
    await seed(
        store,
        DATASET,
        REGISTRY,
        root(2),
        BOOK,
        (description, Literal("word")),
        (LABEL, Literal("z")),
    )
    lookup = LookupPlan(lookup_text="word", types=[str(BOOK)], rows=BOOK_ROWS, limit=10)

    found = await SparqlCatalogue(store, DATASET, REGISTRY).lookup(lookup)

    assert [str(r) for r in found] == [root(2), root(1)], "a root with no label sorts last"
