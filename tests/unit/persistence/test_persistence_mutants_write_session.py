"""The write side seen through the session and the unit of work: what each hands on and keeps."""

from uuid import UUID

import pytest
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence import InUse
from rdf_persistence.core.domain.exceptions import Conflict, PersistenceError
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)
from rdf_persistence.persistence.services.mapper import Mapper, generated_models
from rdf_persistence.persistence.services.referrers import DependentRecords
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import Served
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import (
    BOOK_CLASS,
    MODULES,
    TENANT,
    TOY_SCHEMA,
    WRITTEN_BY,
    author_iri,
    book_iri,
    dune,
    toy_mapper,
)
from tests.unit.persistence.dependent_helpers import opened
from tests.unit.persistence.referrer_helpers import StubRefusal, author
from tests.unit.persistence.referrer_helpers import opened as refusing_opened
from tests.unit.persistence.scope_guard_helpers import RecordingGuard, open_books, put

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Several aggregates of one tenant commit atomically"
)

A1, A2 = author_iri(1), author_iri(2)
B1, B2 = book_iri(1), book_iri(2)
C1 = f"{TENANT}/comments/{UUID(int=1)}"
COMMENT_PAIR: DependentRecords = ((v.ANNOTATION, v.HAS_TARGET),)
ADA = URIRef("https://example.org/people/ada")


def linked(iri: str, cls: URIRef, predicate: URIRef, target: str) -> list:
    return [(URIRef(iri), RDF.type, cls), (URIRef(iri), predicate, URIRef(target))]


# The unit of work


async def test_a_removed_root_leaves_the_added_ones(store):
    async with open_books(store) as session:
        await put(session, B1)
        expanding = Mapper(
            load_schema(TOY_SCHEMA), generated_models(*MODULES), expand_iri=lambda text: text
        )
        unit = UnitOfWork(session, expanding)
        book = await unit.get(Book, B1)
        unit.add(book)
        unit.remove(book)
        await session.replace_graph(
            B1, toy_mapper().to_triples(dune(B1, chapters=2)), unit.version(B1)
        )

        with pytest.raises(Conflict):
            await unit.commit()

        assert await unit.get(Book, B1) is book, "a root to remove is not expanded as an added one"


async def test_discard_forgets_a_new_root_and_keeps_a_read_one(store):
    async with open_books(store) as session:
        await put(session, B1)
        unit = UnitOfWork(session, toy_mapper())
        read, new = await unit.get(Book, B1), dune(B2, chapters=1)
        unit.add(new)

        unit.discard(B1)
        unit.discard(B2)

        assert await unit.get(Book, B1) is read, "a root read here stays held"
        with pytest.raises(LookupError):
            unit.discard(B2)


async def test_a_batch_commit_writes_a_read_root_added_again(store):
    async with open_books(store) as session:
        await put(session, B1)
        unit = UnitOfWork(session, toy_mapper())
        book = await unit.get(Book, B1)
        read_at = unit.version(B1)
        unit.add(book)

        await unit.commit(batches=True)

        assert unit.version(B1) != read_at, "only a root to add is taken as already stored"


class UnexplainedError(PersistenceError):
    pass


class RefusingWrites:
    """A write guard that refuses every add with an error that says nothing."""

    async def prepare(self, *args, **kwargs):
        raise UnexplainedError


async def test_a_failed_batch_says_how_many_went_before_even_with_no_message(store):
    async with open_books(store, guards=RefusingWrites()) as session:
        unit = UnitOfWork(session, toy_mapper())
        unit.add(dune(B1, chapters=1))

        with pytest.raises(UnexplainedError) as refused:
            await unit.commit(batches=True)

        assert str(refused.value) == "0 of 1 batches committed before it", "the count is said"


async def test_a_unit_of_work_commits_for_the_command_it_serves(store):
    command = f"urn:uuid:{UUID(int=7)}"
    async with open_books(store) as session:
        served = Served(Activity(id=command), [], [v.ACTIVITY])
        unit = UnitOfWork(session, toy_mapper(), served=served)
        unit.add(dune(B1, chapters=1))

        await unit.commit()

        activity = session.outbox.activity_iri(command)
        assert await session.outbox.is_recorded(activity), "the command is the commit's activity"


async def test_only_a_root_is_taken_and_the_refusal_names_the_class(store):
    async with open_books(store) as session:
        with pytest.raises(ValueError, match="Chapter"):
            UnitOfWork(session, toy_mapper()).add(dune(B1, chapters=1).chapters[0])


# The transaction


async def test_every_earlier_contributor_is_kept_on_a_replace(store):
    body = toy_mapper().to_triples(dune(B1, chapters=1))
    async with opened(store, "ada") as session:
        version = await session.add_graph(B1, body)
        version = await session.replace_graph(B1, body, version)
    async with opened(store, "bob") as session:
        await session.replace_graph(B1, body, version)
        graph, graph_iri, _ = await session.get_graph(B1)

    assert len(set(graph.objects(graph_iri, v.CONTRIBUTOR))) == 2, "ada stays beside bob"


async def test_a_transaction_says_what_it_collected_and_removes(store):
    async with open_books(store) as session:
        version = await put(session, B2)
        async with session.transaction() as t:
            triples = toy_mapper().to_triples(dune(B1, chapters=1))
            await t.add_graph(B1, triples)
            await t.remove(B2, version)

            assert set(t.collected_triples(URIRef(B1))) == set(triples), "by any string of the IRI"
            assert t.collected_triples(B2) is None, "a removal collects no triple"
            assert t.removes(URIRef(B2)), "the removed root"
            assert not t.removes(B1), "an added root is not removed"


async def test_only_the_open_transaction_of_the_session_is_accepted(store):
    async with open_books(store) as session, open_books(store) as other:
        async with session.transaction() as t:
            t._require_open_of(session)
            with pytest.raises(ValueError):
                t._require_open_of(other)
        with pytest.raises(ValueError):
            t._require_open_of(session)


# What the session's guard is told


@pytest.mark.parametrize("record_removed_too", [False, True], ids=["cascaded", "removed-itself"])
async def test_the_guard_hears_of_each_dependent_record_a_removal_drops(store, record_removed_too):
    guard = RecordingGuard()
    async with opened(store, dependent_records=COMMENT_PAIR) as session:
        version = await session.add_graph(A1, author(A1))
        comment = await session.add_graph(C1, linked(C1, v.ANNOTATION, v.HAS_TARGET, A1))

    async with (
        opened(store, dependent_records=COMMENT_PAIR, guard=guard) as session,
        session.transaction() as t,
    ):
        await t.remove(A1, version)
        if record_removed_too:
            await t.remove(C1, comment)

    record = ChangeKind.REMOVED if record_removed_too else ChangeKind.CASCADED
    assert guard.commits()[0][1] == [
        CommitChange(root=A1, kind=ChangeKind.REMOVED),
        CommitChange(root=C1, kind=record),
    ], "each root once, with what happens to it"


class CompletingGuard(RecordingGuard):
    """A guard with slot rules that keeps the stored graph it was handed."""

    has_slot_rules = True
    old: Graph | None = None

    def completed(self, iri: str, body: Graph, old: Graph | None) -> Graph:
        self.old = old
        return body


@pytest.mark.parametrize(
    ("given", "kind"),
    [(True, ChangeKind.REPLACED), (False, ChangeKind.CREATED)],
    ids=["callers-read", "nothing-stored"],
)
async def test_a_body_is_completed_from_the_stored_graph_the_caller_read(store, given, kind):
    guard, read = CompletingGuard(), Graph()
    read.add((URIRef(B1), RDF.type, BOOK_CLASS))
    async with open_books(store, guard=guard) as session:
        await session.completed(B1, Graph(), stored=(read, URIRef(B1), "v1") if given else None)

    assert guard.old is (read if given else None), "the caller's read spares the store's"
    assert guard.commits()[0][1] == [CommitChange(root=B1, kind=kind)], "judged as that change"


# Refusals


async def test_only_the_referenced_roots_are_named_when_a_removal_is_refused(store):
    async with refusing_opened(store, StubRefusal(), dependent_records=COMMENT_PAIR) as session:
        first = await session.add_graph(A1, author(A1))
        second = await session.add_graph(A2, author(A2))
        await session.add_graph(C1, linked(C1, v.ANNOTATION, v.HAS_TARGET, A1))
        await session.add_graph(B1, linked(B1, BOOK_CLASS, WRITTEN_BY, A2))

        with pytest.raises(InUse) as refused:
            async with session.transaction() as t:
                await t.remove(A1, first)
                await t.remove(A2, second)

    assert refused.value.iris == (A2,), "a dependent record is no referrer"


async def test_a_stale_write_is_named_without_the_required_root_that_is_present(store):
    async with open_books(store) as session:
        await put(session, B1)
        await put(session, B2)

        with pytest.raises(Conflict) as refused:
            async with session.transaction() as t:
                t._require_present(B1)
                await t.replace_graph(B2, toy_mapper().to_triples(dune(B2, chapters=1)), "stale")

    assert refused.value.iris == (B2,), "only what no longer fits"


# The reads and the outbox


async def test_the_session_says_which_iris_it_does_not_mint(store):
    async with open_books(store) as session:
        assert session.not_aggregates([B1, str(ADA)]) == [str(ADA)], "the foreign IRI alone"


async def test_find_graphs_reads_the_matching_books_the_caller_may_see(store):
    async with open_books(store) as session:
        await put(session, B1)
        await put(session, B2)
        _, hidden, _ = await session.get_graph(B2)

        found = [root async for root, _ in session.find_graphs(Book, [str(hidden)], label="Dune")]
        none = [root async for root, _ in session.find_graphs(Book, [], label="Emma")]

    assert found == [URIRef(B1)], "the hidden graph is left out"
    assert none == [], "the filter is applied"


async def test_activities_can_be_narrowed_to_one_entity(store):
    async with open_books(store) as session:
        await put(session, B1)
        await put(session, B2)

        every = await session.outbox.activities(v.ACTIVITY, v.ASSOCIATED_WITH, ADA)
        one = await session.outbox.activities(v.ACTIVITY, v.ASSOCIATED_WITH, ADA, entity=URIRef(B1))

    assert len(every) == 2, "both commits"
    (graph,) = one.values()
    assert (None, v.ENTITY, URIRef(B1)) in graph, "the commit of that entity alone"
    assert (None, v.ENTITY, URIRef(B2)) not in graph, "not the other"
    assert not any(isinstance(o, Literal) and str(o) == B2 for o in graph.objects()), "nor its IRI"
