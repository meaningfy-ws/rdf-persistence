"""The guard port on the scope: what a session asks it, and when it does not (enforcement-in-the-core D-4, DD-22, DD-23)."""

from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence import InUse
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
    ListPlan,
    LookupPlan,
    SearchHits,
    SearchPlan,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.scope_guard import GuardedCatalogue
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import (
    BOOK_CLASS,
    TENANT,
    TOY_SCHEMA,
    WRITTEN_BY,
    author_iri,
    book_iri,
    dune,
    toy_mapper,
)
from tests.unit.persistence.dependent_helpers import A1, R1, audit, opened, result
from tests.unit.persistence.referrer_helpers import StubRefusal, author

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
        lists: bool = True,
        updates_seen: Callable[[], int] = lambda: 0,
    ) -> None:
        self.unreadable = set(unreadable)
        self.hides = frozenset(hides)
        self.lists = lists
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

    def visible(self, root: str, graph: Graph) -> Graph:
        return graph

    def visible_in_listing(self, roots: Iterable[str], graph: Graph) -> Graph:
        return graph

    def refuses_predicate(self, class_iris: Iterable[str], predicate: str) -> bool:
        return False

    def refused_slot(self, predicate: str, class_iris: Iterable[str] | None = None) -> str | None:
        return None

    def protects(self, predicate: str) -> bool:
        return False

    def require_listing(self) -> None:
        self.calls.append(("require_listing",))
        if not self.lists:
            raise Forbidden("read is not permitted")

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


def open_books(store: FakeStore, **options):
    return opened(store, listings=Listings(load_schema(TOY_SCHEMA)), **options)


async def put(session: Session, iri: str) -> str:
    return await session.add_graph(iri, toy_mapper().to_triples(dune(iri, chapters=1)))


async def stored(store: FakeStore, *iris: str) -> dict[str, str]:
    """The versions of ``iris``, stored by a session with no guard (system reach)."""
    async with open_books(store) as session:
        return {iri: await put(session, iri) for iri in iris}


async def test_a_read_the_guard_refuses_reaches_no_store_query(store):  # TC-2.1-1
    guard = RecordingGuard(unreadable=[B1])
    await stored(store, B1)
    async with open_books(store, guard=guard) as session:
        queries = len(store.sent("query"))
        with pytest.raises(NotFound):
            await session.get_graph(B1)
        assert len(store.sent("query")) == queries, "the store was not asked about b1"
        assert guard.calls == [("require_read", B1)], "the guard was asked once, by IRI"


async def test_a_listing_leaves_out_the_graphs_the_guard_hides(store):  # TC-2.1-2
    await stored(store, B1, B2, B3)
    async with open_books(store, guard=RecordingGuard(hides=[str(graph_iri(B1))])) as session:
        found = await session.find(Book)
        assert sorted(found) == [B2, B3], "b1 is left out of the listing"
        assert str(graph_iri(B1)) in store.sent("query")[-1], (
            "the plan's hidden set holds graph(b1)"
        )


async def test_a_commit_tells_the_guard_each_root_and_its_kind_before_any_update(store):  # TC-2.1-3
    guard = RecordingGuard(updates_seen=lambda: len(store.sent("update")))
    versions = await stored(store, B2, B3)
    v2, v3 = versions[B2], versions[B3]
    async with open_books(store, guard=guard) as session:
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
    async with opened(store, guard=guard) as session:
        await session.remove(A1, a1)
        [(_, changes, _)] = guard.commits()
        assert {(c.root, c.kind) for c in changes} == {
            (A1, ChangeKind.REMOVED),
            (R1, ChangeKind.CASCADED),
        }, "the whole removed, its dependent part cascaded (DD-31)"
        assert ("require_read", R1) not in guard.calls, "the cascade claims a part unchecked"


async def test_a_listing_the_guard_refuses_reaches_no_store_query(store):  # L1-W3
    await stored(store, B1)
    guard = RecordingGuard(lists=False)
    async with open_books(store, guard=guard) as session:
        queries = len(store.sent("query"))
        with pytest.raises(Forbidden):
            await session.find(Book)
        with pytest.raises(Forbidden):
            await session.page(ListPlan(target=BOOK_CLASS, limit=1, offset=0))
        assert len(store.sent("query")) == queries, "the store was not asked"
        with guard.trusted("x"):
            assert await session.find(Book) == [B1], "a trusted block lists as before"


def written_by(book: str, writer: str) -> list:
    return [(URIRef(book), RDF.type, BOOK_CLASS), (URIRef(book), WRITTEN_BY, URIRef(writer))]


@pytest.mark.parametrize(
    ("named", "found"),
    [
        ([B1, B2], [B2]),  # a plan that names its IRIs gets the readable ones, no refusal
        ([B1], []),  # none readable: nothing, never the whole tenant
        (None, Forbidden),  # an enumeration by the same caller is refused
    ],
)
async def test_a_plan_naming_its_iris_is_no_listing(store, named, found):  # RISK-2
    await stored(store, B1, B2)
    guard = RecordingGuard(unreadable=[B1], lists=False)
    plan = ListPlan(target=BOOK_CLASS, limit=10, offset=0, iris=named)
    async with open_books(store, guard=guard) as session:
        if found is Forbidden:
            with pytest.raises(Forbidden):
                await session.catalogue.page(plan)
            return
        page = await session.catalogue.page(plan)
        assert sorted(str(root) for root, _ in page.items) == found, "only readable IRIs are read"


async def test_a_lookup_by_text_is_a_listing(store):  # DD-36: a LookupPlan names no IRIs
    guard = RecordingGuard(lists=False)
    plan = LookupPlan(lookup_text="b", types=[str(BOOK_CLASS)], rows=[], limit=5)
    async with open_books(store, guard=guard) as session:
        with pytest.raises(Forbidden):
            await session.catalogue.lookup(plan)


class RecordingCatalogue:
    """A ``Catalogue`` that records the plans of its ``search`` and answers nothing."""

    def __init__(self) -> None:
        self.searched: list[SearchPlan] = []

    async def search(self, plan: SearchPlan) -> SearchHits:
        self.searched.append(plan)
        return SearchHits(hit_roots=[], has_more=False)


@pytest.mark.spec(
    "rp-catalogue",
    "Search leaves out what the caller may not read",
    "a hidden book in the search",
)
@pytest.mark.parametrize(
    ("hides", "lists", "trusted", "reaches", "hidden_seen"),
    [
        ([B2], True, False, True, [str(graph_iri(B2))]),  # the guard's hidden graphs join the plan
        ([B2], True, True, True, None),  # inside a trusted block the plan passes unchanged
        ([B2], False, False, False, None),  # no right to list: refused, the inner not called
    ],
    ids=["hidden-graph-added", "trusted-unchanged", "listing-refused"],
)
async def test_a_search_is_a_listing_that_hides_what_the_guard_hides(  # TC-1.2-12
    hides, lists, trusted, reaches, hidden_seen
):
    inner = RecordingCatalogue()
    guard = RecordingGuard(hides=[str(graph_iri(b)) for b in hides], lists=lists)
    catalogue = GuardedCatalogue(inner, guard)  # type: ignore[arg-type]  # a Catalogue for search only
    plan = SearchPlan(search_words=["desert"], limit=5, offset=0)
    with guard.trusted("x") if trusted else nullcontext():
        if not reaches:
            with pytest.raises(Forbidden):
                await catalogue.search(plan)
        else:
            await catalogue.search(plan)
    assert len(inner.searched) == int(reaches), "the wrapped catalogue is called only when allowed"
    if reaches:
        assert inner.searched[0].hidden_graphs == hidden_seen, "the plan's hidden graphs"


async def test_a_guarded_removal_names_only_the_referrers_the_guard_lets_the_caller_read(
    store,
):  # L1-W4
    stub = StubRefusal(call_readable=True)
    writer = author_iri(1)
    async with open_books(store, removals=stub) as seed:
        version = await seed.add_graph(writer, author(writer))
        for iri in (B1, B2):
            await seed.add_graph(iri, written_by(iri, writer))
    async with open_books(store, removals=stub, guard=RecordingGuard(unreadable=[B1])) as session:
        with pytest.raises(InUse):
            await session.remove(writer, version)
    [(_, rows, readable, root)] = stub.asked
    assert readable is not None, "a guarded removal judges its referrers"
    assert await readable(root, rows) == {B2}, "b1, which the caller may not read, is not named"


async def test_a_removal_in_a_trusted_block_judges_no_referrer(store):  # L1-W4
    stub = StubRefusal()
    writer = author_iri(1)
    guard = RecordingGuard(unreadable=[B1])
    async with open_books(store, removals=stub) as seed:
        version = await seed.add_graph(writer, author(writer))
        await seed.add_graph(B1, written_by(B1, writer))
    async with open_books(store, removals=stub, guard=guard) as session:
        with guard.trusted("x"), pytest.raises(InUse):
            await session.remove(writer, version)
    assert stub.asked[0][2] is None, "a trusted block shows every referrer, as before"


async def test_a_commit_the_guard_refuses_writes_nothing(store):  # TC-2.1-5
    guard = RecordingGuard(refuses_commit=True)
    async with open_books(store, guard=guard) as session:
        updates = len(store.sent("update"))
        with pytest.raises(Forbidden):
            await put(session, B1)
        assert len(store.sent("update")) == updates, "the store saw no update"
        assert len(guard.commits()) == 1, "the guard was asked once"


async def test_the_reads_by_statement_and_by_iri_leave_out_what_the_guard_refuses(
    store,
):  # TC-2.1-6
    await stored(store, B1, B2)
    async with open_books(store, guard=RecordingGuard(unreadable=[B1])) as session:
        found = await session.graphs_with(RDF.type, BOOK_CLASS)
        assert sorted(found) == [B2], "b1 is left out of graphs_with"
        heads = await session.heads([B1, B2])
        assert [h.head_iri for h in heads] == [B2], "b1 is left out of heads"


async def test_inside_a_trusted_block_no_check_is_called(store):  # TC-2.1-7
    guard = RecordingGuard(unreadable=[B1], hides=[str(graph_iri(B1))], refuses_commit=True)
    async with open_books(store, guard=guard) as session:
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
