"""A plain JSON read refuses a stored part the mapper refuses; the other forms show it as stored (class-hierarchy-parts DD-21)."""

import json

import pytest
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.mapper import new_part
from tests.fixtures.library.domain.generated.books import (
    Book,
    Chapter,
    DigitalFormat,
    Note,
    PrintFormat,
)
from tests.toy import book_iri, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A plain JSON part is typed by the class it names",
    "a plain JSON read of a part stored as the abstract class",
)

LIB = "https://example.org/ns/library#"
FORMAT = URIRef(f"{LIB}Format")
PRINT = URIRef(f"{LIB}PrintFormat")
NOTE = URIRef(f"{LIB}Note")
IRI = book_iri(41)
LANGUAGES = ("label", "titles")


def a_book_graph() -> Graph:
    """A book with a print format, a digital format and a chapter with a note, every part typed as its class."""
    chapter = new_part(Chapter, IRI, number=1, notes=[new_part(Note, IRI, label="n", text="x")])
    book = Book(
        id=IRI,
        label="Parts",
        formats=[new_part(PrintFormat, IRI, pages=3), new_part(DigitalFormat, IRI, file_size=4)],
        chapters=[chapter],
    )
    return toy_mapper().to_graph(book)


def retyped(graph: Graph, kind: URIRef, *types: URIRef) -> Graph:
    """``graph`` with the one part stored as ``kind`` stored with ``types`` instead."""
    (node,) = graph.subjects(RDF.type, kind)
    graph.remove((node, RDF.type, None))
    for new in types:
        graph.add((node, RDF.type, new))
    return graph


CASES = {
    "valid": (a_book_graph, None),
    "a part typed only as the abstract class": (
        lambda: retyped(a_book_graph(), PRINT, FORMAT),
        ("Book.formats", "PrintFormat", "DigitalFormat"),
    ),
    "a part typed outside the family": (
        lambda: retyped(a_book_graph(), PRINT, NOTE),
        ("Book.formats", "PrintFormat", "DigitalFormat"),
    ),
    "a part with no type over a range with members": (
        lambda: retyped(a_book_graph(), PRINT),
        ("Book.formats", "nothing"),
    ),
    "a part of a part typed outside its family": (
        lambda: retyped(a_book_graph(), NOTE, FORMAT),
        ("Chapter.notes", "Note"),
    ),
}


@pytest.mark.parametrize("case", CASES)
async def test_a_plain_json_read_refuses_what_the_mapper_refuses(
    case: str, documents: Documents, book_class
) -> None:
    build, refused = CASES[case]
    graph = build()
    if refused is None:
        body = json.loads(await documents.render(graph, graph_iri(IRI), book_class, JSON))
        assert body["id"] == IRI, "a book whose parts are all valid is read"
        return
    with pytest.raises(StoredDataInvalid) as raised:
        await documents.render(graph, graph_iri(IRI), book_class, JSON)
    for expected in refused:
        assert expected in str(raised.value), f"the refusal names {expected}: {raised.value}"


async def test_plain_makes_of_the_json_ld_what_a_plain_json_read_answers(
    documents: Documents, book_class
) -> None:
    """The size of an update is counted on it (#1324); tags of plain slots go, those of ``titles`` stay."""
    graph = a_book_graph()
    label, titles = (documents.slot_predicates(book_class, [name])[0] for name in LANGUAGES)
    graph.set((URIRef(IRI), label, Literal("Dune", lang="en")))
    graph.add((URIRef(IRI), titles, Literal("Der Wüstenplanet", lang="de")))
    framed, read = [
        json.loads(await documents.render(graph, graph_iri(IRI), book_class, media))
        for media in (JSON_LD, JSON)
    ]
    assert framed["label"] == {"@language": "en", "@value": "Dune"}, "the tag is there to lose"
    assert documents.plain(framed, book_class) == read


async def test_json_ld_shows_a_part_stored_as_the_abstract_class(
    documents: Documents, book_class
) -> None:
    graph = retyped(a_book_graph(), PRINT, FORMAT)
    body = json.loads(await documents.render(graph, graph_iri(IRI), book_class, JSON_LD))
    kinds = sorted(str(part["type"]) for part in body["formats"])
    assert "Format" in kinds, f"the part keeps the type it is stored with: {kinds}"
