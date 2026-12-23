"""The mapper and unit of work against a real Fuseki: the round trip of the toy library."""

import uuid
from collections.abc import AsyncIterator
from uuid import UUID

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.core.domain.exceptions import Conflict, StoredDataInvalid
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.services.iris import (
    DEFAULT_IRIS,
)
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from tests.fixtures.library.domain.generated.books import Book, Genre
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.fixtures.library.domain.generated.scans import Scan
from tests.toy import ADA, TENANT, access, book_iri, dune, toy_mapper

pytestmark = pytest.mark.spec("rp-aggregate-store")


@pytest.fixture
async def database(store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    yield name
    await store.drop_dataset(name)


@pytest.fixture
async def session(store: FusekiStore, database: str) -> AsyncIterator[Session]:
    async with open_session(
        store, database=database, tenant_iri=TENANT, principal=Principal(id=ADA)
    ) as opened:
        yield opened


DCTERMS_TITLE = URIRef("http://purl.org/dc/terms/title")
ISBN = URIRef("http://purl.org/ontology/bibo/isbn")


def unit(session: Session) -> UnitOfWork:
    return UnitOfWork(session, toy_mapper())


async def test_a_book_with_chapters_and_notes_comes_back_equal_with_its_tracking(session):
    iri = book_iri(1)
    book = dune(iri)
    work = unit(session)
    work.add(book)
    await work.commit()
    back = await unit(session).get(Book, iri)
    assert back.genre == Genre.FICTION.value, (
        "the enum is stored as its meaning and read as its value"
    )
    assert sorted(c.number for c in back.chapters) == [1, 2], "the chapters nest back"
    assert [len(c.notes) for c in back.chapters] == [1, 1], "each chapter keeps its note"
    assert back.creator == ADA, "tracking is read from the graph IRI"
    assert back.created is not None, "tracking is read from the graph IRI"


async def test_a_scan_keeps_its_reference_to_a_book_as_an_iri(session):
    scan = Scan(
        id=f"{TENANT}/scans/{UUID(int=1)}", label="Scan", description="d", scan_of=book_iri(1)
    )
    work = unit(session)
    work.add(scan)
    await work.commit()
    assert (await unit(session).get(Scan, scan.id)).scan_of == book_iri(1), (
        "a scan keeps its reference to the book as an IRI"
    )


@pytest.mark.spec("rp-metamodel", "Access is modelled with an ODRL subset")
async def test_grants_and_prohibitions_round_trip_through_skolem_iris(session):
    record = access(
        grants=[Grant(assignee=ADA, target=TENANT, role="librarian")],
        prohibitions=[Prohibition(assignee=ADA, target=book_iri(1), action=Action.DELETE)],
    )
    work = unit(session)
    work.add(record)
    await work.commit()
    back = await unit(session).get(LibraryAccess, record.id)
    assert back.grants == record.grants, "the grants survive the round trip"
    assert back.prohibitions == record.prohibitions, "the prohibitions survive the round trip"


@pytest.mark.spec("rp-aggregate-store", "One named graph per aggregate, at a derived IRI")
async def test_the_tenant_root_lives_in_the_meta_graph(session):
    work = unit(session)
    work.add(Library(id=TENANT, label="City library", description="d", city="Ghent"))
    await work.commit()
    assert (await unit(session).get(Library, TENANT)).city == "Ghent", (
        "the tenant root is read back from the meta graph"
    )


@pytest.mark.spec("rp-aggregate-store", "Stale writes are refused")
async def test_the_part_iris_survive_an_edit_and_a_second_editor_conflicts(session):
    iri = book_iri(2)
    seed = unit(session)
    seed.add(dune(iri))
    await seed.commit()
    one, two = unit(session), unit(session)
    first, second = await one.get(Book, iri), await two.get(Book, iri)
    before = sorted(c.id for c in first.chapters)
    first.label = "edited"
    one.add(first)
    await one.commit()
    second.label = "also edited"
    two.add(second)
    with pytest.raises(Conflict):
        await two.commit()
    assert sorted(c.id for c in (await unit(session).get(Book, iri)).chapters) == before, (
        "the parts keep their IRIs after an edit"
    )


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", "a read-modify-write keeps the tags"
)
async def test_a_read_modify_write_keeps_the_language_tags_and_the_store_isomorphic(
    session,
):  # RISK-2
    iri = book_iri(4)
    titles = [Literal("Dune", lang="en"), Literal("Dune", lang="FR")]
    seed = unit(session)
    seed.add(dune(iri).model_copy(update={"titles": titles}))
    await seed.commit()
    work = unit(session)
    book = await work.get(Book, iri)
    # Fuseki returns the tag lower-cased (RISK-7: rdflib treats both cases as equal), so compare lower-cased
    assert sorted(t.language.lower() for t in book.titles or []) == ["en", "fr"], (
        "both tags are read as stored"
    )
    work.add(book)
    await work.commit()
    stored, _, _ = await session.get_graph(iri)
    written = toy_mapper().to_graph(book)
    expected = Graph()
    for triple in written.triples((URIRef(iri), DCTERMS_TITLE, None)):
        expected.add(triple)
    held = Graph()
    for triple in stored.triples((URIRef(iri), DCTERMS_TITLE, None)):
        held.add(triple)
    assert isomorphic(held, expected), "the store holds the titles as the mapper wrote them"
    assert sorted(o.language.lower() for o in held.objects()) == ["en", "fr"], (
        "the read-modify-write keeps both tags"
    )


@pytest.mark.spec(
    "rp-service-api", "A language tag is never dropped", "a tagged literal in a string slot"
)
async def test_a_tagged_literal_in_a_string_slot_is_refused_and_the_store_is_unchanged(session):
    iri = book_iri(5)
    triples = [
        *toy_mapper().to_triples(dune(iri)),
        (URIRef(iri), ISBN, Literal("Arrakis", lang="en")),  # raw: SHACL refuses it on API writes
    ]
    await session.add_graph(iri, triples)
    before, _, _ = await session.get_graph(iri)
    with pytest.raises(StoredDataInvalid, match=r"Book\.isbn.*@en"):
        await unit(session).get(Book, iri)
    after, _, _ = await session.get_graph(iri)
    assert isomorphic(before, after), "the refused read leaves the store as it was"


async def test_editing_the_root_keeps_the_loaded_graphs_and_their_entries(session, store, database):
    iri = book_iri(3)
    ttl = b'<https://example.org/b> <http://purl.org/dc/terms/title> "Dune" .\n'
    loaded = await session.load_graph(iri, ttl, rdf_format=RdfFormat.TURTLE)
    await session.add_graph(iri, list(toy_mapper().to_graph(dune(iri))), [loaded])
    work = unit(session)
    book = await work.get(Book, iri)
    book.label = "Renamed"
    work.add(book)
    await work.commit()
    held = f"ASK {{ GRAPH <{loaded}> {{ ?s ?p ?o }} }}"
    entry = f"ASK {{ GRAPH <{DEFAULT_IRIS.registry(TENANT)}> {{ <{loaded}> ?p ?o }} }}"
    assert (await store.query(database, held)).askAnswer, "the loaded graph keeps its triples"
    assert (await store.query(database, entry)).askAnswer, "and its registry entry"
