"""The SPARQL Catalogue's queries on a real Fuseki: the IRI and graph projections, ``iris`` and the keyset walk."""

import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import RDF, RDFS, Literal, URIRef

from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
)
from rdf_persistence.persistence.services.session import Session
from tests.integration.store.sessions import BOOK, book, session_for, title
from tests.toy import TITLE, WRITTEN_BY, author_iri


@pytest.fixture
async def store(fuseki) -> AsyncIterator[FusekiStore]:
    async with FusekiStore(fuseki.url, fuseki.user, fuseki.password) as client:
        yield client


@pytest.fixture
async def session(store: FusekiStore) -> AsyncIterator[Session]:
    database = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(database)
    session = session_for(store, database)
    for n in (1, 2, 3):
        await session.add_graph(
            book(n), [(URIRef(book(n)), RDF.type, BOOK), *title(book(n), f"b{n}")]
        )
    yield session
    await store.drop_dataset(database)


def plan_of(projection: ListProjection, limit: int = 2, **update: object) -> ListPlan:
    return ListPlan(
        target=str(BOOK),
        targets=[str(BOOK)],
        limit=limit,
        offset=0,
        projection=projection,
        **update,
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


async def test_a_walk_resumes_after_the_position_it_is_given(session):
    after = KeysetPosition(after_root=book(1))
    pages = [p async for p in session.catalogue.walk(plan_of(ListProjection.IRI, after=after))]
    assert [str(root) for page in pages for root, _ in page.items] == [book(2), book(3)], (
        "the roots past the position, in IRI order"
    )
