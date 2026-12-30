"""A commit whose confirming read meets a store fault is read once more, then named unconfirmed
(confirm-stored-write D-1; the rows are those of its error matrix).

Every fault is armed when the update request is answered, so it reaches only the reads after it.
"""

from collections.abc import Awaitable, Callable
from functools import partial

import pytest
from rdflib import RDF, Literal, URIRef

from rdf_persistence.core.domain.exceptions import (
    CommitUnconfirmed,
    Conflict,
    DatabaseGone,
    NotFound,
    PersistenceError,
    StoreUnavailable,
)
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.testkit import FakeStore
from tests.logs import attributes
from tests.toy import TITLE, dune, toy_mapper
from tests.unit.activity_helpers import B1, BOOK, Hook, book, isbn_book, opened

REQUIREMENT = (
    "rp-aggregate-store",
    "A commit that cannot be confirmed is not reported as a store fault",
)
ONE_FAULT = pytest.mark.spec(*REQUIREMENT, "a fault at one moment")
KEEPS_FAILING = pytest.mark.spec(*REQUIREMENT, "the store keeps failing")
REFUSED = pytest.mark.spec(*REQUIREMENT, "a refused commit with a fault at one moment")

CHANGES = ["add", "replace", "remove"]
NEW_TITLE = "Dune Messiah"
# a statement a read finds once the write is stored; a removed book is not found at all
WRITTEN = {
    "add": (URIRef(B1), RDF.type, BOOK),
    "replace": (URIRef(B1), TITLE, Literal(NEW_TITLE)),
}


def arm(store: FakeStore, error: PersistenceError, **aim: int) -> list[int]:
    """Fail reads after the next update request; the list gets the number of reads sent by then."""
    sent: list[int] = []

    async def fail() -> None:
        store.after_update = None
        sent.append(len(store.sent("query")))
        store.on("query", error, **aim)

    store.after_update = fail
    return sent


async def prepared(store: FakeStore, session: Session, change: str) -> Callable[[], Awaitable]:
    """The write of ``change``, its book stored by another session and read by ``session`` if it needs one."""
    if change == "add":
        return partial(session.add_graph, B1, book(B1))
    async with opened(store) as other:
        await other.add_graph(B1, book(B1))
    _, _, version = await session.get_graph(B1)
    if change == "replace":
        return partial(session.replace_graph, B1, isbn_book(B1, title=NEW_TITLE), version)
    return partial(session.remove, B1, version)


async def is_stored(session: Session, change: str) -> bool:
    try:
        graph, _, _ = await session.get_graph(B1)
    except NotFound:
        return change == "remove"
    return change != "remove" and WRITTEN[change] in graph


@ONE_FAULT
@pytest.mark.parametrize("change", CHANGES)
async def test_one_failed_read_still_commits(store, change):
    hook = Hook()
    async with opened(store, on_commit=hook) as session:
        write = await prepared(store, session, change)
        arm(store, StoreUnavailable("down"), times=1)

        await write()

        assert await is_stored(session, change), "the write is stored"
        assert len(hook.calls) == 1, "the hook takes the activity once"


@KEEPS_FAILING
@pytest.mark.parametrize("change", CHANGES)
async def test_two_failed_reads_are_named_unconfirmed(store, caplog, change):
    hook = Hook()
    async with opened(store, on_commit=hook) as session:
        write = await prepared(store, session, change)
        pending = len(await session.outbox.pending_activities())
        arm(store, StoreUnavailable("down"), times=2)

        with pytest.raises(CommitUnconfirmed) as raised:
            await write()

        assert isinstance(raised.value.__cause__, StoreUnavailable), "raised from the store fault"
        assert await is_stored(session, change), "the write is stored all the same"
        assert hook.calls == [], "the hook takes nothing"
        assert len(await session.outbox.pending_activities()) == pending + 1, (
            "the activity waits for the relay"
        )
    steps = [attributes(record).get("rp.step") for record in caplog.records]
    assert steps.count("commit-unconfirmed") == 1, "the log says so once"


@REFUSED
@pytest.mark.parametrize(
    ("after", "reads"),
    [
        pytest.param(0, 1, id="the first read fails"),
        # the two asks of the first reading pass, the diagnosis fails
        pytest.param(2, 3, id="the diagnosis fails"),
    ],
)
async def test_a_refused_commit_still_conflicts(store, after, reads):
    hook = Hook()
    async with opened(store, on_commit=hook) as session, opened(store) as other:
        write = await prepared(store, session, "replace")
        _, _, current = await other.get_graph(B1)
        await other.replace_graph(B1, isbn_book(B1, title="Children of Dune"), current)
        sent = arm(store, StoreUnavailable("down"), times=1, after=after)

        with pytest.raises(Conflict) as refused:
            await write()

        assert len(store.sent("query")) - sent[0] > reads, "it was read a second time"
        assert refused.value.iris == (B1,), "the book is named"
        graph, _, _ = await session.get_graph(B1)
        assert (URIRef(B1), TITLE, Literal("Children of Dune")) in graph, "the other writer's book"
        assert hook.calls == [], "the hook takes nothing"


@pytest.mark.spec(*REQUIREMENT)
async def test_another_error_is_not_read_again(store):
    async with opened(store) as session:
        sent = arm(store, DatabaseGone("x"), times=1)

        with pytest.raises(DatabaseGone):
            await session.add_graph(B1, book(B1))

        assert len(store.sent("query")) - sent[0] == 1, "one read, no second"


@KEEPS_FAILING
async def test_an_unconfirmed_batch_counts_what_went_before(store):
    hook = Hook()
    async with opened(store, on_commit=hook) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(dune(B1))
        arm(store, StoreUnavailable("down"), times=2)

        with pytest.raises(CommitUnconfirmed) as raised:
            await work.commit(batches=True)

        assert str(raised.value).endswith("0 of 1 batches committed before it")
        assert hook.calls == [], "the hook takes nothing"
