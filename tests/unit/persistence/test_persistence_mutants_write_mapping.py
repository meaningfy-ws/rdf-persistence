"""What the mapper writes, reads and refuses at the edges: nested values, parts and tracking."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from rdflib import RDF, BNode, Graph, Literal, URIRef

from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.persistence.services.mapper import Mapper, generated_models, new_part
from rdf_persistence.persistence.services.part_class import PartClasses
from rdf_persistence.persistence.services.stored_triples import tracking_of
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.books import Book, Chapter
from tests.toy import MODULES, TOY_SCHEMA, book_iri, dune, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Several aggregates of one tenant commit atomically"
)

B1 = book_iri(1)
EX = "https://example.org/ns/deep#"

# Three classes with no identifier and no ownership mark, one inside the other, and a root.
DEEP = """
id: https://example.org/ns/deep
name: deep
prefixes: {deep: "https://example.org/ns/deep#", linkml: "https://w3id.org/linkml/"}
default_prefix: deep
default_range: string
imports: [linkml:types]
classes:
  Top: {slots: [id, outer]}
  Outer: {slots: [middle]}
  Middle: {slots: [leaf]}
  Leaf: {slots: [word]}
  Stamped: {slots: [id, stamp, word]}
  Bunch: {slots: [leaves]}
  Holder: {slots: [held]}
  Base: {}
  First: {is_a: Base, class_uri: "deep:Same"}
  Second: {is_a: Base, class_uri: "deep:Same"}
slots:
  stamp: {annotations: {bookkeeping: true}}
  held: {range: Base, inlined: true}
  id: {identifier: true, range: uriorcurie}
  outer: {range: Outer, inlined: true}
  middle: {range: Middle, inlined: true}
  leaf: {range: Leaf, inlined: true}
  leaves: {range: Leaf, multivalued: true, inlined_as_list: true}
  word: {}
"""


class Leaf(RpModel):
    word: str


class Middle(RpModel):
    leaf: Leaf


class Outer(RpModel):
    middle: Middle


class Top(RpModel):
    id: str
    outer: Outer


class Stamped(RpModel):
    id: str
    stamp: str | None = None
    word: str | None = None


class Bunch(RpModel):
    leaves: list[Leaf]


@pytest.fixture
def deep_schema(tmp_path: Path) -> Path:
    schema = tmp_path / "deep.yaml"
    schema.write_text(DEEP)
    return schema


@pytest.fixture
def deep_mapper(deep_schema: Path) -> Mapper:
    return Mapper(load_schema(deep_schema), generated_models(sys.modules[__name__]))


def test_an_object_with_no_tracking_graph_is_still_read_whole(deep_mapper):
    stamped = Stamped(id=EX + "s", word="w")

    read = deep_mapper.from_graph(Stamped, stamped.id, deep_mapper.to_graph(stamped), None)

    assert read == stamped, "the slot after the tracking one is read too"


def test_the_values_of_a_value_are_read_sorted_whatever_their_nodes_are_named(deep_mapper):
    root, graph = URIRef(EX + "bunch"), Graph()
    for node, word in ((URIRef(EX + "n1"), "b"), (URIRef(EX + "n2"), "a")):
        graph.add((root, URIRef(EX + "leaves"), node))
        graph.add((node, URIRef(EX + "word"), Literal(word)))

    read = deep_mapper.value_from_graph(Bunch, graph, root)

    assert [leaf.word for leaf in read.leaves] == ["a", "b"], "sorted by value (DEC-5)"


def test_a_part_two_classes_claim_is_refused_by_name(deep_schema):
    view = load_schema(deep_schema)
    node, graph = URIRef(EX + "node"), Graph()
    graph.add((node, RDF.type, URIRef(EX + "Same")))

    with pytest.raises(StoredDataInvalid, match="held holds"):
        PartClasses(view).of("Holder", view.induced_slot("held", "Holder"), node, graph)


def test_a_value_is_written_and_read_back_however_deep_it_nests(deep_mapper):
    value = Outer(middle=Middle(leaf=Leaf(word="w")))
    root = URIRef(EX + "v")

    graph = deep_mapper.value_to_graph(value, root)

    assert deep_mapper.value_from_graph(Outer, graph, root) == value, "every level is written"


def test_an_aggregate_holds_no_object_it_does_not_own(deep_mapper):
    top = Top(id=EX + "t", outer=Outer(middle=Middle(leaf=Leaf(word="w"))))

    with pytest.raises(ValueError, match="outer"):
        deep_mapper.to_graph(top)


def test_compact_iris_are_not_expanded_in_tracking_slots():
    expanding = Mapper(
        load_schema(TOY_SCHEMA),
        generated_models(*MODULES),
        expand_iri=lambda text: text.replace("ex:", "https://example.org/", 1),
    )
    book = dune(B1, chapters=1).model_copy(update={"creator": "ex:ada"})

    assert expanding.expanded(book).creator == "ex:ada", "the session fills it, not the caller"


def test_a_part_is_minted_without_a_tenant_unless_given_one():
    asked = []
    iris = SimpleNamespace(mint_part=lambda tenant, root, kind: asked.append(tenant) or B1)

    new_part(Chapter, B1, iris=iris, number=1)

    assert asked == [""], "no tenant is made up"


def row(contributor: str | None = None):
    return SimpleNamespace(created=None, creator=None, contributor=contributor)


def test_tracking_lists_every_contributor_and_allows_no_creator():
    tracked = tracking_of([row("urn:b"), row("urn:a"), row()])

    assert (tracked.creator, tracked.contributor) == (None, ["urn:a", "urn:b"]), "as stated"


def part_of(*statements: tuple[URIRef, URIRef]) -> tuple:
    view = load_schema(TOY_SCHEMA)
    node, graph = URIRef(f"{B1}#part"), Graph()
    for predicate, obj in statements:
        graph.add((node, predicate, obj))
    return PartClasses(view), view.induced_slot("chapters", "Book"), node, graph


def test_an_untyped_part_over_a_single_class_is_of_that_class():
    parts, slot, node, graph = part_of((URIRef(EX + "about"), URIRef(EX + "thing")))

    assert parts.of("Book", slot, node, graph) == "Chapter", "a link is no type"


def test_a_part_typed_otherwise_is_refused_by_name():
    parts, slot, node, graph = part_of((RDF.type, URIRef(EX + "Other")))

    with pytest.raises(StoredDataInvalid, match="chapters holds"):
        parts.of("Book", slot, node, graph)


def without_tracking(book: Book) -> Graph:
    return toy_mapper().to_graph(book)


def test_a_book_is_read_whole_without_a_tracking_graph():
    book = dune(B1, chapters=1)  # one, as minted part IRIs give several chapters no fixed order

    read = toy_mapper().from_graph(Book, B1, without_tracking(book), None)

    assert read == book, "the slots after the tracking ones are read too"


def test_a_part_stored_as_a_blank_node_is_refused_naming_its_class():
    book = dune(B1, chapters=1)
    graph, chapter, blank = without_tracking(book), URIRef(book.chapters[0].id), BNode()
    for s, p, o in list(graph):
        if chapter in (s, o):
            graph.remove((s, p, o))
            graph.add((blank if s == chapter else s, p, blank if o == chapter else o))

    with pytest.raises(ValueError, match="Chapter"):
        toy_mapper().from_graph(Book, B1, graph, None)


def test_a_number_in_a_text_slot_is_refused_not_read_as_text():
    graph = without_tracking(dune(B1, chapters=1))
    ((s, p, o),) = [t for t in graph.triples((URIRef(B1), None, Literal("Dune")))]
    graph.remove((s, p, o))
    graph.add((s, p, Literal(5)))

    with pytest.raises(ValidationError):
        toy_mapper().from_graph(Book, B1, graph, None)
