"""The session against each real store: scenarios 'graph name', 'two editors', 'a commit records who and when'."""

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import Conflict, DatabaseGone, InvalidIri, NotFound
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import assert_isomorphic
from tests.integration.store.sessions import (
    ADA,
    BEN,
    CY,
    TENANT,
    TITLE,
    Ticker,
    book,
    graph_of,
    session_for,
    title,
)

pytestmark = pytest.mark.spec("rp-aggregate-store")

SELECT_GRAPHS = "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }"


class RendezvousStore:
    """Delegates to ``store``; holds each update until ``parties`` have reached it, so two commits
    are in flight together."""

    barrier: asyncio.Barrier | None = None

    def __init__(self, store: Store) -> None:
        self._store = store

    def __getattr__(self, name: str):
        return getattr(self._store, name)

    async def update(self, dataset: str, sparql: str) -> None:
        if self.barrier is not None:
            await self.barrier.wait()
        await self._store.update(dataset, sparql)


def without_bookkeeping(graph: Graph) -> Graph:
    plain = Graph()
    for s, p, o in graph:
        if p not in v.BOOKKEEPING_PREDICATES:
            plain.add((s, p, o))
    return plain


@pytest.fixture
def store(store: Store) -> RendezvousStore:
    return RendezvousStore(store)


@pytest.fixture
async def database(store: RendezvousStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    yield name
    await store.drop_dataset(name)


async def graphs_in(store, database) -> set[str]:
    return {str(row.g) for row in await store.query(database, SELECT_GRAPHS)}


async def about_graph(store, database, graph: URIRef) -> Graph:
    """Every statement whose subject is the graph IRI, in that graph."""
    query = fill("CONSTRUCT { $g ?p ?o } WHERE { GRAPH $g { $g ?p ?o } }", g=term(graph))
    return (await store.query(database, query)).graph


async def registry(store, database) -> Graph:
    query = fill(
        "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $r { ?s ?p ?o } }",
        r=term(DEFAULT_IRIS.registry(TENANT)),
    )
    return (await store.query(database, query)).graph


@pytest.mark.spec(
    "rp-aggregate-store", "One named graph per aggregate, at a derived IRI", "graph name"
)
async def test_an_aggregate_is_stored_in_its_derived_graph_and_never_in_a_graph_named_after_the_root(
    store, database
):
    session = session_for(store, database)
    await session.add_graph(book(1), title(book(1), "Dune"))
    names = await graphs_in(store, database)
    assert str(graph_iri(book(1))) in names, "the derived graph holds the triples"
    assert book(1) not in names, "no graph is named after the root"


async def test_get_graph_returns_what_was_added_and_its_version(store, database):
    session = session_for(store, database)
    version = await session.add_graph(book(1), title(book(1), "Dune"))
    graph, _, read = await session.get_graph(book(1))
    assert read == version, "the version read is the one returned by the commit"
    expected = graph_of(title(book(1), "Dune"))
    assert_isomorphic(without_bookkeeping(graph), expected)


async def test_a_graph_read_can_be_written_back_as_it_is(store, database):
    session = session_for(store, database)
    version = await session.add_graph(book(1), title(book(1), "Dune"))
    graph, _, _ = await session.get_graph(book(1))
    new_version = await session.replace_graph(book(1), graph, version)
    assert new_version != version, "a write-back is a new version"
    stored = await about_graph(store, database, graph_iri(book(1)))
    assert len(list(stored.objects(graph_iri(book(1)), v.CREATOR))) == 1, (
        "no duplicated bookkeeping"
    )


@pytest.mark.spec("rp-aggregate-store", "SPARQL is never built by concatenating input")
@pytest.mark.parametrize(
    "hostile", ['"} ; DROP ALL ; #\n\\', "\x1f0000"], ids=["injection", "control-then-hex"]
)
async def test_hostile_literals_are_stored_and_read_back_unchanged(store, database, hostile):
    session = session_for(store, database)
    await session.add_graph(book(1), title(book(1), hostile))
    graph, _, _ = await session.get_graph(book(1))
    assert (URIRef(book(1)), TITLE, Literal(hostile)) in graph, "stored as a plain value"
    assert str(graph_iri(book(1))) in await graphs_in(store, database), "nothing was dropped"


async def test_getting_a_missing_graph_is_not_found(store, database):
    with pytest.raises(NotFound):
        await session_for(store, database).get_graph(book(1))


async def test_adding_an_existing_aggregate_is_a_conflict_and_keeps_the_first(store, database):
    session = session_for(store, database)
    await session.add_graph(book(1), title(book(1), "first"))
    with pytest.raises(Conflict):
        await session.add_graph(book(1), title(book(1), "second"))
    graph, _, _ = await session.get_graph(book(1))
    assert (URIRef(book(1)), TITLE, Literal("first")) in graph, "the first stays"
    assert (URIRef(book(1)), TITLE, Literal("second")) not in graph, "the second is not stored"


@pytest.mark.spec("rp-aggregate-store", "Stale writes are refused")
async def test_replacing_with_the_current_version_stores_the_new_triples_under_a_new_version(
    store, database
):
    session = session_for(store, database)
    first = await session.add_graph(book(1), title(book(1), "old"))
    second = await session.replace_graph(book(1), title(book(1), "new"), first)
    graph, _, read = await session.get_graph(book(1))
    expected = graph_of(title(book(1), "new"))
    assert read == second != first, "a fresh token, never the old one"
    assert_isomorphic(without_bookkeeping(graph), expected)


@pytest.mark.spec("rp-aggregate-store", "Stale writes are refused")
async def test_replacing_with_a_stale_version_is_a_conflict_and_changes_nothing(store, database):
    session = session_for(store, database)
    first = await session.add_graph(book(1), title(book(1), "old"))
    await session.replace_graph(book(1), title(book(1), "winner"), first)
    before, _, version = await session.get_graph(book(1))
    with pytest.raises(Conflict):
        await session.replace_graph(book(1), title(book(1), "loser"), first)
    after, _, version_after = await session.get_graph(book(1))
    assert version_after == version, "the version did not move"
    assert_isomorphic(after, before)


async def test_replacing_a_missing_graph_is_not_found(store, database):
    with pytest.raises(NotFound):
        await session_for(store, database).replace_graph(book(1), title(book(1), "x"), "v")


@pytest.mark.spec("rp-aggregate-store", "Stale writes are refused", "two editors")
async def test_two_editors_who_read_the_same_version_get_one_commit_and_one_conflict(
    store, database
):
    await session_for(store, database).add_graph(book(1), title(book(1), "v0"))
    _, _, seen = await session_for(store, database).get_graph(book(1))
    store.barrier = asyncio.Barrier(2)
    ada, ben = session_for(store, database, ADA), session_for(store, database, BEN)
    outcomes = await asyncio.gather(
        ada.replace_graph(book(1), title(book(1), "by ada"), seen),
        ben.replace_graph(book(1), title(book(1), "by ben"), seen),
        return_exceptions=True,
    )
    store.barrier = None
    winners = [o for o in outcomes if isinstance(o, str)]
    losers = [o for o in outcomes if isinstance(o, Conflict)]
    assert (len(winners), len(losers)) == (1, 1), f"one wins, one conflicts: {outcomes}"
    graph, _, stored = await session_for(store, database).get_graph(book(1))
    winning_title = "by ada" if isinstance(outcomes[0], str) else "by ben"
    expected = graph_of(title(book(1), winning_title))
    assert stored == winners[0], "the stored token is the winner's"
    assert_isomorphic(without_bookkeeping(graph), expected)
    assert len(await registry(store, database)) == 3, "one registry entry, nothing half-written"


async def test_two_adds_of_one_iri_give_one_success_and_one_conflict(store, database):
    store.barrier = asyncio.Barrier(2)
    ada, ben = session_for(store, database, ADA), session_for(store, database, BEN)
    outcomes = await asyncio.gather(
        ada.add_graph(book(1), title(book(1), "by ada")),
        ben.add_graph(book(1), title(book(1), "by ben")),
        return_exceptions=True,
    )
    store.barrier = None
    winners = [o for o in outcomes if isinstance(o, str)]
    assert (len(winners), sum(isinstance(o, Conflict) for o in outcomes)) == (1, 1), outcomes
    graph, _, stored = await session_for(store, database).get_graph(book(1))
    assert stored == winners[0], "the stored token is the winner's"
    assert len(list(graph.objects(None, v.VERSION))) == 1, "one version token, nothing doubled"
    assert len(list(graph.objects(URIRef(book(1)), TITLE))) == 1, "one title, the winner's"
    assert len(await registry(store, database)) == 3, "one registry entry"


@pytest.mark.spec(
    "rp-iri-policy",
    "Only IRIs the policy would mint are accepted",
    "a loaded graph of another aggregate",
)
@pytest.mark.parametrize(
    "bad", [graph_iri(book(2)), DEFAULT_IRIS.registry(TENANT)], ids=["aggregate", "registry"]
)
async def test_a_loaded_graph_outside_the_aggregate_is_refused_and_nothing_changes(
    store, database, bad
):
    session = session_for(store, database)
    await session.add_graph(book(2), title(book(2), "victim"))
    before = await graphs_in(store, database)
    with pytest.raises(InvalidIri, match="not loaded graphs"):
        await session.add_graph(book(1), [], [bad])
    assert await graphs_in(store, database) == before, "no graph was touched"
    graph, _, _ = await session.get_graph(book(2))
    assert (URIRef(book(2)), TITLE, Literal("victim")) in graph, "the other aggregate is intact"


@pytest.mark.spec(
    "rp-metamodel", "Write tracking is stated about the graph", "a commit records who and when"
)
async def test_a_commit_records_who_and_when_about_the_graph_iri_and_not_the_root(store, database):
    clock = Ticker()
    graph = graph_iri(book(1))
    ada = session_for(store, database, ADA, clock)
    first = await ada.add_graph(book(1), title(book(1), "v1"))
    created = clock.tracked
    stored = await about_graph(store, database, graph)
    assert (graph, v.CREATED, Literal(created)) in stored, "created is the first commit's time"
    assert (graph, v.CREATOR, URIRef(ADA.id)) in stored, "creator is the first committer"
    assert (graph, v.MODIFIED, None) not in stored, "nothing modified yet"
    graph_read, _, _ = await ada.get_graph(book(1))
    on_root = [p for p in graph_read.predicates(URIRef(book(1))) if p in v.BOOKKEEPING_PREDICATES]
    assert on_root == [], "the root entity carries no tracking"
    await session_for(store, database, BEN, clock).replace_graph(
        book(1), title(book(1), "v2"), first
    )
    stored = await about_graph(store, database, graph)
    assert (graph, v.CREATED, Literal(created)) in stored, "created is kept"
    assert (graph, v.CREATOR, URIRef(ADA.id)) in stored, "creator is kept"
    assert (graph, v.MODIFIED, Literal(clock.tracked)) in stored, (
        "modified is the second commit's time"
    )
    assert set(stored.objects(graph, v.CONTRIBUTOR)) == {URIRef(BEN.id)}, "the committer is added"


@pytest.mark.spec("rp-metamodel", "Write tracking is stated about the graph")
async def test_contributors_accumulate_and_modified_is_replaced(store, database):
    clock = Ticker()
    graph = graph_iri(book(1))
    version = await session_for(store, database, ADA, clock).add_graph(book(1), title(book(1), "1"))
    for principal in (BEN, CY, BEN):
        version = await session_for(store, database, principal, clock).replace_graph(
            book(1), title(book(1), "n"), version
        )
    stored = await about_graph(store, database, graph)
    assert set(stored.objects(graph, v.CONTRIBUTOR)) == {URIRef(BEN.id), URIRef(CY.id)}, "each once"
    assert list(stored.objects(graph, v.MODIFIED)) == [Literal(clock.tracked)], (
        "one modified, the last"
    )
    assert list(stored.objects(graph, v.CREATOR)) == [URIRef(ADA.id)], "one creator"


async def test_the_registry_entry_is_written_replaced_and_removed_with_the_aggregate(
    store, database
):
    session = session_for(store, database)
    entry = graph_iri(book(1))
    version = await session.add_graph(book(1), title(book(1), "a"))
    after_add = await registry(store, database)
    assert (entry, v.REGISTRY_OWNED_BY, URIRef(book(1))) in after_add, "owner recorded"
    assert (entry, v.REGISTRY_KIND, v.REGISTRY_KIND_IRIS["aggregate"]) in after_add, "kind recorded"
    version = await session.replace_graph(book(1), title(book(1), "b"), version)
    after_replace = await registry(store, database)
    assert_isomorphic(after_replace, after_add)
    await session.remove(book(1), version)
    assert len(await registry(store, database)) == 0, "the entry goes with the aggregate"


@pytest.mark.spec("rp-aggregate-store", "Stale writes are refused")
async def test_removing_with_a_stale_version_is_a_conflict_and_keeps_everything(store, database):
    session = session_for(store, database)
    first = await session.add_graph(book(1), title(book(1), "a"))
    await session.replace_graph(book(1), title(book(1), "b"), first)
    with pytest.raises(Conflict):
        await session.remove(book(1), first)
    graph, _, _ = await session.get_graph(book(1))
    assert (URIRef(book(1)), TITLE, Literal("b")) in graph, "the aggregate is still there"
    assert len(await registry(store, database)) == 3, "and so is its entry"


async def test_removing_with_the_current_version_deletes_the_graph_and_removing_a_missing_one_is_not_found(
    store, database
):
    session = session_for(store, database)
    version = await session.add_graph(book(1), title(book(1), "a"))
    await session.remove(book(1), version)
    assert str(graph_iri(book(1))) not in await graphs_in(store, database), "graph gone"
    with pytest.raises(NotFound):
        await session.remove(book(1), version)


async def test_other_aggregates_are_not_touched_by_a_commit(store, database):
    session = session_for(store, database)
    await session.add_graph(book(2), title(book(2), "neighbour"))
    neighbour, _, _ = await session.get_graph(book(2))
    version = await session.add_graph(book(1), title(book(1), "a"))
    await session.replace_graph(book(1), title(book(1), "b"), version)
    await session.remove(book(1), (await session.get_graph(book(1)))[2])
    after, _, _ = await session.get_graph(book(2))
    assert_isomorphic(after, neighbour)
    assert len(await registry(store, database)) == 3, "the neighbour keeps its entry"


@pytest.mark.spec("rp-aggregate-store", "One named graph per aggregate, at a derived IRI")
async def test_the_tenant_root_lives_in_the_meta_graph_versioned_and_tracked_without_a_registry_entry(
    store, database
):
    session = session_for(store, database)
    meta = DEFAULT_IRIS.meta(TENANT)
    first = await session.add_graph(TENANT, title(TENANT, "Central"))
    names = await graphs_in(store, database)
    assert str(meta) in names, "the root is in the meta graph"
    assert str(graph_iri(TENANT)) not in names, "not in a graph of its own"
    second = await session.replace_graph(TENANT, title(TENANT, "Renamed"), first)
    with pytest.raises(Conflict):
        await session.replace_graph(TENANT, title(TENANT, "Stale"), first)
    stored = await about_graph(store, database, meta)
    assert (meta, v.VERSION, Literal(second)) in stored, "versioned about the meta graph"
    assert (meta, v.CREATOR, URIRef(ADA.id)) in stored, "tracked about the meta graph"
    assert len(await registry(store, database)) == 0, "no registry entry"


@pytest.mark.spec("rp-metamodel", "Write tracking is stated about the graph")
async def test_client_sent_bookkeeping_is_not_stored(store, database):
    session = session_for(store, database)
    graph = graph_iri(book(1))
    forged = [
        (graph, v.CREATOR, URIRef("https://example.org/people/mallory")),
        *title(book(1), "a"),
    ]
    await session.add_graph(book(1), forged)
    stored = await about_graph(store, database, graph)
    assert list(stored.objects(graph, v.CREATOR)) == [URIRef(ADA.id)], "the session's creator only"


@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.get_graph(book(1)),
        lambda s: s.add_graph(book(1), title(book(1), "x")),
        lambda s: s.replace_graph(book(1), title(book(1), "x"), "v"),
        lambda s: s.remove(book(1), "v"),
        lambda s: s.loaded_graph(book(1), DEFAULT_IRIS.mint_loaded_graph(tenant="", root=book(1))),
    ],
    ids=["get", "add", "replace", "remove", "loaded_graph"],
)
async def test_a_dropped_database_is_database_gone(store, call):
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    session = session_for(store, name)
    await store.drop_dataset(name)
    with pytest.raises(DatabaseGone):
        await call(session)


async def test_open_session_yields_a_working_session(store, database):
    async with open_session(store, database=database, tenant_iri=TENANT, principal=ADA) as session:
        await session.add_graph(book(1), title(book(1), "via the context manager"))
        graph, _, _ = await session.get_graph(book(1))
    assert (URIRef(book(1)), TITLE, Literal("via the context manager")) in graph, "stored"


@pytest.mark.spec("rp-aggregate-store", "A session finds aggregates by slot values", "one match")
async def test_find_returns_the_aggregate_with_the_value_on_a_real_store(store, database):
    from rdf_persistence.persistence.services.listing import Listings
    from rdf_persistence.schema.services.schema import load_schema
    from tests.fixtures.library.domain.generated.scans import Scan
    from tests.toy import TOY_SCHEMA, toy_mapper

    session = Session(
        store,
        database=database,
        tenant_iri=TENANT,
        principal=ADA,
        clock=Ticker(),
        listings=Listings(load_schema(TOY_SCHEMA)),
    )
    iris = [
        str(DEFAULT_IRIS.aggregate(TENANT, "scan", "scans", str(uuid.UUID(int=n)))) for n in (1, 2)
    ]
    for iri, name in zip(iris, ("a", "b"), strict=True):
        await session.add_graph(
            iri, toy_mapper().to_triples(Scan(id=iri, label="scan", file_name=name))
        )
    assert await session.find(Scan, file_name="a") == [iris[0]], (
        "find returns the aggregate with the value"
    )


@pytest.mark.spec(
    "rp-aggregate-store", "A session finds aggregates without a value for a slot", "absence"
)
async def test_find_by_none_returns_the_aggregates_with_no_value_on_a_real_store(store, database):
    from rdf_persistence.persistence.services.listing import Listings
    from rdf_persistence.schema.services.schema import load_schema
    from tests.fixtures.library.domain.generated.scans import Scan
    from tests.toy import TOY_SCHEMA, toy_mapper

    session = Session(
        store,
        database=database,
        tenant_iri=TENANT,
        principal=ADA,
        clock=Ticker(),
        listings=Listings(load_schema(TOY_SCHEMA)),
    )
    iris = [
        str(DEFAULT_IRIS.aggregate(TENANT, "scan", "scans", str(uuid.UUID(int=n)))) for n in (1, 2)
    ]
    for iri, media in zip(iris, (None, "text/plain"), strict=True):
        await session.add_graph(
            iri, toy_mapper().to_triples(Scan(id=iri, label="scan", media_type=media))
        )
    assert await session.find(Scan, media_type=None) == [iris[0]], "the scan with no media type"
    assert await session.find(Scan, media_type=None, label="scan") == [iris[0]], "and a filter"
    with pytest.raises(ValueError, match="None cannot be combined"):
        await session.find(Scan, media_type=[None, "text/plain"])


@pytest.mark.spec("rp-aggregate-store", "find filters through references", "a dotted keyword")
async def test_find_with_a_dotted_keyword_goes_through_the_reference_on_a_real_store(
    store, database
):  # S8
    from rdf_persistence.persistence.services.listing import Listings
    from rdf_persistence.schema.services.schema import load_schema
    from tests.fixtures.library.domain.generated.books import Author, Book
    from tests.toy import TOY_SCHEMA, toy_mapper

    session = Session(
        store,
        database=database,
        tenant_iri=TENANT,
        principal=ADA,
        clock=Ticker(),
        listings=Listings(load_schema(TOY_SCHEMA)),
    )
    authors = [
        str(DEFAULT_IRIS.aggregate(TENANT, "author", "authors", str(uuid.UUID(int=n))))
        for n in (1, 2)
    ]
    books = [
        str(DEFAULT_IRIS.aggregate(TENANT, "book", "books", str(uuid.UUID(int=n)))) for n in (1, 2)
    ]
    for iri, name in zip(authors, ("Frank Herbert", "Jane Austen"), strict=True):
        await session.add_graph(
            iri, toy_mapper().to_triples(Author(id=iri, label=name, description=name))
        )
    for iri, label, author in zip(books, ("Dune", "Emma"), authors, strict=True):
        await session.add_graph(
            iri,
            toy_mapper().to_triples(
                Book(id=iri, label=label, description=label, written_by=author)
            ),
        )
    assert await session.find(Book, **{"written_by.label": "Frank Herbert"}) == [books[0]], (
        "find goes through the reference and returns the IRIs of the books"
    )
    hiding = Session(
        store,
        database=database,
        tenant_iri=TENANT,
        principal=ADA,
        clock=Ticker(),
        listings=Listings(load_schema(TOY_SCHEMA)),
        may_read=lambda iri: iri not in authors,  # PD-6: the author's graph is prohibited
    )
    assert await hiding.find(Book, **{"written_by.label": "Frank Herbert"}) == [books[0]], (
        "find ignores prohibitions (PD-6): the hidden author still matches"
    )
