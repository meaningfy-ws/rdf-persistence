"""The ``guard`` keyword of the session openers (enforcement-in-the-core D-6, task 2.3).

The world is the sweep tests': one tenant of the toy library over the fakes. The guard is a fake of the
``ScopeGuard`` port that refuses what it is told to refuse; the policy-backed guard is 2.2's.
"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.collaboration.services.schema_sessions import open_schema_session
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import CommitChange
from rdf_persistence.persistence.services.session import open_session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.tenancy.services.assignee_reader import assignees_of
from rdf_persistence.testkit import FakeStore
from tests.tenancy_world import CREATOR, NOW, book, make_world
from tests.toy import BOOK_CLASS, SETTINGS, TOY_SCHEMA

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

P1 = "https://example.org/people/p1"


class FakeGuard:
    """A ``ScopeGuard`` that refuses the reads of ``unreadable`` and the commits that touch ``unwritable``."""

    def __init__(self, *, unreadable: Sequence[str] = (), unwritable: Sequence[str] = ()) -> None:
        self.unreadable = set(unreadable)
        self.unwritable = set(unwritable)
        self._depth = 0

    def require_read(self, iri: str) -> None:
        if iri in self.unreadable:
            raise Forbidden(f"a prohibition of read hides {iri}")

    def may_read(self, iri: str) -> bool:
        return iri not in self.unreadable

    def hidden(self) -> frozenset[str]:
        return frozenset()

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
    record, version = await world.tenancy.get(world.tenant)
    with pytest.raises(Forbidden):
        await world.tenancy.rename(world.tenant, "New", version, CREATOR, guard=world.guard)
    assert (await world.tenancy.get(world.tenant))[0].label == record.label, "label unchanged"


@pytest.mark.parametrize("guard", [None, "refusing"])
async def test_tc238_the_assignees_reader_reads_the_root_in_one_query(world, guard):
    async with world.tenancy.tenant_session(
        world.tenant, CREATOR, guard=world.guard if guard else None
    ) as session:
        read = assignees_of(session)
        before = len(world.store.sent("query"))
        assert await read(world.b1) == frozenset({P1}), "the assigned principal"
        assert len(world.store.sent("query")) - before == 1, "one store query"
