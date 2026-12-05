"""The mapper's read walk, recorded before its state moved into one object (delivery-tooling-fixes DEC-6, T10)."""

from datetime import UTC, datetime

import pytest
from rdflib import Literal, URIRef
from rdflib.namespace import XSD

from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services import vocabulary as v
from tests.fixtures.library.domain.generated.books import Book, Chapter, Genre, Note
from tests.toy import ADA, book_iri, toy_mapper

pytestmark = pytest.mark.spec("rp-aggregate-store")

IRI = book_iri(1)
CHAPTER = URIRef("https://example.org/ns/library#chapter")
NOTE = URIRef("https://example.org/ns/library#note")


def recorded_book() -> Book:
    """The book the walk must give back, built field by field and never through ``dune``."""
    return Book(
        id=IRI,
        label="Dune",
        description="A planet.",
        genre=Genre.FICTION,
        authors=["Herbert"],
        titles=[Literal("Duna", lang="pl"), Literal("Dune", lang="en")],
        chapters=[
            Chapter(
                id=f"{IRI}/parts/a{n}",
                number=n,
                notes=[
                    Note(
                        id=f"{IRI}/parts/b{n}",
                        label=f"note {n}",
                        text="a note",
                        shade="ivory",
                    )
                ],
            )
            for n in (1, 2)
        ],
        creator=ADA,
        contributor=[f"{ADA}2"],
        created=datetime(2026, 11, 5, 9, 0, tzinfo=UTC),
    )


def stored(book: Book):
    """The graph of ``book`` with its tracking slots as statements about the graph IRI (PD-7)."""
    graph = toy_mapper().to_graph(book.model_copy(update={"creator": None, "contributor": None}))
    about = graph_iri(IRI)
    graph.add((about, v.CREATED, Literal("2026-11-05T09:00:00+00:00", datatype=XSD.dateTime)))
    graph.add((about, v.CREATOR, URIRef(ADA)))
    graph.add((about, v.CONTRIBUTOR, URIRef(f"{ADA}2")))
    return graph, about


def test_a_book_with_chapters_titles_an_enum_and_tracking_is_read_as_recorded():
    graph, about = stored(recorded_book())
    back = toy_mapper().from_graph(Book, IRI, graph, about)
    assert back == recorded_book(), "the walk gives back the recorded model"


@pytest.mark.parametrize(
    ("owner", "predicate"),
    [("root", CHAPTER), ("chapter", NOTE)],
    ids=["on the root", "on a chapter"],
)
def test_a_cycle_of_owned_parts_is_refused(owner, predicate):
    graph, about = stored(recorded_book())
    first = next(graph.objects(URIRef(IRI), CHAPTER))
    node = URIRef(IRI) if owner == "root" else first
    graph.add((node, predicate, node))
    with pytest.raises(ValueError, match="cycle"):
        toy_mapper().from_graph(Book, IRI, graph, about)
