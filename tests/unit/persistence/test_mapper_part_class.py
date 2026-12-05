"""The mapper reads an owned part as the class it is stored as (class-hierarchy-parts D-4, DEC-3)."""

from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.persistence.services.mapper import new_part
from rdf_persistence.persistence.services.part_class import PartClasses
from rdf_persistence.schema.services.shacl import validate_locked
from tests.fixtures.library.domain.generated.books import (
    Book,
    Chapter,
    Checksum,
    DigitalFormat,
    MarginNote,
    Note,
    PrintFormat,
)
from tests.toy import author_iri, book_iri, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "An owned part is read as the class it is stored as", confidence="medium"
)

LIB = "https://example.org/ns/library#"
FORMAT = URIRef(f"{LIB}Format")
PRINT = URIRef(f"{LIB}PrintFormat")
DIGITAL = URIRef(f"{LIB}DigitalFormat")
NOTE = URIRef(f"{LIB}Note")
MARGIN_NOTE = URIRef(f"{LIB}MarginNote")
FORMATS = URIRef(f"{LIB}formats")
IRI = book_iri(40)
SHAPES = Path(__file__).parents[2] / "fixtures" / "library" / "domain" / "generated" / "shapes.ttl"


def a_book() -> Book:
    """A book holding one print format (with a reference) and one digital format (with a checksum)."""
    return Book(
        id=IRI,
        label="Formats",
        formats=[
            new_part(PrintFormat, IRI, pages=300, printed_by=author_iri(1)),
            new_part(
                DigitalFormat,
                IRI,
                file_size=4,
                checksums=[new_part(Checksum, IRI, algorithm="sha1", value="ab")],
            ),
        ],
    )


def read(graph: Graph) -> Book:
    return toy_mapper().from_graph(Book, IRI, graph, None)


def format_node(graph: Graph, kind: URIRef) -> URIRef:
    """The node of the one format stored with class ``kind``."""
    (node,) = graph.subjects(RDF.type, kind)
    assert isinstance(node, URIRef), "a stored part is a named node"
    return node


def retype(graph: Graph, node: URIRef, *types: URIRef) -> None:
    graph.remove((node, RDF.type, None))
    for kind in types:
        graph.add((node, RDF.type, kind))


@pytest.mark.spec(
    "rp-aggregate-store",
    "An owned part is read as the class it is stored as",
    "both kinds round-trip",
)
def test_both_kinds_of_format_round_trip_as_their_own_class() -> None:
    graph = toy_mapper().to_graph(a_book())
    back = read(graph)
    kinds = sorted(type(f).__name__ for f in back.formats)
    assert kinds == ["DigitalFormat", "PrintFormat"], (
        "each part comes back as the class it is stored as"
    )
    printed = next(f for f in back.formats if isinstance(f, PrintFormat))
    digital = next(f for f in back.formats if isinstance(f, DigitalFormat))
    assert (printed.pages, printed.printed_by) == (300, author_iri(1)), (
        "its own slots and reference"
    )
    assert [(c.algorithm, c.value) for c in digital.checksums] == [("sha1", "ab")], "its owned part"


def refused_naming(kind: URIRef) -> None:
    """A format stored typed only ``kind`` is refused, naming the slot, the type and the members."""
    graph = toy_mapper().to_graph(a_book())
    retype(graph, format_node(graph, PRINT), kind)
    with pytest.raises(StoredDataInvalid) as refused:
        read(graph)
    text = str(refused.value)
    for expected in ("Book.formats", str(kind), "PrintFormat", "DigitalFormat"):
        assert expected in text, f"the refusal names {expected}: {text}"


@pytest.mark.spec(
    "rp-aggregate-store",
    "An owned part is read as the class it is stored as",
    "a part typed only as the abstract class",
)
def test_a_part_typed_only_as_the_abstract_class_is_refused() -> None:
    refused_naming(FORMAT)


@pytest.mark.spec(
    "rp-aggregate-store",
    "An owned part is read as the class it is stored as",
    "a part typed outside the family",
)
def test_a_part_typed_outside_the_family_is_refused() -> None:
    refused_naming(NOTE)


def test_two_members_sharing_one_class_iri_are_refused_naming_both() -> None:  # RISK-5
    schema = """
id: https://example.org/twins
name: twins
prefixes: {ex: "https://example.org/twins#", linkml: "https://w3id.org/linkml/"}
default_prefix: ex
imports: [linkml:types]
classes:
  Base: {abstract: true, class_uri: "ex:Base"}
  Left: {is_a: Base, class_uri: "ex:Twin"}
  Right: {is_a: Base, class_uri: "ex:Twin"}
  Holder: {slots: [parts]}
slots:
  parts: {range: Base, multivalued: true, inlined_as_list: true}
"""
    view = SchemaView(schema)
    node = URIRef("https://example.org/twins#n")
    graph = Graph()
    graph.add((node, RDF.type, URIRef("https://example.org/twins#Twin")))
    with pytest.raises(StoredDataInvalid) as refused:
        PartClasses(view).of("Holder", view.induced_slot("parts", "Holder"), node, graph)
    assert "Left and Right" in str(refused.value), "both classes that claim the IRI are named"


@pytest.mark.spec(
    "rp-aggregate-store",
    "An owned part is read as the class it is stored as",
    "a part with two types of the family",
)
def test_a_part_with_two_types_of_the_family_is_read_as_the_most_specific() -> None:
    chapter = new_part(
        Chapter, IRI, number=1, notes=[new_part(MarginNote, IRI, label="n", margin_side="left")]
    )
    graph = toy_mapper().to_graph(Book(id=IRI, label="Notes", chapters=[chapter]))
    node = next(graph.subjects(RDF.type, MARGIN_NOTE))
    assert isinstance(node, URIRef), "a stored note is a named node"
    graph.add((node, RDF.type, NOTE))
    note = read(graph).chapters[0].notes[0]
    assert isinstance(note, MarginNote), "typed Note and MarginNote reads as the MarginNote"
    assert note.margin_side == "left", "its own slot is read"


@pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)
def test_the_toys_shapes_accept_a_book_holding_both_kinds_of_format() -> None:  # RISK-3
    shapes = Graph().parse(SHAPES)
    conforms, _, text = validate_locked(toy_mapper().to_graph(a_book()), shapes)
    assert conforms, f"the closed shapes refuse a member's own slots: {text}"


def test_a_note_typed_only_as_the_concrete_range_stays_a_note() -> None:
    chapter = new_part(Chapter, IRI, number=1, notes=[new_part(Note, IRI, label="n", text="x")])
    graph = toy_mapper().to_graph(Book(id=IRI, label="Notes", chapters=[chapter]))
    note = read(graph).chapters[0].notes[0]
    assert type(note) is Note, "a part of a concrete range with a descendant reads as the range"


def test_a_part_with_no_type_over_a_range_with_members_is_refused() -> None:
    graph = toy_mapper().to_graph(a_book())
    retype(graph, format_node(graph, PRINT))
    with pytest.raises(StoredDataInvalid, match=r"Book\.formats"):
        read(graph)


RETYPE_UPDATE = (
    Path(__file__).parents[3] / "docs" / "modules" / "ROOT" / "examples" / "retype-abstract-part.rq"
)


def test_the_documented_update_retypes_an_abstract_part_so_it_reads() -> None:  # DEC-3
    graph = toy_mapper().to_graph(a_book())
    node = format_node(graph, PRINT)
    retype(graph, node, FORMAT)
    with pytest.raises(StoredDataInvalid, match=r"Book\.formats holds .*Format>, which is none of"):
        read(graph)
    graph.update(RETYPE_UPDATE.read_text())
    assert set(graph.objects(node, RDF.type)) == {PRINT}, "the part is typed PrintFormat only"
    kinds = sorted(type(f).__name__ for f in read(graph).formats)
    assert kinds == ["DigitalFormat", "PrintFormat"], "the read now succeeds"
