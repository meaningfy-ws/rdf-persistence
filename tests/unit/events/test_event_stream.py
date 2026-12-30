"""The stream of one follower: filter, access re-read, resume, keep-alive, end (aggregate-events 3.1; PD-11, PD-12)."""

import asyncio
import itertools
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from rdflib import Graph

from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.events.services.event_hub import EventHub
from rdf_persistence.events.services.event_stream import KEEP_ALIVE, RESET, Shown, event_stream
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity, Generation
from rdf_persistence.provenance.services.visible_part import visible_part

pytestmark = pytest.mark.spec("rp-events", "Server-sent events respect access")

TENANT = "https://lib.example/tenant/t"
DUNE = "https://lib.example/book/dune"
EMMA = "https://lib.example/book/emma"
AT = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
WEEK = timedelta(days=7)
TIMEOUT = 2.0


def activity(n: int, entity: str = DUNE) -> Activity:
    iri = f"urn:uuid:00000000-0000-4000-8000-{n:012d}"
    part = Generation(activity=iri, at_time=AT, entity=entity, entity_version=f"{entity}#{n}")
    return Activity(id=iri, generations=[part])


def all_readable(_: str) -> bool:
    return True


def all_but(*hidden: str) -> Callable[[str], bool]:
    return lambda iri: iri not in hidden


class Clock:
    def __init__(self) -> None:
        self.now = AT

    def __call__(self) -> datetime:
        return self.now


class Refreshes:
    """The access re-reader: counts its calls; answers what ``answer`` says, or raises it."""

    def __init__(self, answer: Callable[[str], bool] | Exception = all_readable) -> None:
        self.answer = answer
        self.calls = 0

    async def __call__(self) -> Shown:
        self.calls += 1
        if isinstance(self.answer, Exception):
            raise self.answer
        return showing(self.answer)


class FakeSession:
    """A session that knows what ``relayed_since`` answers, and may offer to the hub while it reads."""

    def __init__(self, found: list[Activity] | None, during: Callable[[], None] = lambda: None):
        self.found, self.during, self.asked = found, during, []
        self.outbox = self

    async def relayed_since(self, iri, window, now):
        self.asked.append((iri, window, now))
        self.during()
        return None if self.found is None else [(a.id, Graph()) for a in self.found]


def opener(session: FakeSession):
    @asynccontextmanager
    async def open_session() -> AsyncIterator[FakeSession]:
        yield session

    return open_session


def decoding(*known: Activity) -> Callable[[str, Graph], Activity]:
    by_iri = {a.id: a for a in known}
    return lambda iri, _graph: by_iri[iri]


def showing(may_read: Callable[[str], bool]) -> Shown:
    async def shown(offered: Activity) -> Activity | None:
        return visible_part(offered, may_read)

    return shown


def streaming(hub: EventHub, may_read: Callable[[str], bool] = all_readable, **given):
    wiring = {
        "shown": showing(may_read),
        "refresh": Refreshes(),
        "open_session": opener(FakeSession([])),
        "decode": decoding(),
        "last_event_id": None,
        "window": WEEK,
        "access_ttl": timedelta(seconds=1),
        "keep_alive": 30.0,
        "max_lifetime": timedelta(hours=1),
        "clock": Clock(),
    }
    return event_stream(hub, TENANT, **{**wiring, **given})


async def next_of(stream) -> object:
    return await asyncio.wait_for(anext(stream), TIMEOUT)


async def until_subscribed(hub: EventHub) -> None:
    while not hub.followers(TENANT):
        await asyncio.sleep(0)


async def first_of(stream, hub: EventHub) -> asyncio.Task:
    """Start waiting for the stream's next item, once it is subscribed."""
    task = asyncio.ensure_future(next_of(stream))
    await until_subscribed(hub)
    return task


async def test_a_live_activity_is_sent_with_the_parts_the_caller_may_read():  # TC-34
    hub = EventHub()
    stream = streaming(hub, may_read=all_but(EMMA))
    waiting = await first_of(stream, hub)
    both = activity(1).model_copy(
        update={"generations": activity(1).generations + activity(2, EMMA).generations}
    )
    hub.offer(TENANT, both)
    sent = await waiting
    assert isinstance(sent, Activity), "the live activity is sent as an activity"
    assert [g.entity for g in sent.generations] == [DUNE], "one generation, the hidden one gone"
    await stream.aclose()


@pytest.mark.spec("rp-events", "Server-sent events respect access", "a hidden aggregate")
async def test_an_activity_with_no_visible_part_is_not_sent():  # TC-33
    hub = EventHub()
    stream = streaming(hub, may_read=all_but(DUNE))
    waiting = await first_of(stream, hub)
    hub.offer(TENANT, activity(1, DUNE))
    hub.offer(TENANT, activity(2, EMMA))
    sent = await waiting
    assert isinstance(sent, Activity), "the other book's only"
    assert sent.id == activity(2).id, "the other book's only"
    await stream.aclose()


async def test_the_events_of_another_tenant_are_not_heard():  # TC-40
    hub = EventHub()
    stream = streaming(hub, keep_alive=0.01)
    waiting = await first_of(stream, hub)
    hub.offer("https://lib.example/tenant/other", activity(1))
    assert await waiting == KEEP_ALIVE, "nothing but a keep-alive"
    await stream.aclose()


async def test_access_is_re_read_when_the_last_read_is_older_than_the_ttl_and_not_before():
    hub, clock, refresh = EventHub(), Clock(), Refreshes()
    stream = streaming(hub, clock=clock, refresh=refresh)
    waiting = await first_of(stream, hub)
    hub.offer(TENANT, activity(1))
    await waiting
    assert refresh.calls == 0, "fresh at connect"
    clock.now += timedelta(seconds=1)
    hub.offer(TENANT, activity(2))
    await next_of(stream)
    assert refresh.calls == 1, "a second later: re-read"
    hub.offer(TENANT, activity(3))
    await next_of(stream)
    assert refresh.calls == 1, "and fresh again"
    await stream.aclose()


async def test_what_the_caller_may_read_follows_the_latest_read_of_the_access():
    hub, clock = EventHub(), Clock()
    refresh = Refreshes(all_but(DUNE))  # a Prohibition arrived
    stream = streaming(hub, clock=clock, refresh=refresh)
    waiting = await first_of(stream, hub)
    clock.now += timedelta(seconds=2)
    hub.offer(TENANT, activity(1, DUNE))
    hub.offer(TENANT, activity(2, EMMA))
    sent = await waiting
    assert isinstance(sent, Activity), "the live activity is sent as an activity"
    assert sent.id == activity(2).id, "the activity sent is the latest one"
    await stream.aclose()


@pytest.mark.parametrize("error", [Forbidden("no"), NotFound("gone")])
async def test_a_failed_re_read_before_an_event_ends_the_stream(error):  # TC-35
    hub, clock = EventHub(), Clock()
    stream = streaming(hub, clock=clock, refresh=Refreshes(error))
    waiting = await first_of(stream, hub)
    clock.now += timedelta(seconds=2)
    hub.offer(TENANT, activity(1))
    with pytest.raises(StopAsyncIteration):
        await waiting


async def test_a_failed_re_read_before_a_keep_alive_ends_the_stream():  # TC-35
    hub, clock = EventHub(), Clock()
    stream = streaming(hub, clock=clock, refresh=Refreshes(Forbidden("no")), keep_alive=0.01)
    waiting = await first_of(stream, hub)
    clock.now += timedelta(seconds=2)
    with pytest.raises(StopAsyncIteration):
        await waiting


async def test_a_re_read_that_fails_otherwise_is_not_swallowed():
    hub, clock = EventHub(), Clock()
    stream = streaming(hub, clock=clock, refresh=Refreshes(OSError("store down")))
    waiting = await first_of(stream, hub)
    clock.now += timedelta(seconds=2)
    hub.offer(TENANT, activity(1))
    with pytest.raises(OSError):
        await waiting


@pytest.mark.spec("rp-events")
async def test_an_idle_stream_sends_a_keep_alive():
    hub = EventHub()
    stream = streaming(hub, keep_alive=0.01)
    assert await next_of(stream) == KEEP_ALIVE, "an idle stream sends a keep-alive"
    await stream.aclose()


@pytest.mark.spec("rp-events")
async def test_a_full_queue_ends_the_stream():  # TC-36 (the hub's own test shows another subscriber keeps all)
    hub = EventHub(events=EventSettings(hub_queue_size=2))
    stream = streaming(hub)
    waiting = await first_of(stream, hub)
    for n in (1, 2, 3):  # three in a row: the reader has not run
        hub.offer(TENANT, activity(n))

    with pytest.raises(StopAsyncIteration):  # it ends by itself, not at the keep-alive
        await waiting
    got = [item async for item in stream]
    assert got == [], "none of what it missed is sent, so its last id precedes all of it (D-14)"


@pytest.mark.spec("rp-events")
async def test_a_stream_ends_after_its_lifetime_at_the_next_wake():  # D-20
    hub = EventHub()
    clock = Clock()
    stream = streaming(hub, max_lifetime=timedelta(minutes=5), keep_alive=0.01, clock=clock)
    assert await next_of(stream) == KEEP_ALIVE, (
        "a stream past its lifetime still sends a keep-alive first"
    )
    clock.now += timedelta(minutes=5)
    assert [item async for item in stream] == [], (
        "the stream ends at the next wake after its lifetime"
    )


@pytest.mark.spec("rp-events")
async def test_an_activity_after_the_lifetime_is_not_sent():  # D-20
    hub = EventHub()
    clock = Clock()
    stream = streaming(hub, max_lifetime=timedelta(minutes=5), clock=clock)
    waiting = await first_of(stream, hub)
    clock.now += timedelta(minutes=6)
    hub.offer(TENANT, activity(1))
    with pytest.raises(StopAsyncIteration):
        await waiting


@pytest.mark.spec("rp-events")
async def test_an_id_that_is_not_an_activity_id_sends_a_reset_and_opens_no_session():  # D-21
    hub = EventHub()
    session = FakeSession([])
    stream = streaming(hub, open_session=opener(session), last_event_id="a b", keep_alive=0.01)
    assert await next_of(stream) == RESET, "an id that is not an activity id sends a reset"
    assert session.asked == [], "no session is opened for an id that is not an activity id"
    await stream.aclose()


@pytest.mark.spec("rp-events")
async def test_the_stream_without_a_last_event_id_opens_no_session():
    hub = EventHub()
    session = FakeSession([])
    stream = streaming(hub, open_session=opener(session), keep_alive=0.01)
    await next_of(stream)
    assert session.asked == [], "no session is opened without a last event id"
    await stream.aclose()


@pytest.mark.spec("rp-events", "Server-sent events respect access", "resuming a stream")
async def test_a_resume_sends_what_was_relayed_since_then_the_live_events_none_twice():  # TC-37
    hub, clock = EventHub(), Clock()
    a2, a3, a4 = activity(2), activity(3), activity(4)
    # the relay offers a3 while the stream reads (it is in the buffer too), and a4 right after
    session = FakeSession([a2, a3], during=lambda: hub.offer(TENANT, a3))
    stream = streaming(
        hub,
        open_session=opener(session),
        decode=decoding(a2, a3, a4),
        last_event_id=activity(1).id,
        clock=clock,
    )
    assert (await next_of(stream)).id == a2.id, (
        "the resume sends the first activity relayed since then"
    )
    assert (await next_of(stream)).id == a3.id, (
        "the resume sends the next activity relayed since then"
    )
    hub.offer(TENANT, a4)
    assert (await next_of(stream)).id == a4.id, "a3 is not repeated from the buffer"
    assert session.asked == [(activity(1).id, WEEK, AT)], (
        "the resume asks the session for what was relayed since the id"
    )
    await stream.aclose()


async def test_an_activity_relayed_during_the_read_but_not_found_by_it_is_sent_once():  # TC-37a
    hub = EventHub()
    a0 = activity(0)
    session = FakeSession([], during=lambda: hub.offer(TENANT, a0))
    stream = streaming(hub, open_session=opener(session), last_event_id=activity(9).id)
    assert (await next_of(stream)).id == a0.id, "the activity found by the read is sent"
    await stream.aclose()


async def test_a_resume_filters_what_it_sends_and_does_not_send_it_live_either():  # TC-37b
    hub = EventHub()
    a2, a3 = activity(2, DUNE), activity(3, EMMA)
    session = FakeSession([a2, a3], during=lambda: hub.offer(TENANT, a2))
    stream = streaming(
        hub,
        may_read=all_but(DUNE),
        open_session=opener(session),
        decode=decoding(a2, a3),
        last_event_id=activity(9).id,
    )
    assert (await next_of(stream)).id == a3.id, "a2 is about a book the caller may not read"
    await stream.aclose()


@pytest.mark.spec("rp-events")
async def test_a_resume_ends_at_the_lifetime_and_the_next_one_misses_nothing():  # D-20
    hub, clock = EventHub(), Clock()
    missed = [activity(n) for n in range(2, 6)]

    def resuming(found: list[Activity], last: str):
        return streaming(
            hub,
            open_session=opener(FakeSession(found)),
            decode=decoding(*missed),
            last_event_id=last,
            max_lifetime=timedelta(minutes=5),
            clock=clock,
        )

    stream = resuming(missed, activity(1).id)
    got = [(await next_of(stream)).id, (await next_of(stream)).id]
    clock.now += timedelta(minutes=5)
    with pytest.raises(StopAsyncIteration):  # it ends by itself, not at the keep-alive
        await next_of(stream)

    again = resuming(missed[2:], got[-1])
    got += [(await next_of(again)).id, (await next_of(again)).id]
    assert got == [a.id for a in missed], "each missed activity once, over the two streams"
    await again.aclose()


@pytest.mark.spec("rp-events")
@pytest.mark.parametrize(
    ("read_takes", "each_takes"),
    [(timedelta(0), timedelta(minutes=2)), (timedelta(minutes=5), timedelta(0))],
    ids=["hidden-ones-take-the-lifetime", "the-read-takes-the-lifetime"],
)
async def test_reconnects_reach_the_last_visible_activity_however_slow_the_history(
    read_takes: timedelta, each_takes: timedelta
):  # D-20
    clock = Clock()
    hidden = [activity(n, DUNE) for n in range(2, 6)]
    visible = [activity(n, EMMA) for n in range(6, 9)]
    missed = hidden + visible
    known = decoding(*missed)

    def takes(duration: timedelta) -> None:
        clock.now += duration

    def decode(iri: str, graph: Graph) -> Activity:
        takes(each_takes)
        return known(iri, graph)

    got: list[str] = []
    for _ in visible:  # each connection sends one at least, so this many are enough
        last = got[-1] if got else activity(1).id
        after = [a for a in missed if a.id > last]
        stream = streaming(
            EventHub(),
            may_read=all_but(DUNE),
            refresh=Refreshes(all_but(DUNE)),
            open_session=opener(FakeSession(after, during=lambda: takes(read_takes))),
            decode=decode,
            last_event_id=last,
            max_lifetime=timedelta(minutes=5),
            clock=clock,
        )
        while len(got) < len(visible):
            try:
                got.append((await next_of(stream)).id)
            except StopAsyncIteration:
                break
        await stream.aclose()
    assert got == [a.id for a in visible], "every visible activity once, over the reconnects"


@pytest.mark.spec("rp-events")
async def test_a_resume_that_ended_at_the_lifetime_stays_ended_when_the_clock_steps_back():  # D-20
    hub, readings = EventHub(), []
    missed = [activity(2), activity(3)]
    stream = streaming(
        hub,
        open_session=opener(FakeSession(missed)),
        decode=decoding(*missed),
        last_event_id=activity(1).id,
        max_lifetime=timedelta(minutes=5),
        clock=lambda: readings.pop() if readings else AT,
    )
    assert (await next_of(stream)).id == missed[0].id, "the first missed activity is sent"
    hub.offer(TENANT, activity(4))
    readings.append(AT + timedelta(minutes=5))  # one reading past the lifetime, then back
    with pytest.raises(StopAsyncIteration):  # sending the live one would lose the second missed
        await next_of(stream)


async def test_hidden_activities_do_not_put_off_the_keep_alive():
    hub = EventHub()
    stream = streaming(hub, may_read=all_but(DUNE), keep_alive=0.1)

    async def busy() -> None:
        for n in itertools.count(1):
            hub.offer(TENANT, activity(n))
            await asyncio.sleep(0.01)

    waiting = await first_of(stream, hub)
    offers = asyncio.create_task(busy())
    try:
        assert await waiting == KEEP_ALIVE, "a keep-alive, though activities keep coming"
        assert await next_of(stream) == KEEP_ALIVE, "then the next one, and nothing else"
    finally:
        offers.cancel()
        await stream.aclose()


async def test_an_unknown_or_expired_id_sends_a_reset_then_the_live_events():  # TC-38
    hub = EventHub()
    stream = streaming(hub, open_session=opener(FakeSession(None)), last_event_id=activity(9).id)
    assert await next_of(stream) == RESET, "an unknown or expired id sends a reset"
    waiting = asyncio.ensure_future(next_of(stream))
    await asyncio.sleep(0)
    hub.offer(TENANT, activity(1))
    assert (await waiting).id == activity(1).id, "the live event follows the reset"
    await stream.aclose()


PLACED = f"{TENANT}/activity/00000000-0000-4000-8000-000000000001"


@pytest.mark.spec("rp-iri-policy", "Activities follow the activity template")
@pytest.mark.parametrize(
    ("last_event_id", "asks_store"),
    [
        (PLACED, True),
        (activity(9).id, False),
        ("https://other.example/activity/00000000-0000-4000-8000-000000000001", False),
    ],
    ids=["the policy's iri", "a urn:uuid under the policy", "another tenant's iri"],
)
async def test_the_resume_id_is_checked_with_the_given_is_activity(
    last_event_id: str, asks_store: bool
):  # PD-7, PD-11
    session = FakeSession(None)
    stream = streaming(
        EventHub(),
        open_session=opener(session),
        last_event_id=last_event_id,
        is_activity=lambda text: text.startswith(f"{TENANT}/activity/"),
    )
    assert await next_of(stream) == RESET, "an unanchored id resets"
    assert bool(session.asked) is asks_store, "the store is asked only for an id the policy reads"
    await stream.aclose()


@pytest.mark.spec("rp-events")
async def test_the_subscription_ends_with_the_stream():
    hub = EventHub()
    stream = streaming(hub, keep_alive=0.01)
    await next_of(stream)
    await stream.aclose()
    assert hub.followers(TENANT) == 0, "the subscription ends with the stream"
