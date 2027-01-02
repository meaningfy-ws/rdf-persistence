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
from rdf_persistence.workflow.services.workflow_states import state_iri
from tests.fixtures.library.domain.generated.books import Book
from tests.logs import attributes
from tests.toy import TITLE, dune, toy_mapper, toy_mapper_limited
from tests.unit.activity_helpers import (
    B1,
    B2,
    B3,
    BOOK,
    Hook,
    activities,
    book,
    isbn_book,
    opened,
)
from tests.unit.collaboration.collaboration_data import REVIEW, guards

REQUIREMENT = (
    "rp-aggregate-store",
    "A commit that cannot be confirmed is not reported as a store fault",
)
ONE_FAULT = pytest.mark.spec(*REQUIREMENT, "a fault at one moment")
KEEPS_FAILING = pytest.mark.spec(*REQUIREMENT, "the store keeps failing")
BATCHES = pytest.mark.spec(
    "rp-aggregate-store", "A commit has a size limit and an explicit batch mode"
)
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


# A root under a workflow added without its state is stored with the initial one (#1384).


def without_state(iri: str) -> Book:
    """A book that names no state; it has no parts, so every run builds the same triples."""
    return dune(iri, chapters=0)


def unit_of(session: Session, *books: Book, max_roots: int | None = None) -> UnitOfWork:
    work = UnitOfWork(session, toy_mapper_limited(max_roots) if max_roots else toy_mapper())
    for each in books:
        work.add(each)
    return work


@BATCHES
@pytest.mark.parametrize(
    ("fresh", "max_roots"),
    [
        pytest.param(False, None, id="same-unit-of-work"),
        pytest.param(True, None, id="fresh-run"),
        pytest.param(True, 1, id="fresh-run-in-a-later-batch"),
    ],
)
async def test_a_stored_add_without_its_state_is_skipped_when_committed_again(
    store, fresh, max_roots
):
    books = [without_state(B2), without_state(B1)]  # B1 is in the second batch of one root each
    async with opened(store, guards=guards(workflows=True)) as session:
        work = unit_of(session, *books)
        arm(store, StoreUnavailable("down"), times=2)
        with pytest.raises(CommitUnconfirmed):
            await work.commit(batches=True)
        _, _, version = await session.get_graph(B1)
        sent = len(store.sent("update"))

        again = unit_of(session, *books, max_roots=max_roots) if fresh else work
        await again.commit(batches=True)

        assert len(store.sent("update")) == sent, "nothing is written twice"
        assert (await session.get_graph(B1))[2] == version, "the first write stands"
        assert again.version(B1) == version, "the root counts as committed"


@BATCHES
async def test_a_stale_replace_beside_a_skipped_add_is_the_only_one_refused(store):
    async with opened(store, guards=guards(workflows=True)) as session:
        await unit_of(session, without_state(B1), without_state(B2)).commit()
        _, _, version = await session.get_graph(B1)
        work, other = unit_of(session, without_state(B1)), unit_of(session)
        work.add((await work.get(Book, B2)).model_copy(update={"label": NEW_TITLE}))
        other.add((await other.get(Book, B2)).model_copy(update={"label": "Children of Dune"}))
        await other.commit()

        with pytest.raises(Conflict) as refused:
            await work.commit(batches=True)

        assert refused.value.iris == (B2,), "only the stale book is named"
        assert work.version(B1) == version, "the skipped book stays committed"
        assert (await session.get_graph(B2))[2] == other.version(B2), "the other writer's book"
        work.discard(B2)
        sent = len(store.sent("update"))
        await work.commit(batches=True)
        assert len(store.sent("update")) == sent, "no change is left pending"


@BATCHES
async def test_the_rest_of_the_batch_is_written_once_beside_a_skipped_add_without_its_state(store):
    hook = Hook()
    async with opened(store, guards=guards(workflows=True), on_commit=hook) as session:
        await unit_of(session, without_state(B1), without_state(B3)).commit()
        _, _, version = await session.get_graph(B1)
        work = unit_of(session, without_state(B1), without_state(B2))
        work.remove(await work.get(Book, B3))
        sent, recorded = len(store.sent("update")), len(await activities(store))
        hook.calls.clear()

        await work.commit(batches=True)

        assert len(store.sent("update")) == sent + 1, "one request, for the rest"
        assert (await session.get_graph(B1))[2] == version, "the stored book is not rewritten"
        assert (await session.get_graph(B2))[2] == work.version(B2), "the new book is stored"
        with pytest.raises(NotFound):
            await session.get_graph(B3)
        assert len(hook.calls) == 1, "the hook takes one activity"
        activity, _ = hook.calls[0]
        assert [g.entity for g in activity.generations] == [B2], "it tells of the new book once"
        assert [i.entity for i in activity.invalidations] == [B3], "and of the removed one once"
        assert len(await activities(store)) == recorded + 1, "one activity is recorded"
        sent = len(store.sent("update"))
        await work.commit(batches=True)
        assert len(store.sent("update")) == sent, "no change is left pending"


@BATCHES
@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"workflow_status": state_iri(REVIEW, "in_review")}, id="state-moved-on"),
        pytest.param({"label": NEW_TITLE}, id="another-title"),
    ],
)
async def test_a_stored_root_under_a_workflow_that_differs_still_conflicts(store, change):
    async with opened(store, guards=guards(workflows=True)) as session:
        await unit_of(session, without_state(B1)).commit()
        reading = unit_of(session)
        changed = (await reading.get(Book, B1)).model_copy(update=change)
        async with session.transaction() as t:
            t._allow_state(B1, changed.workflow_status)  # as a transition does
            version = await t.replace_graph(
                B1, toy_mapper().to_triples(changed), reading.version(B1)
            )

        with pytest.raises(Conflict) as refused:
            await unit_of(session, without_state(B1)).commit(batches=True)

        assert refused.value.iris == (B1,), "the book is named"
        assert (await session.get_graph(B1))[2] == version, "the stored book is untouched"
