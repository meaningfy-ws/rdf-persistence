"""The guard port on the scope: what a session asks it, and when it does not (enforcement-in-the-core D-4, DD-22, DD-23)."""

import dataclasses
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from rdflib import RDF

from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.loaded_graphs import LoadedGraphs
from rdf_persistence.persistence.services.outbox import Outbox
from rdf_persistence.persistence.services.scope_guard import GuardedCatalogue
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import BOOK_CLASS, TENANT, TOY_SCHEMA, book_iri, dune, toy_mapper
from tests.unit.persistence.dependent_helpers import A1, R1, audit, opened, result

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

B1, B2, B3, B4 = (book_iri(n) for n in range(1, 5))
NOW = datetime(2026, 11, 28, tzinfo=UTC)


class RecordingGuard:
    """A ``ScopeGuard`` that records what it is asked, answers from fixed sets and calls no store (RISK-4)."""

    def __init__(
        self,
        *,
        unreadable: Sequence[str] = (),
        hides: Sequence[str] = (),
        refuses_commit: bool = False,
        updates_seen: Callable[[], int] = lambda: 0,
    ) -> None:
        self.unreadable = set(unreadable)
        self.hides = frozenset(hides)
        self.refuses_commit = refuses_commit
        self.updates_seen = updates_seen
        self.calls: list[tuple] = []
        self._depth = 0

    def require_read(self, iri: str) -> None:
        self.calls.append(("require_read", iri))
        if iri in self.unreadable:
            raise NotFound(f"no aggregate {iri}")

    def may_read(self, iri: str) -> bool:
        self.calls.append(("may_read", iri))
        return iri not in self.unreadable

    def hidden(self) -> frozenset[str]:
        self.calls.append(("hidden",))
        return self.hides

    async def require_commit(self, changes: Sequence[CommitChange]) -> None:
        self.calls.append(("require_commit", list(changes), self.updates_seen()))
        if self.refuses_commit:
            raise Forbidden("the commit is refused")

    @contextmanager
    def trusted(self, verb: str) -> Iterator[None]:
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1

    @property
    def is_trusted(self) -> bool:
        return self._depth > 0

    def commits(self) -> list[tuple]:
        return [c for c in self.calls if c[0] == "require_commit"]


def guarded(session: Session, guard: RecordingGuard) -> Session:
    """``session`` with ``guard`` on its scope, as ``SessionScope.of`` would build it.

    The session takes no ``guard`` keyword until task 2.3, so the parts built on the scope are rebuilt
    over the guarded one; this is the one place to drop then.
    """
    listings = session._reads._listings
    scope = dataclasses.replace(
        session._scope,
        guard=guard,
        may_read=guard.may_read,
        catalogue=GuardedCatalogue(session._scope.catalogue, guard),
    )
    session._scope = scope
    session._reads = AggregateReads(scope, session._rules, listings)
    session._outbox = Outbox(scope)
    session._loaded = LoadedGraphs(scope, session._reads)
    return session


def open_books(store: FakeStore):
    return opened(store, listings=Listings(load_schema(TOY_SCHEMA)))


async def put(session: Session, iri: str) -> str:
    return await session.add_graph(iri, toy_mapper().to_triples(dune(iri, chapters=1)))


async def test_a_read_the_guard_refuses_reaches_no_store_query(store):  # TC-2.1-1
    guard = RecordingGuard(unreadable=[B1])
    async with open_books(store) as session:
        await put(session, B1)
        guarded(session, guard)
        queries = len(store.sent("query"))
        with pytest.raises(NotFound):
            await session.get_graph(B1)
        assert len(store.sent("query")) == queries, "the store was not asked about b1"
        assert guard.calls == [("require_read", B1)], "the guard was asked once, by IRI"


async def test_a_listing_leaves_out_the_graphs_the_guard_hides(store):  # TC-2.1-2
    async with open_books(store) as session:
        for iri in (B1, B2, B3):
            await put(session, iri)
        guarded(session, RecordingGuard(hides=[str(graph_iri(B1))]))
        found = await session.find(Book)
        assert sorted(found) == [B2, B3], "b1 is left out of the listing"
        assert str(graph_iri(B1)) in store.sent("query")[-1], (
            "the plan's hidden set holds graph(b1)"
        )


async def test_a_commit_tells_the_guard_each_root_and_its_kind_before_any_update(store):  # TC-2.1-3
    guard = RecordingGuard(updates_seen=lambda: len(store.sent("update")))
    async with open_books(store) as session:
        await put(session, B2)
        v3 = await put(session, B3)
        v2 = (await session.get_graph(B2))[2]
        guarded(session, guard)
        updates = len(store.sent("update"))
        async with session.transaction() as transaction:
            await transaction.add_graph(B4, toy_mapper().to_triples(dune(B4, chapters=1)))
            await transaction.replace_graph(B2, toy_mapper().to_triples(dune(B2)), v2)
            await transaction.remove(B3, v3)
        [(_, changes, seen)] = guard.commits()
        assert [(c.root, c.kind) for c in changes] == [
            (B4, ChangeKind.CREATED),
            (B2, ChangeKind.REPLACED),
            (B3, ChangeKind.REMOVED),
        ], "one change per root, in the order of the transaction"
        assert seen == updates, "no update request was sent before the guard was asked"


async def test_a_removal_tells_the_guard_every_part_it_cascades_to(store):  # TC-2.1-4
    guard = RecordingGuard()
    async with opened(store) as session:
        a1 = await session.add_graph(A1, audit(A1))
        await session.add_graph(R1, result(R1, A1))
        guarded(session, guard)
        await session.remove(A1, a1)
        [(_, changes, _)] = guard.commits()
        assert {(c.root, c.kind) for c in changes} == {
            (A1, ChangeKind.REMOVED),
            (R1, ChangeKind.REMOVED),
        }, "the whole and its dependent part, both removed"
        assert ("require_read", R1) in guard.calls, "the part was claimed through the scope (DD-22)"


async def test_a_commit_the_guard_refuses_writes_nothing(store):  # TC-2.1-5
    guard = RecordingGuard(refuses_commit=True)
    async with open_books(store) as session:
        guarded(session, guard)
        updates = len(store.sent("update"))
        with pytest.raises(Forbidden):
            await put(session, B1)
        assert len(store.sent("update")) == updates, "the store saw no update"
        assert len(guard.commits()) == 1, "the guard was asked once"


async def test_the_reads_by_statement_and_by_iri_leave_out_what_the_guard_refuses(
    store,
):  # TC-2.1-6
    async with open_books(store) as session:
        for iri in (B1, B2):
            await put(session, iri)
        guarded(session, RecordingGuard(unreadable=[B1]))
        found = await session.graphs_with(RDF.type, BOOK_CLASS)
        assert sorted(found) == [B2], "b1 is left out of graphs_with"
        heads = await session.heads([B1, B2])
        assert [h.head_iri for h in heads] == [B2], "b1 is left out of heads"


async def test_inside_a_trusted_block_no_check_is_called(store):  # TC-2.1-7
    guard = RecordingGuard(unreadable=[B1], hides=[str(graph_iri(B1))], refuses_commit=True)
    async with open_books(store) as session:
        guarded(session, guard)
        with guard.trusted("x"):
            await put(session, B1)
            await session.get_graph(B1)
            found = await session.graphs_with(RDF.type, BOOK_CLASS)
            listed = await session.find(Book)
        assert sorted(found) == [B1], "the trusted block reads what the guard would hide"
        assert listed == [B1], "and lists it"
        assert not [c for c in guard.calls if c[0] != "hidden"], f"the checks called: {guard.calls}"
        assert not guard.commits(), "no commit was asked"


@pytest.mark.parametrize(
    ("with_guard", "with_predicate", "raises"),
    [(True, False, False), (False, True, False), (True, True, True)],
)
def test_the_guard_is_the_one_source_of_the_read_predicate(
    with_guard, with_predicate, raises
):  # TC-2.1-8
    guard = RecordingGuard()

    def build() -> SessionScope:
        return SessionScope.of(
            FakeStore(),
            database="db",
            tenant_iri=TENANT,
            principal=Principal(id="https://example.org/people/ada"),
            clock=lambda: NOW,
            iris=DEFAULT_IRIS,
            may_read=(lambda iri: True) if with_predicate else None,
            catalogue=None,
            guard=guard if with_guard else None,
        )

    if raises:
        with pytest.raises(ValueError, match="guard"):
            build()
        return
    scope = build()
    if with_guard:
        assert scope.may_read == guard.may_read, "the guard supplies the predicate"
    else:
        assert scope.may_read is not None, "a lone predicate stays"
