"""The ``guard`` keyword of the session openers (enforcement-in-the-core D-6, task 2.3).

The world is the sweep tests': one tenant of the toy library over the fakes. The guard is a fake of the
``ScopeGuard`` port that refuses what it is told to refuse; the policy-backed guard is 2.2's.
"""

from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence import Action
from rdf_persistence.access.domain.generated.rp_access import (
    PolicyDocument,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.schema_sessions import open_schema_session
from rdf_persistence.core.domain.exceptions import Forbidden, KeyConflict
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import CommitChange
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.fixtures.library.domain.generated.books import Book
from tests.tenancy_world import CREATOR, NOW, book, make_world
from tests.toy import (
    BOOK_CLASS,
    SETTINGS,
    TENANT,
    TOY_SCHEMA,
    book_iri,
    caller,
    graph_of,
    held,
    role,
    template,
    toy_mapper,
)
from tests.unit.activity_helpers import isbn_book

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

P1 = "https://example.org/people/p1"


class FakeGuard:
    """A ``ScopeGuard`` that refuses the reads of ``unreadable`` and the commits that touch ``unwritable``."""

    def __init__(self, *, unreadable: Sequence[str] = (), unwritable: Sequence[str] = ()) -> None:
        self.unreadable = set(unreadable)
        self.unwritable = set(unwritable)
        self.agent = None
        self._depth = 0

    def require_read(self, iri: str) -> None:
        if iri in self.unreadable:
            raise Forbidden(f"a prohibition of read hides {iri}")

    def may_read(self, iri: str) -> bool:
        return iri not in self.unreadable

    def hidden(self) -> frozenset[str]:
        return frozenset()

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
        return None

    async def require_commit(self, changes: Sequence[CommitChange]) -> None:
        if any(change.root in self.unwritable for change in changes):
            raise Forbidden("a prohibition of modify")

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


@pytest.fixture
async def world():
    made = await make_world(Iris(SETTINGS), SETTINGS)
    made.b1 = book(made, 1)
    async with made.tenancy.tenant_session(made.tenant, CREATOR) as session:
        await session.add_graph(
            made.b1,
            [
                (URIRef(made.b1), RDF.type, BOOK_CLASS),
                (URIRef(made.b1), v.WORKFLOW_ASSIGNEES, URIRef(P1)),
            ],
        )
    made.guard = FakeGuard(unreadable=[made.b1], unwritable=[made.tenant])
    return made


def reach_of(spans) -> set[object]:
    return {
        s.attributes.get("rp.access.reach") for s in spans() if "rp.access.reach" in s.attributes
    }


async def test_tc231_a_guarded_session_refuses_the_read_its_guard_refuses(world):
    async with world.tenancy.tenant_session(world.tenant, CREATOR, guard=world.guard) as session:
        with pytest.raises(Forbidden):
            await session.get_graph(world.b1)


async def test_tc232_a_session_without_a_guard_reads_and_names_its_reach_system(world, spans):
    async with world.tenancy.tenant_session(world.tenant, CREATOR) as session:
        await session.get_graph(world.b1)
        assert session.guard is None, "no guard"
    assert reach_of(spans) == {"system"}, "the span names the reach"


async def test_tc233_a_guarded_session_names_its_reach_caller_and_exposes_its_guard(world, spans):
    async with world.tenancy.tenant_session(world.tenant, CREATOR, guard=world.guard) as session:
        assert session.guard is world.guard, "the guard is the caller's"
        assert session.may_read(world.b1) is False, "the guard's read predicate"
    assert reach_of(spans) == {"caller"}, "the span names the reach"


def open_plain(world, **options):
    return open_session(
        FakeStore(),
        database="db",
        tenant_iri=world.tenant,
        principal=CREATOR,
        clock=lambda: NOW,
        **options,
    )


def open_schema(world, **options):
    return open_schema_session(
        FakeStore(),
        load_schema(TOY_SCHEMA),
        database="db",
        tenant_iri=world.tenant,
        principal=CREATOR,
        **options,
    )


def open_tenant(world, **options):
    return world.tenancy.tenant_session(world.tenant, CREATOR, **options)


@pytest.mark.parametrize("opener", [open_plain, open_schema, open_tenant])
async def test_tc234_a_guard_and_may_read_together_are_refused(world, opener):
    with pytest.raises(ValueError, match="guard"):
        async with opener(world, guard=world.guard, may_read=lambda _iri: True):
            pytest.fail("the session was opened")


async def test_tc237_a_rename_through_a_refusing_guard_leaves_the_label(world):
    record, version = await world.tenancy.records.get(world.tenant)
    with pytest.raises(Forbidden):
        await world.tenancy.rename(world.tenant, "New", version, CREATOR, guard=world.guard)
    assert (await world.tenancy.records.get(world.tenant))[0].label == record.label, (
        "label unchanged"
    )


async def test_tc238_the_assignees_reader_reads_the_root_in_one_query(world):
    async with world.tenancy.tenant_session(world.tenant, CREATOR) as session:
        before = len(world.store.sent("query"))
        assert await session.assignees(world.b1) == frozenset({P1}), "the assigned principal"
        assert len(world.store.sent("query")) - before == 1, "one store query"


async def test_tc238_the_assignees_reader_is_checked_by_the_sessions_guard(world):
    async with world.tenancy.tenant_session(world.tenant, CREATOR, guard=world.guard) as session:
        before = len(world.store.sent("query"))
        with pytest.raises(Forbidden):
            await session.assignees(world.b1)
        assert len(world.store.sent("query")) == before, "a root the guard hides is not queried"


POLICY = AccessPolicy.from_document(
    PolicyDocument(
        roles=[
            RoleDefinition(
                role="editor", level=RoleLevel.TENANT, actions=[Action.READ, Action.MODIFY]
            ),
            RoleDefinition(role="reader", level=RoleLevel.TENANT, actions=[Action.READ]),
            RoleDefinition(role="one-reader", level=RoleLevel.AGGREGATE, actions=[Action.READ]),
            RoleDefinition(role="app-editor", level=RoleLevel.SYSTEM, actions=[Action.MODIFY]),
        ]
    )
)


@pytest.mark.parametrize(("roles", "refused"), [(("app-editor",), False), ((), True)])
async def test_tc235_an_application_guard_lets_the_application_editor_write_only(
    world, roles, refused
):
    guard = CallerGuard.application(POLICY, caller(*roles))
    await world.tenancy.ensure_application_database()
    iri = str(world.iris.mint_aggregate(str(world.iris.application), "Template", "templates"))

    async def add() -> None:
        async with world.tenancy.application_session(CREATOR, guard=guard) as session:
            work = UnitOfWork(session, toy_mapper())
            work.add(template(iri))
            await work.commit()

    if refused:
        with pytest.raises(Forbidden):
            await add()
    else:
        await add()


@pytest.mark.parametrize(
    ("grant", "listed"),
    [
        (role("editor"), True),  # a grant on the tenant lists it
        (
            role("one-reader", graph_of(book_iri(1))),
            False,
        ),  # a grant on one aggregate does not (L1-W3)
    ],
)
async def test_a_guarded_listing_is_the_tenants_readers_only(grant, listed):
    store = FakeStore()
    await store.create_dataset("db")
    first = book_iri(1)

    def opened(**options):
        return open_session(
            store,
            database="db",
            tenant_iri=TENANT,
            principal=CREATOR,
            clock=lambda: NOW,
            listings=Listings(load_schema(TOY_SCHEMA)),
            **options,
        )

    async with opened() as system:
        await system.add_graph(first, isbn_book(first, "1"))
    guard = CallerGuard(POLICY, caller(), held(grant))
    async with opened(guard=guard) as session:
        if listed:
            assert await session.find(Book) == [first], "the tenant's reader lists the tenant"
            return
        with pytest.raises(Forbidden) as refused:
            await session.find(Book)
        assert str(refused.value) == "read is not permitted", "the refusal names nothing"
        assert (await session.get_graph(first))[1], "the one aggregate is still read by IRI"


@pytest.mark.parametrize("name", ["editor", "reader"])
async def test_tc236_a_schema_session_under_a_guard_checks_the_caller_then_the_schema(name):
    store = FakeStore()
    await store.create_dataset("db")
    guard = CallerGuard(POLICY, caller(), held(role(name)))
    first, second = book_iri(1), book_iri(2)
    async with open_schema_session(
        store,
        load_schema(TOY_SCHEMA),
        database="db",
        tenant_iri=TENANT,
        principal=CREATOR,
        guard=guard,
    ) as session:
        if name == "reader":
            with pytest.raises(Forbidden):
                await session.add_graph(first, isbn_book(first, "1"))
            return
        await session.add_graph(first, isbn_book(first, "1"))
        with pytest.raises(KeyConflict):
            await session.add_graph(second, isbn_book(second, "1"))
