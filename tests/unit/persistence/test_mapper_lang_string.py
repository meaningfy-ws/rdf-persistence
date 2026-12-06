"""The mapper keeps a language-tagged literal in a ``lang_string`` slot and refuses it elsewhere (langstring-support PD-14)."""

from datetime import date
from typing import Any

import pytest
from rdflib import XSD, Graph, Literal, URIRef

from rdf_persistence import generated_models
from rdf_persistence.collaboration.services.aggregate_validators import AggregateValidators
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import rdf_term
from rdf_persistence.testkit import FakeStore, assert_isomorphic, fake_session
from tests.fixtures.library.domain.generated.books import Book, Genre
from tests.fixtures.library.domain.generated.scans import Scan
from tests.toy import MODULES, TENANT, TOY_SCHEMA, book_iri, dune, shelf, shelf_iri, toy_mapper

pytestmark = pytest.mark.spec("rp-service-api", "A language tag is never dropped")

DCTERMS_TITLE = URIRef("http://purl.org/dc/terms/title")
ISBN = URIRef("http://purl.org/ontology/bibo/isbn")
AUTHOR = URIRef("http://schema.org/author")
ISSUED = URIRef("http://purl.org/dc/terms/issued")
SHELF = URIRef("https://example.org/ns/library#shelf")
BOOK_IRI = book_iri(1)


def book_with_titles(*titles: Literal) -> Book:
    """A book whose ``titles`` are given as they are: ``Book.model_copy`` keeps the literals."""
    return dune(BOOK_IRI).model_copy(update={"titles": list(titles)})


def with_statement(book: Book, predicate: URIRef, obj: Any) -> Graph:
    """The graph of ``book`` with one more statement about it, as legacy or raw data would have."""
    graph = toy_mapper().to_graph(book)
    graph.add((URIRef(book.id), predicate, obj))
    return graph


def with_tagged_isbn() -> list[Any]:
    """The triples of a book as the mapper writes them, plus a raw tagged ISBN: what only a raw write stores (PD-18)."""
    return [
        *toy_mapper().to_triples(dune(BOOK_IRI)),
        (URIRef(BOOK_IRI), ISBN, Literal("Arrakis", lang="en")),
    ]


def read(graph: Graph) -> Book:
    return toy_mapper().from_graph(Book, BOOK_IRI, graph, graph_iri(BOOK_IRI))


def titles_of(graph: Graph) -> Graph:
    """Only the statements about the titles."""
    found = Graph()
    for triple in graph.triples((None, DCTERMS_TITLE, None)):
        found.add(triple)
    return found


def languages(book: Book) -> list[str]:
    return [t.language for t in book.titles or []]


# -- keeping the tags ---------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-service-api",
    "A language tag is never dropped",
    "a read-modify-write keeps the tags",
    part=True,
)
def test_a_read_modify_write_keeps_the_tags_as_given():  # DEC-1, P-2, RISK-2, RISK-7
    original = book_with_titles(Literal("Dune", lang="en"), Literal("Dune", lang="FR"))
    graph = toy_mapper().to_graph(original)
    back = read(graph)
    assert sorted(languages(back)) == ["FR", "en"], "both tags come back as they were written"
    assert [str(t) for t in back.titles or []] == ["Dune", "Dune"], "both values come back"
    back.label = "Dune, revised"
    rewritten = toy_mapper().to_graph(back)
    assert_isomorphic(titles_of(rewritten), titles_of(graph))
    assert {t.language for t in titles_of(rewritten).objects()} == {"en", "FR"}, (
        "the written tags are the read ones, case included"
    )


def test_two_titles_that_differ_only_in_the_case_of_the_tag_are_one_value():  # RISK-7, W3
    graph = toy_mapper().to_graph(
        book_with_titles(Literal("Dune", lang="en"), Literal("Dune", lang="EN"))
    )
    assert len(titles_of(graph)) == 1, "rdflib compares tags without case: one triple, one value"
    assert len(read(graph).titles or []) == 1, "and one value comes back"


def test_the_tagged_literal_is_written_unchanged_in_a_lang_slot():
    graph = toy_mapper().to_graph(book_with_titles(Literal("Duna", lang="es-419")))
    (title,) = graph.objects(URIRef(BOOK_IRI), DCTERMS_TITLE)
    assert isinstance(title, Literal), "a literal"
    assert (str(title), title.language, title.datatype) == ("Duna", "es-419", None), (
        "the tag is kept, no datatype is added"
    )


# -- refusing what does not fit -----------------------------------------------------------------

TAGGED = Literal("Arrakis", lang="en")
PLAIN = Literal("Arrakis")


@pytest.mark.spec("rp-service-api", "A language tag is never dropped", confidence="medium")
@pytest.mark.parametrize(
    ("predicate", "term"),
    [(ISBN, PLAIN), (DCTERMS_TITLE, TAGGED)],
    ids=["plain in string", "tagged in lang"],
)
def test_a_literal_that_fits_its_slot_is_read(predicate, term):  # DEC-4
    graph = with_statement(book_with_titles(), predicate, term)
    assert read(graph), "the literal fits its slot"


@pytest.mark.parametrize(
    ("predicate", "term", "named"),
    [
        (ISBN, TAGGED, "Book.isbn holds a language-tagged literal (@en)"),
        (AUTHOR, TAGGED, "Book.authors holds a language-tagged literal (@en)"),
        (DCTERMS_TITLE, PLAIN, "Book.titles"),
    ],
    ids=["tagged in string", "tagged in a list", "plain in lang"],
)
def test_a_tagged_literal_is_refused_outside_a_lang_slot_and_a_plain_one_inside_it(
    predicate, term, named
):  # DEC-4
    graph = with_statement(book_with_titles(), predicate, term)
    with pytest.raises(StoredDataInvalid) as raised:
        read(graph)
    assert named in str(raised.value), "the error names class, slot and, for a tag, the tag"


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", confidence="medium", part=True
)
def test_the_refusal_of_a_tag_points_at_the_fix():
    with pytest.raises(StoredDataInvalid, match="range the slot lang_string"):
        read(with_statement(book_with_titles(), ISBN, TAGGED))


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", confidence="medium", part=True
)
def test_the_refusal_of_a_plain_literal_points_at_the_migration():
    with pytest.raises(StoredDataInvalid, match="SPARQL"):
        read(with_statement(book_with_titles(), DCTERMS_TITLE, PLAIN))


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", confidence="medium", part=True
)
def test_an_iri_in_a_lang_slot_is_refused_too():
    graph = with_statement(book_with_titles(), DCTERMS_TITLE, URIRef("urn:x"))
    with pytest.raises(StoredDataInvalid, match="Book.titles"):
        read(graph)


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", "a tagged literal in a string slot"
)
async def test_a_session_read_of_a_tagged_literal_in_a_string_slot_is_refused():
    async with fake_session(tenant_iri=TENANT) as session:
        await session.add_graph(BOOK_IRI, with_tagged_isbn())
        with pytest.raises(StoredDataInvalid, match="Book.isbn"):
            await UnitOfWork(session, toy_mapper()).get(Book, BOOK_IRI)


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", "a tagged literal in a string slot"
)
async def test_a_write_guards_read_of_the_stored_aggregate_refuses_it_and_stores_nothing():
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT) as plain:
        version = await plain.add_graph(BOOK_IRI, with_tagged_isbn())
        before = (await plain.get_graph(BOOK_IRI))[0]
    view = load_schema(TOY_SCHEMA)
    guards = WriteGuards(
        toy_mapper(),
        generated_models(*MODULES),
        Listings(view),
        None,
        validators=AggregateValidators(
            view, {"Book": [lambda old, new, who, reader: None]}, TOY_SCHEMA.parent
        ),
    )
    async with fake_session(store, tenant_iri=TENANT, guards=guards) as session:
        with pytest.raises(StoredDataInvalid, match="Book.isbn"):
            await session.replace_graph(BOOK_IRI, toy_mapper().to_triples(dune(BOOK_IRI)), version)
        assert_isomorphic((await session.get_graph(BOOK_IRI))[0], before)


# -- order --------------------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-aggregate-store",
    "An aggregate's slots map to and from its graph",
    "a list comes back in one order",
)
def test_the_titles_come_back_in_one_order_whatever_the_order_they_were_added_in():
    one, two = Literal("Dune", lang="en"), Literal("Dune", lang="fr")
    forward, backward = Graph(), Graph()
    base = toy_mapper().to_graph(book_with_titles())
    for graph, titles in ((forward, (one, two)), (backward, (two, one))):
        graph += base
        for title in titles:
            graph.add((URIRef(BOOK_IRI), DCTERMS_TITLE, title))
    assert languages(read(forward)) == languages(read(backward)) == ["en", "fr"], (
        "same text, sorted by tag"
    )


@pytest.mark.spec(
    "rp-aggregate-store", "An aggregate's slots map to and from its graph", confidence="medium"
)
def test_the_objects_of_a_string_slot_come_back_in_the_order_of_their_text():
    graph = toy_mapper().to_graph(dune(BOOK_IRI))
    for obj in (Literal("b"), Literal("urn:x"), Literal("a")):
        graph.add((URIRef(BOOK_IRI), AUTHOR, obj))
    assert read(graph).authors == ["Herbert", "a", "b", "urn:x"], "sorted by text"


@pytest.mark.spec(
    "rp-aggregate-store",
    "An aggregate's slots map to and from its graph",
    "an IRI in a string slot is refused",
)
def test_an_iri_in_a_string_slot_is_refused_as_stored_data_naming_the_class_and_the_slot():
    """#656: the stored term fits the slot's range no more than a tagged literal does."""
    with pytest.raises(StoredDataInvalid, match=r"Book\.authors holds the IRI <urn:x>"):
        read(with_statement(dune(BOOK_IRI), AUTHOR, URIRef("urn:x")))


# -- rdf_term -----------------------------------------------------------------------------------


def slot_of(name: str, cls: str = "Book"):
    return toy_mapper().view.induced_slot(name, cls)


def test_rdf_term_returns_a_tagged_literal_unchanged_for_a_lang_range():
    tagged = Literal("Dune", lang="FR")
    result = rdf_term(toy_mapper().view, slot_of("titles"), tagged)
    assert result == tagged, "the same literal"
    assert getattr(result, "language", None) == "FR", "the tag as given"


@pytest.mark.spec("rp-service-api", "A language tag is never dropped", confidence="medium")
@pytest.mark.parametrize(
    "value",
    [Literal("Dune"), "Dune", Literal("5", datatype=XSD.integer), 5],
    ids=["untagged literal", "text", "typed literal", "number"],
)
def test_rdf_term_refuses_a_value_that_is_not_a_tagged_literal_for_a_lang_range(value):
    with pytest.raises(ValueError, match="titles|language"):
        rdf_term(toy_mapper().view, slot_of("titles"), value)


# -- the other slot kinds are left as they were ---------------------------------------------------


@pytest.mark.spec(
    "rp-aggregate-store",
    "An aggregate's slots map to and from its graph",
    "each slot kind round-trips",
)
def test_a_book_of_every_other_slot_kind_round_trips_as_before():
    on, prequel = shelf(shelf_iri(1)).id, book_iri(2)
    book = dune(BOOK_IRI, isbn="978-0", shelf=on, sequel_of=prequel).model_copy(
        update={"published": date(1965, 8, 1)}
    )
    graph = toy_mapper().to_graph(book)
    back = read(graph)
    assert back.isbn == "978-0", "a string is its Python text"
    assert back.published == date(1965, 8, 1), "a date is its Python date"
    assert back.genre == Genre.FICTION.value, "an enum is its value"
    assert (back.shelf, back.sequel_of) == (on, prequel), "a reference is its IRI"
    assert sorted(c.number for c in back.chapters or []) == [1, 2], "an integer is its Python int"
    assert (URIRef(BOOK_IRI), ISBN, Literal("978-0")) in graph, "a string is written plain"
    assert (URIRef(BOOK_IRI), ISSUED, Literal(date(1965, 8, 1))) in graph, "a date keeps xsd:date"


@pytest.mark.spec(
    "rp-aggregate-store",
    "An aggregate's slots map to and from its graph",
    "each slot kind round-trips",
)
def test_a_boolean_slot_round_trips_as_before():
    flat = shelf(shelf_iri(2), nests=True)
    mapper = toy_mapper()
    back = mapper.from_graph(type(flat), flat.id, mapper.to_graph(flat), graph_iri(flat.id))
    assert back.nests is True, "a boolean is its Python bool"


@pytest.mark.spec(
    "rp-aggregate-store",
    "An aggregate's slots map to and from its graph",
    "a reference comes back as the IRI it holds",
)
def test_a_scan_reference_is_left_as_it_was():
    scan = Scan(
        id=f"{TENANT}/scans/{book_iri(3)[-36:]}", label="s", description="d", scan_of=BOOK_IRI
    )
    back = toy_mapper().from_graph(Scan, scan.id, toy_mapper().to_graph(scan), graph_iri(scan.id))
    assert back.scan_of == BOOK_IRI, "a reference is its IRI"
