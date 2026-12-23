"""The toolkit's verbs and the bus over a checked session (enforcement-in-the-core D-6, task 2.4).

The sessions are opened for a caller with a ``CallerGuard`` on the toy tenant's fakes. A handler works
through the caller's checked session; the verbs (comment, transition, assign) and the observers write in
a ``trusted`` block, and the same session's own write, outside the block, is refused.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest

from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_discussion import PostComment
from rdf_persistence.collaboration.services.assignments import Assignments
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.messaging.services.bus_work import Work
from rdf_persistence.messaging.services.messagebus import bootstrap, command
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity, Replace
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import ADA, TENANT, ShelveBooks, book_iri, caller, dune, toy_mapper
from tests.unit.collaboration.assignees_world import (
    LIBRARIAN,
    NOBODY,
    PRINCIPAL_OF,
    READER,
    REVIEWER,
    RITA,
    AssigneesWorld,
    B,
    a_book,
    access_for,
    assignees_of,
    assigner,
    in_review,
    replace,
    write_world,
)
from tests.unit.collaboration.collaboration_data import ACCEPTED, VIEW, stored

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")

NEW, SUMMARY = book_iri(8), book_iri(9)


@pytest.fixture
async def world(tmp_path) -> tuple[AssigneesWorld, FakeStore]:
    """The book B in review, stored by the system; the roles file adds ``reviewer`` (``read``, ``annotate``)."""
    made = write_world(tmp_path)
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT, principal=Principal(id=RITA)) as system:
        await in_review(made, system)
    return made, store


@asynccontextmanager
async def checked(
    made: AssigneesWorld, store: FakeStore, who: str, *, on_commit=None
) -> AsyncIterator[tuple[Session, Collaboration]]:
    """A session opened for ``who`` under a guard, and the collaboration that writes through it."""
    principal = PRINCIPAL_OF[who]
    guard = CallerGuard(
        AccessPolicy.from_rules(made.rules), caller(principal=principal), access_for(who)
    )
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=principal),
        guard=guard,
        on_commit=on_commit,
    ) as session:
        yield session, assigner(made, session, who)


async def stored_by_system(store: FakeStore, *iris: str) -> list[str]:
    async with fake_session(store, tenant_iri=TENANT) as system:
        return await stored(system, *iris)


async def add_book(_command: Activity, work: Work) -> None:
    unit = work.unit_of_work()
    unit.add(dune(NEW, chapters=1))
    await unit.commit()


@pytest.mark.spec(
    "rp-access",
    "Access is checked below every surface",
    "a handler acting for a reader cannot create",
)
async def test_tc241_a_handler_run_for_a_reader_cannot_add_a_book(world) -> None:
    made, store = world
    bus = bootstrap(commands={Replace: add_book}, mapper=toy_mapper())
    async with checked(made, store, READER) as (_session, collaboration):
        with pytest.raises(Forbidden):
            await bus.handle(command(Replace), collaboration)

    assert await stored_by_system(store, NEW) == [], "no book is stored"


@pytest.mark.spec("rp-access", "Access is checked below every surface", "a reviewer still comments")
async def test_tc244_an_observer_writes_after_a_comment_the_caller_may_make(world) -> None:
    made, store = world

    async def summarise(_activity: Activity, work: Work) -> None:
        unit = UnitOfWork(work.session, toy_mapper())
        unit.add(dune(SUMMARY, chapters=1))
        await unit.commit()

    bus = bootstrap(observers={PostComment: [summarise]}, mapper=toy_mapper())
    async with checked(made, store, REVIEWER, on_commit=bus.publish) as (_session, collaboration):
        posted = await collaboration.comment(B, "looks fine")

    assert set(await stored_by_system(store, posted, SUMMARY)) == {posted, SUMMARY}, (
        "the comment and the summary are stored"
    )


async def _comment(collaboration: Collaboration) -> str:
    return await collaboration.comment(B, "looks fine")


async def _transition(collaboration: Collaboration) -> str:
    return await collaboration.transition(B, "accepted", if_version=await _version(collaboration))


async def _assign(collaboration: Collaboration) -> str:
    return await collaboration.assign(B, [RITA], if_version=await _version(collaboration))


async def _version(collaboration: Collaboration) -> str:
    return (await collaboration.session.get_graph(B))[2]


async def _own_create(session: Session) -> None:
    await session.add_graph(NEW, toy_mapper().to_triples(dune(NEW, chapters=1)))


async def _own_replace(session: Session) -> None:
    version = (await session.get_graph(B))[2]
    await session.replace_graph(B, toy_mapper().to_triples(dune(B, chapters=1)), version)


@pytest.mark.spec("rp-access", "Access is checked below every surface", "a reviewer still comments")
@pytest.mark.parametrize(
    ("verb", "own_write"),
    [("comment", _own_create), ("transition", _own_replace), ("assign", _own_replace)],
)
async def test_a_verb_writes_in_its_trusted_block_and_the_session_does_not(
    world, verb: str, own_write
) -> None:
    made, store = world
    verbs = {"comment": _comment, "transition": _transition, "assign": _assign}
    async with checked(made, store, REVIEWER) as (session, collaboration):
        with pytest.raises(Forbidden):
            await own_write(session)  # the reviewer may not modify: outside the block, refused

        result = await verbs[verb](collaboration)  # the verb decides on its own rule, then writes

        assert result, f"{verb} returned"
    async with fake_session(store, tenant_iri=TENANT) as system:
        status = (await system.root_values(B, [v.WORKFLOW_STATUS]))[v.WORKFLOW_STATUS]
        assignees = await assignees_of(system)
        stored_comment = await stored(system, result)
    assert {
        "comment": stored_comment == [result],
        "transition": {str(o) for o in status} == {ACCEPTED},
        "assign": assignees == {RITA},
    }[verb], f"the write of {verb} is stored"


@pytest.mark.spec(
    "rp-access",
    "Access is checked below every surface",
    "a command an observer queues runs checked",
)
async def test_a_command_an_observer_queues_runs_checked_for_the_caller(world) -> None:
    made, store = world
    ran: list[bool] = []
    in_observer: list[bool] = []

    async def comment_then_commit(_command: Activity, work: Work) -> None:
        await work.collaboration.comment(B, "looks fine")  # commits, so the observer fires

    async def observer_queues_shelve(_activity: Activity, work: Work) -> None:
        in_observer.append(work.session.guard.is_trusted)
        await work.send(command(ShelveBooks))

    async def queued_command(command_: Activity, work: Work) -> None:
        ran.append(work.session.guard.is_trusted)
        with pytest.raises(Forbidden):  # the reviewer may not modify: the queued write is refused
            await add_book(command_, work)

    bus = bootstrap(
        commands={Replace: comment_then_commit, ShelveBooks: queued_command},
        observers={PostComment: [observer_queues_shelve]},
        mapper=toy_mapper(),
    )
    async with checked(made, store, REVIEWER, on_commit=bus.publish) as (_session, collaboration):
        await bus.handle(command(Replace), collaboration)

    assert in_observer == [True], "the observer itself runs in its trusted block"
    assert ran == [False], (
        "the queued command runs after the observer's block closed, checked for the caller"
    )
    assert await stored_by_system(store, NEW) == [], "the refused write stored no book"


class SpyGuard(CallerGuard):
    """A guard that records the trusted blocks opened on it."""

    opened: list[str]

    def trusted(self, verb: str):
        self.opened = [*getattr(self, "opened", []), verb]
        return super().trusted(verb)


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_the_release_of_unreadable_assignees_opens_no_trusted_block(world) -> None:
    """A guarded session releases through its own rule and opens no block. It does not prove the kit's
    system reach: ``ServiceKit.release_assignees`` needs a built kit, which is not a unit test."""
    made, store = world
    async with fake_session(store, tenant_iri=TENANT) as system:
        await replace(system, a_book(frozenset({NOBODY})), allowing=frozenset({NOBODY}))
    guard = SpyGuard(
        AccessPolicy.from_rules(made.rules), caller(principal=ADA), access_for(LIBRARIAN)
    )
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        guard=guard,
    ) as session:
        releaser = Assignments(
            session,
            view=VIEW,
            policy=AccessPolicy.from_rules(made.rules),
            mapper=toy_mapper(),
            caller=caller(principal=ADA),
            access=access_for(LIBRARIAN),
            workflows=made.workflows,
        )
        await releaser.release_unreadable()

    async with fake_session(store, tenant_iri=TENANT) as system:
        assert await assignees_of(system) == frozenset(), "the assignee who cannot read is released"
    assert getattr(guard, "opened", []) == [], "the release opens no trusted block"
