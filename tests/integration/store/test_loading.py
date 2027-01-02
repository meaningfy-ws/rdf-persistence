"""Graph loading against a real Fuseki: scenario 'a broken file', and the commit that registers a load."""

import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID

import pytest
from rdflib import BNode, Graph, Literal, URIRef

from rdf_persistence import InvalidGraph
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.domain.layout import comment_activities, graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import assert_isomorphic
from tests.fixtures.library.domain.generated.values.loan_checks import (
    LoanCheck,
    LoanFinding,
    LoanStatus,
)
from tests.toy import TITLE, value_mapper

pytestmark = pytest.mark.spec("rp-aggregate-store")

TENANT = "https://example.org/libraries/6f1c0c1e"
BOOK = f"{TENANT}/books/{UUID(int=1)}"
RECORDS = str(comment_activities(DEFAULT_IRIS.provenance(TENANT)))  # BOOK has no class
ADA = Principal(id="https://example.org/people/ada")
SELECT_GRAPHS = "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }"
CONSTRUCT = "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $g { ?s ?p ?o } }"
TURTLE = b'<https://example.org/b> <http://purl.org/dc/terms/title> "Dune", "Arrakis" .\n'
BROKEN_TURTLE = b"<https://example.org/b> <http://purl.org/dc/terms/title> ??? ."

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)


@pytest.fixture
async def database(store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    yield name
    await store.drop_dataset(name)


@pytest.fixture
def session(store, database) -> Session:
    return Session(store, database=database, tenant_iri=TENANT, principal=ADA, clock=lambda: NOW)


async def graphs_in(store, database) -> set[str]:
    return {str(row.g) for row in await store.query(database, SELECT_GRAPHS)}


async def contents(store, database, graph: URIRef) -> Graph:
    return (await store.query(database, fill(CONSTRUCT, g=term(graph)))).graph


async def registered(store, database) -> Graph:
    return await contents(store, database, DEFAULT_IRIS.registry(TENANT))


@pytest.mark.spec("rp-aggregate-store", "RDF files load into a graph of their own", "a broken file")
async def test_a_broken_file_fails_with_the_parsers_message_and_creates_no_graph(
    store, database, session
):
    with pytest.raises(InvalidGraph) as raised:
        await session.load_graph(BOOK, BROKEN_TURTLE, rdf_format=RdfFormat.TURTLE)
    with pytest.raises(Exception) as rdflib_raised:
        Graph().parse(data=BROKEN_TURTLE, format="turtle")
    assert str(raised.value) == str(rdflib_raised.value), "the parser's own message"
    assert await graphs_in(store, database) == set(), "no graph was created"


@pytest.mark.spec("rp-aggregate-store", "RDF files load into a graph of their own")
async def test_a_jsonld_file_with_a_context_that_is_not_inline_creates_no_graph(
    store, database, session
):
    data = json.dumps({"@context": "file:///etc/hostname", "@id": "https://example.org/b"}).encode()
    with pytest.raises(InvalidGraph, match="inline"):
        await session.load_graph(BOOK, data, rdf_format=RdfFormat.JSONLD)
    assert await graphs_in(store, database) == set(), "no graph was created"


@pytest.mark.spec("rp-aggregate-store", "RDF files load into a graph of their own")
async def test_a_good_file_lands_in_its_own_graph_under_the_aggregate(store, database, session):
    loaded = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    expected = Graph().parse(data=TURTLE, format="turtle")
    held = await contents(store, database, loaded)
    assert str(loaded).startswith(f"{BOOK}/content/"), "named under the aggregate"
    assert_isomorphic(held, expected)
    registry = str(DEFAULT_IRIS.registry(TENANT))  # holds the load's marker (PD-2)
    assert await graphs_in(store, database) == {str(loaded), registry}, "the graph and its marker"


async def test_the_callers_commit_registers_the_loaded_graph_and_removing_the_aggregate_unregisters_it(
    store, database, session
):
    loaded = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    version = await session.add_graph(BOOK, [(URIRef(BOOK), TITLE, Literal("x"))], [loaded])
    entries = await registered(store, database)
    assert (loaded, v.REGISTRY_OWNED_BY, URIRef(BOOK)) in entries, "owned by the aggregate"
    kind = v.REGISTRY_KIND_IRIS["loaded_graph"]
    assert (loaded, v.REGISTRY_KIND, kind) in entries, "registered as a loaded graph"
    await session.remove(BOOK, version)
    assert len(await registered(store, database)) == 0, "no entry survives the aggregate"


async def test_a_replace_that_drops_a_loaded_graph_unregisters_it(store, database, session):
    first = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    second = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    version = await session.add_graph(BOOK, [], [first, second])
    await session.replace_graph(BOOK, [], version, [second])
    entries = await registered(store, database)
    assert (first, v.REGISTRY_OWNED_BY, URIRef(BOOK)) not in entries, "dropped graph unregistered"
    assert (second, v.REGISTRY_OWNED_BY, URIRef(BOOK)) in entries, "kept graph still registered"
    assert (graph_iri(BOOK), v.REGISTRY_OWNED_BY, URIRef(BOOK)) in entries, "own entry kept"


async def test_blank_nodes_are_stored_once_as_skolem_iris_under_the_graph_iri(
    store, database, session
):
    part = BNode("part")
    triples = [(URIRef(BOOK), TITLE, part), (part, TITLE, Literal("part"))]
    version = await session.add_graph(BOOK, triples)
    await session.replace_graph(BOOK, triples, version)
    stored = await contents(store, database, graph_iri(BOOK))
    plain = [t for t in stored if t[1] not in v.BOOKKEEPING_PREDICATES]
    assert len(plain) == 2, "two statements, none copied by the guarded update's many rows"
    assert not any(isinstance(n, BNode) for t in stored for n in t), "no blank node stored"
    skolem = next(o for s, _, o in plain if s == URIRef(BOOK))
    assert str(skolem).startswith(f"{graph_iri(BOOK)}/.well-known/genid/"), "skolem under the graph"


async def test_removing_the_aggregate_drops_the_triples_of_its_loaded_graphs(
    store, database, session
):
    loaded = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    version = await session.add_graph(BOOK, [(URIRef(BOOK), TITLE, Literal("x"))], [loaded])
    await session.remove(BOOK, version)
    assert await graphs_in(store, database) == {RECORDS}, (
        "no graph, loaded or not, is left but the graph of its records, which are kept"
    )


async def test_replace_drops_the_triples_of_unlisted_loaded_graphs_and_keeps_listed_ones(
    store, database, session
):
    kept = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    dropped = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    version = await session.add_graph(BOOK, [], [kept, dropped])
    await session.replace_graph(BOOK, [], version, [kept])
    assert await graphs_in(store, database) == {
        str(kept),
        str(graph_iri(BOOK)),
        str(DEFAULT_IRIS.registry(TENANT)),
        RECORDS,
    }, "the dropped loaded graph is gone; the kept one, the aggregate and the records remain"


SECOND_BOOK = f"{TENANT}/books/{UUID(int=2)}"


@pytest.mark.spec(
    "rp-aggregate-store", "A loaded graph can be read back", "a graph of another aggregate"
)
async def test_a_loaded_graph_reads_back_and_one_of_another_aggregate_is_not_found(session):
    first = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    second = await session.load_graph(SECOND_BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    await session.add_graph(BOOK, [], [first])
    await session.add_graph(SECOND_BOOK, [], [second])
    expected = Graph().parse(data=TURTLE, format="turtle")
    read = await session.loaded_graph(BOOK, str(first))
    assert_isomorphic(read, expected)
    with pytest.raises(NotFound):
        await session.loaded_graph(BOOK, str(second))


@pytest.mark.spec(
    "rp-aggregate-store",
    "An aggregate's loaded graphs can be listed",
    "a later session finds the loaded graph",
)
async def test_a_later_session_lists_the_loaded_graph_and_reads_it(store, database, session):
    loaded = await session.load_graph(BOOK, TURTLE, rdf_format=RdfFormat.TURTLE)
    await session.add_graph(BOOK, [], [loaded])
    later = Session(store, database=database, tenant_iri=TENANT, principal=ADA, clock=lambda: NOW)
    (graph_iri,) = await later.loaded_graphs(BOOK)
    assert graph_iri == loaded, "the later session lists the loaded graph"
    expected = Graph().parse(data=TURTLE, format="turtle")
    read = await later.loaded_graph(BOOK, graph_iri)
    assert_isomorphic(read, expected)
    with pytest.raises(NotFound):
        await later.loaded_graphs(SECOND_BOOK)


@pytest.mark.spec("rp-aggregate-store", "A value maps to and from a graph")
async def test_t11_a_value_with_nested_blank_nodes_reads_back_from_the_store(
    store, database, session
):
    check = LoanCheck(  # findings in the order the reader returns them (sorted, mapper docstring)
        check_status=LoanStatus.OVERDUE,
        check_findings=[
            LoanFinding(finding_code="fine"),
            LoanFinding(finding_code="late", finding_message="due on the 1st"),
        ],
    )
    root = URIRef("https://example.org/checks/1")
    data = value_mapper().value_to_graph(check, root).serialize(format="turtle").encode()
    loaded = await session.load_graph(BOOK, data, rdf_format=RdfFormat.TURTLE)
    await session.add_graph(BOOK, [(URIRef(BOOK), TITLE, Literal("x"))], [loaded])
    later = Session(store, database=database, tenant_iri=TENANT, principal=ADA, clock=lambda: NOW)
    (listed,) = await later.loaded_graphs(BOOK)
    read = value_mapper().value_from_graph(LoanCheck, await later.loaded_graph(BOOK, listed), root)
    assert read == check, "the value read from the store equals the one written, findings included"


# --- the tenant root's loaded graphs on Fuseki (tenant-root-loads, issue #73) -------------------

ROOT_TRIPLES = [(URIRef(TENANT), TITLE, Literal("Ghent"))]


async def _root_with(session: Session, loaded: list[URIRef]) -> str:
    version = await session.add_graph(TENANT, ROOT_TRIPLES)
    return await session.replace_graph(TENANT, ROOT_TRIPLES, version, loaded_graphs=loaded)


@pytest.mark.spec(
    "rp-aggregate-store", "The tenant root's loaded graphs are registered", "a root load comes back"
)
async def test_it01_a_root_load_comes_back_in_a_later_session(store, database, session):
    loaded = await session.load_graph(TENANT, TURTLE, rdf_format=RdfFormat.TURTLE)
    await _root_with(session, [loaded])
    later = Session(store, database=database, tenant_iri=TENANT, principal=ADA, clock=lambda: NOW)
    assert await later.loaded_graphs(TENANT) == [loaded], "the later session lists the root's load"
    expected = Graph().parse(data=TURTLE, format="turtle")
    read = await later.loaded_graph(TENANT, str(loaded))
    assert_isomorphic(read, expected)


@pytest.mark.spec(
    "rp-aggregate-store",
    "The tenant root's loaded graphs are registered",
    "a replace that drops a root load empties it",
)
async def test_it03_a_root_replace_with_an_empty_list_empties_its_load(store, database, session):
    loaded = await session.load_graph(TENANT, TURTLE, rdf_format=RdfFormat.TURTLE)
    version = await _root_with(session, [loaded])
    await session.replace_graph(TENANT, ROOT_TRIPLES, version, loaded_graphs=[])
    assert await session.loaded_graphs(TENANT) == [], "an emptied root lists no load"
    assert str(loaded) not in await graphs_in(store, database), (
        "the emptied load is gone from the store"
    )
