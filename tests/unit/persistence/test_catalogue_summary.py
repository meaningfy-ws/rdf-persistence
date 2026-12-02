"""The SPARQL Catalogue's summary projection over the fake store (catalogue-port D-6, D-10, D-12)."""

import pytest
from rdflib import RDF, SKOS, Literal, URIRef

from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
)
from rdf_persistence.persistence.services.listing import Listings, list_request
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import (
    BOOK_CLASS,
    TITLE,
    TOY_SCHEMA,
    WRITTEN_BY,
    author_iri,
    book_iri,
)

GENRE = URIRef("http://schema.org/genre")
NONFICTION = URIRef("http://schema.org/NonFiction")
FICTION = URIRef("http://schema.org/Fiction")
LABELS = {1: "Dune", 2: "Emma", 3: "Ulysses", 4: "Candide", 5: "Beloved"}
# The smallest title of each book orders differently from its IRI and from its label.
TITLES = {1: ["d"], 2: ["c"], 3: ["b"], 4: ["zz", "a"], 5: ["e"]}
AUTHORS = {1: 30, 2: 10, 3: 20, 4: 5}  # book 5 has no author


def number_of(root: object) -> int:
    return next(n for n in range(1, 400) if book_iri(n) == str(root))


def summary_plan(*params: tuple[str, str], cls: str = "Book", slots=(SKOS.prefLabel,)) -> ListPlan:
    view = load_schema(TOY_SCHEMA)
    plan = Listings(view).plan(view.get_class(cls), list_request(list(params)))
    return ListPlan.model_validate(
        {
            **plan.model_dump(),
            "projection": ListProjection.SUMMARY,
            "summary_predicates": [str(slot) for slot in slots],
        }
    )


@pytest.fixture
async def books(toy_session: Session) -> Session:
    """Five books; the label, title, author and IRI orders differ, and each holds more than a summary reads."""
    for n, label in LABELS.items():
        root = URIRef(book_iri(n))
        triples = [
            (root, RDF.type, BOOK_CLASS),
            (root, SKOS.prefLabel, Literal(label)),
            (root, GENRE, NONFICTION if n in (2, 4) else FICTION),
            *[(root, TITLE, Literal(text, lang="en")) for text in TITLES[n]],
        ]
        if n in AUTHORS:
            triples.append((root, WRITTEN_BY, URIRef(author_iri(AUTHORS[n]))))
        await toy_session.add_graph(book_iri(n), triples)
    return toy_session


@pytest.mark.parametrize(
    ("params", "slots", "numbers", "total"),
    [
        ([], (SKOS.prefLabel,), [1, 2, 3, 4, 5], 5),
        ([("limit", "2"), ("offset", "2")], (SKOS.prefLabel,), [3, 4], 5),
        ([("genre", "nonfiction")], (SKOS.prefLabel,), [2, 4], 2),
        ([("sort", "label")], (SKOS.prefLabel,), [5, 4, 1, 2, 3], 5),
        ([("sort", "-label")], (SKOS.prefLabel,), [3, 2, 1, 4, 5], 5),
        ([("sort", "titles")], (TITLE,), [4, 3, 2, 1, 5], 5),
        ([("sort", "written_by")], (WRITTEN_BY,), [5, 4, 2, 3, 1], 5),
    ],
    ids=[
        "all",
        "second-page",
        "filtered",
        "by-label",
        "by-label-descending",
        "by-language-string",
        "by-iri-valued-slot",
    ],
)
async def test_a_summary_page_holds_the_roots_in_the_stores_order_and_counts_the_whole_listing(
    books, params, slots, numbers, total
):
    page = await books.catalogue.page(summary_plan(*params, slots=slots))
    assert [number_of(root) for root, _ in page.items] == numbers, "the roots, in the plan's order"
    assert page.total == total, "the total counts every match, not the page"


async def test_a_summary_item_holds_its_types_and_the_summary_predicates_and_nothing_else(books):
    page = await books.catalogue.page(summary_plan(("limit", "1"), slots=(SKOS.prefLabel, TITLE)))
    root, graph = page.items[0]
    assert set(graph.predicates()) == {RDF.type, SKOS.prefLabel, TITLE}, (
        "the type and the predicates asked for; no genre, no chapter"
    )
    assert set(graph.objects(root, TITLE)) == {Literal("d", lang="en")}, "a value keeps its tag"


async def test_a_root_of_two_family_types_is_listed_once_with_both(toy_session):
    root, magazine = URIRef(book_iri(1)), URIRef("https://example.org/ns/library#Magazine")
    issue = URIRef("https://example.org/ns/library#SpecialIssue")
    await toy_session.add_graph(
        str(root),
        [(root, RDF.type, magazine), (root, RDF.type, issue), (root, SKOS.prefLabel, Literal("x"))],
    )
    page = await toy_session.catalogue.page(summary_plan(cls="Magazine"))
    assert [str(r) for r, _ in page.items] == [str(root)], "one item, not one per type"
    assert set(page.items[0][1].objects(root, RDF.type)) == {magazine, issue}, "both types"
    assert page.total == 1, "counted once"


@pytest.mark.parametrize(
    "params",
    [[], [("sort", "label")], [("sort", "-label")]],
    ids=["by-iri", "by-slot", "by-slot-descending"],
)
async def test_a_listing_that_matches_nothing_holds_no_item(books, params):
    page = await books.catalogue.page(summary_plan(("label", "Nobody"), *params))
    assert page.items == [], "no root matched, so none is listed"
    assert page.total == 0, "nothing is counted"
    body = await books.catalogue.page(
        summary_plan(("label", "Nobody"), *params).model_copy(
            update={"projection": ListProjection.BODY}
        )
    )
    assert body.items == [], "the body listing agrees"
