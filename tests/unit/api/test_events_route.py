"""The server-sent events of a tenant: access, filter, resume, end (aggregate-events 3.1; PD-11, PD-12).

The stream is read with the testkit's ``open_event_stream``: ``httpx``'s in-process transport waits for
the end of a response, and these responses end only when the follower leaves.
"""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.api import ToolkitSettings
from rdf_persistence.api.entrypoints.responses import CONTEXT_REL
from rdf_persistence.core.domain.media import PROBLEM_JSON
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.events.services.event_hub import EventHub
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Generation,
    Remove,
    Replace,
)
from rdf_persistence.testkit import open_event_stream, wait_until_async
from tests.events_follow import (
    FOLLOW_TIMEOUT,
    TIMEOUT,
    another_book,
    drained,
    events_of,
    listening,
    mount,
    opening,
    replace,
    reshape_grants,
    short_times,
    with_carol,
)
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, principal_of

pytestmark = pytest.mark.spec("rp-events")


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    """The streams a test opened; one the test left pending is cancelled and awaited at teardown (PD-8)."""
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        if not task.done():
            task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


@pytest.fixture
def fast(service: ToyService) -> str:
    return mount(service, "/fast")


@pytest.fixture
async def settled(scene: Scene) -> Scene:
    """The scene, with everything it committed already relayed: a follower hears only what follows."""
    await scene.service.kit.relay.run_once()
    return scene


def without_carol(held: GrantSet) -> GrantSet:
    keep = [g for g in held.grants or [] if g.assignee != principal_of("carol")]
    return GrantSet(grants=keep, prohibitions=None)


@pytest.mark.spec("rp-events", "Server-sent events respect access", confidence="medium")
async def test_a_reader_hears_the_replace_of_a_book_with_its_id_class_and_json(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-32
    bob = opening(streams, settled, "rita", "/fast", events=1)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await replace(settled, settled.book, settled.book_etag, "Dune Messiah")
    opened = await bob
    [event] = opened.events
    assert opened.status == 200, "the stream is served with 200"
    assert opened.headers["content-type"].startswith("text/event-stream"), (
        "the stream is an event stream"
    )
    assert opened.headers["link"] == f'<{settled.service.kit.context_url}>; rel="{CONTEXT_REL}"', (
        "the stream links to the JSON-LD context"
    )
    assert event.event == "Replace", "the class's name"
    sent = Replace.model_validate_json(event.data)
    assert event.id == sent.id, "the activity's IRI"
    assert [g.entity for g in sent.generations] == [settled.book_iri], (
        "the event names the replaced book only"
    )


@pytest.mark.spec("rp-events", confidence="medium")
async def test_the_default_route_is_served_with_the_link_and_no_event_before_a_commit(
    settled: Scene, streams: set[asyncio.Task]
) -> None:
    bob = opening(streams, settled, prefix="", events=1)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await replace(settled, settled.book, settled.book_etag, "The first commit")
    opened = await bob
    assert opened.status == 200, "the default route is served"
    assert "link" in opened.headers, "the stream links to the context"
    [first] = opened.events
    assert first.event == "Replace", "the first event is the commit: none came before it"
    assert [g.entity for g in Replace.model_validate_json(first.data).generations] == [
        settled.book_iri
    ], "the first event is the sentinel's own commit, of the book"


@pytest.mark.spec("rp-events", "Server-sent events respect access", "a hidden aggregate")
async def test_a_reader_barred_from_one_book_hears_only_the_other_books_event(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-33
    emma_iri, emma, emma_etag = await another_book(settled)
    await reshape_grants(settled, with_carol(hide=settled.book_iri))
    carol = opening(streams, settled, "carol", events=1)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await replace(settled, settled.book, settled.book_etag, "Dune Messiah")
    await replace(settled, emma, emma_etag, "Emma 2")
    [event] = (await carol).events
    assert [g.entity for g in Replace.model_validate_json(event.data).generations] == [emma_iri], (
        "a barred book's event is not heard"
    )


@pytest.mark.spec("rp-events", "Server-sent events respect access")
async def test_a_grant_removed_while_following_ends_the_stream_at_the_next_event(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-35
    await reshape_grants(settled, with_carol())
    carol = opening(streams, settled, "carol", events=3)  # more than comes
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await reshape_grants(settled, without_carol)
    await replace(settled, settled.book, settled.book_etag, "Dune Messiah")
    assert (await carol).events == [], "no event; the stream is over"


@pytest.mark.spec("rp-events", "Server-sent events respect access")
async def test_a_grant_removed_while_following_ends_the_stream_at_the_next_keep_alive(
    settled: Scene, streams: set[asyncio.Task]
) -> None:  # TC-35
    # 0.001 s is the least the route allows: the keep-alive comes at once, no wait for it
    idle = mount(settled.service, "/idle", sse=short_times(keep_alive_seconds=0.001))
    await reshape_grants(settled, with_carol())
    carol = opening(streams, settled, "carol", idle, events=3)  # more than comes
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await reshape_grants(settled, without_carol)
    assert (await carol).events == [], "no commit, and the stream is over"


async def test_a_full_queue_ends_the_stream_of_the_route(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-36
    settled.service.kit.hub = EventHub(events=EventSettings(hub_queue_size=2))
    hub = settled.service.kit.hub
    part = Generation(
        activity="urn:uuid:a",
        at_time=datetime.now(UTC),
        entity=settled.book_iri,
        entity_version="v",
    )
    bob = opening(streams, settled, events=3)  # more than comes
    await listening(hub, settled.tenant_iri)
    for n in range(3):  # three in a row: the stream has not read
        hub.offer(settled.tenant_iri, Activity(id=f"urn:uuid:a{n}", generations=[part]))
    assert len((await bob).events) < 3, "ended by the hub, not at a keep-alive"


@pytest.fixture
async def small_queue() -> AsyncIterator[Scene]:
    """A settled scene over a service whose hub queue holds two: the kit, the hub and the relay share the size (D-6)."""
    toy = ToyService(toolkit=ToolkitSettings(events=EventSettings(hub_queue_size=2)))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        mount(toy, "/fast")
        yield scene


async def following(hub: EventHub, tenant: str, n: int) -> None:
    """Until exactly ``n`` followers are subscribed to ``tenant``: not ``>= n``, which a stale stream satisfies (H1, #271)."""

    async def exactly() -> bool:
        return hub.followers(tenant) == n

    await wait_until_async(exactly, f"exactly {n} followers", timeout=TIMEOUT, poll_seconds=0.001)


async def heard(stream: "asyncio.Task", name: str, expected: int, trace: list[str]) -> list:
    """The events of a stream; a failure names the stream, what it got against what was expected, and the trace (#271)."""
    try:
        opened = await stream
    except BaseException as error:  # a timeout or a cancel: the name and the trace are the evidence
        raise AssertionError(
            f"{name} did not finish ({type(error).__name__}: {error}); trace: {trace}"
        ) from error
    assert len(opened.events) == expected, (
        f"{name} got {len(opened.events)} of {expected} events {[e.id for e in opened.events]}; "
        f"status {opened.status}; trace: {trace}"
    )
    return opened.events


@pytest.mark.spec(
    "rp-events", "Server-sent events respect access", "resuming a stream", confidence="medium"
)
async def test_a_reader_whose_queue_filled_resumes_and_gets_every_missed_activity_once(
    small_queue: Scene, streams: set[asyncio.Task]
) -> None:  # TC-36, D-14
    settled, trace = small_queue, []
    hub = settled.service.kit.hub

    def note(step: str) -> None:
        trace.append(
            f"{step}: followers={hub.followers(settled.tenant_iri)}, backlog={hub.backlog(settled.tenant_iri)}"
        )

    note("start")
    await following(hub, settled.tenant_iri, 0)
    listener = opening(streams, settled, events=4)
    await following(hub, settled.tenant_iri, 1)
    note("listener listening")
    etag = settled.book_etag
    for label in ("One", "Two", "Three", "Four"):
        etag = await replace(settled, settled.book, etag, label)
    note("four commits")
    made = [
        Replace.model_validate_json(e.data) for e in await heard(listener, "listener", 4, trace)
    ]
    a1, *missed = made
    note("listener done")
    await following(hub, settled.tenant_iri, 0)  # the listener has left: no stale follower (H1)
    bob = opening(streams, settled, events=3)  # more than comes: the stream ends after a1
    await following(hub, settled.tenant_iri, 1)
    note("bob listening")
    hub.offer(settled.tenant_iri, a1)
    await drained(hub, settled.tenant_iri)  # the stream took a1 first
    note("a1 drained")
    for activity in missed:  # in a row: the stream has not read, the queue of two fills
        hub.offer(settled.tenant_iri, activity)
    note("missed offered")
    assert [e.id for e in await heard(bob, "bob", 1, trace)] == [a1.id], (
        f"it got a1, then the stream ended; trace: {trace}"
    )
    note("bob done")
    again = opening(streams, settled, events=3, **{"Last-Event-ID": a1.id})
    note("again opened")
    assert [e.id for e in await heard(again, "again", len(missed), trace)] == [
        a.id for a in missed
    ], f"a resume gets every missed activity in order; trace: {trace}"


def handmade(scene: Scene, iri: str) -> Activity:
    """An activity the hub can carry, named ``iri``: what a stream sends is read from the store by id."""
    part = Generation(
        activity=iri, at_time=datetime.now(UTC), entity=scene.book_iri, entity_version="v"
    )
    return Activity(id=iri, generations=[part])


@pytest.mark.spec(
    "rp-events",
    "The hub tells who follows a tenant and what they have not taken",
    confidence="medium",
)
async def test_a_follower_kept_subscribed_does_not_take_a_new_streams_event(
    small_queue: Scene, streams: set[asyncio.Task]
) -> None:  # probe of H1 (#271)
    """Probe of H1 (#271): a second follower stays subscribed while ``bob`` opens; ``bob`` still gets ``a1``.

    ``bob`` is awaited for exactly two followers. With the old one-follower wait the stayer already
    counted, so the wait passed before ``bob`` subscribed and ``a1`` went only to the stayer: this
    probe failed 3 of 3 that way (H1 confirmed, evidence/tc36-debugging.md).
    """
    settled = small_queue
    hub = settled.service.kit.hub
    opening(streams, settled, events=3)  # the stream that stays: more than comes
    await listening(hub, settled.tenant_iri)
    bob = opening(streams, settled, events=1)
    await following(hub, settled.tenant_iri, 2)  # the exact count; ``listening`` (>= 1) failed here
    a1 = handmade(settled, "urn:uuid:a1")
    hub.offer(settled.tenant_iri, a1)
    assert [e.id for e in await heard(bob, "bob", 1, [])] == [a1.id], (
        "H1: bob gets a1 beside the stayer once the wait counts exactly two followers"
    )


@pytest.mark.spec(
    "rp-events",
    "Server-sent events respect access",
    "resuming a stream",
    confidence="medium",
    part=True,
)
async def test_a_resume_after_the_first_commit_returns_the_later_ones_in_order(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # probe of H3 (#271)
    """Probe of H3 (#271): after the commits are relayed, ``relayed_since(a1, ...)`` returns exactly the missed ones.

    ``a1`` to ``a4`` are in the order the listener heard them: the order the relay offered them.
    """
    kit = settled.service.kit
    listener = opening(streams, settled, events=4)
    await listening(kit.hub, settled.tenant_iri)
    etag = settled.book_etag
    for label in ("One", "Two", "Three", "Four"):
        etag = await replace(settled, settled.book, etag, label)
    a1, *missed = [e.id for e in await heard(listener, "listener", 4, [])]
    async with kit.session(settled.tenant_iri, kit.tenancy.toolkit.id) as session:
        found = await session.outbox.relayed_since(a1, timedelta(days=7), datetime.now(UTC))
    assert found is not None, "a1 was relayed in the window: it anchors a resume"
    assert [iri for iri, _ in found] == missed, "exactly the missed ones, in the order relayed"


@pytest.mark.spec(
    "rp-events",
    "Server-sent events respect access",
    "resuming a stream",
    confidence="medium",
    part=True,
)
async def test_a_stream_whose_queue_filled_is_ended_and_a_resume_returns_each_missed_activity_once(
    small_queue: Scene, streams: set[asyncio.Task]
) -> None:  # probe of H4 (#271)
    """Probe of H4 (#271): a listener's queue of two fills before it reads; the stream ends, a resume gets the rest.

    The relay's offers go to no one (nothing follows yet); the listener then follows and three offers
    come in a row, which no read can interleave.
    """
    settled = small_queue
    kit, hub = settled.service.kit, settled.service.kit.hub
    etag = settled.book_etag
    async with kit.relay.paused():  # the four commits stay pending, in the order made
        for label in ("One", "Two", "Three", "Four"):
            response = await settled.http.put(
                settled.book,
                json={**DUNE_BODY, "label": label},
                headers=settled.headers("ada", **{"If-Match": etag}),
            )
            etag = response.headers["etag"]
        async with kit.session(settled.tenant_iri, kit.tenancy.toolkit.id) as session:
            made = [iri for iri, _ in await session.outbox.pending_activities()]
    await kit.relay.run_once()
    a1, *missed = made
    listener = opening(streams, settled, events=3)  # more than comes
    await listening(hub, settled.tenant_iri)
    for iri in missed:  # in a row: the queue of two fills at the third
        hub.offer(settled.tenant_iri, handmade(settled, iri))
    assert await heard(listener, "listener", 0, []) == [], (
        "the full queue ended the stream, all dropped"
    )
    again = opening(streams, settled, events=len(missed), **{"Last-Event-ID": a1})
    assert [e.id for e in await heard(again, "again", len(missed), [])] == missed, (
        "a resume from a1 gets each missed activity once, in order"
    )


async def test_a_stream_ends_after_its_lifetime_and_a_resume_gets_what_came_after(
    settled: Scene, service: ToyService, streams: set[asyncio.Task]
) -> None:  # D-20
    now = [datetime.now(UTC)]
    mount(
        service,
        "/short",
        sse=short_times(max_lifetime_seconds=timedelta(minutes=5).total_seconds()),
        clock=lambda: now[0],
    )
    bob = opening(streams, settled, prefix="/short", events=3)  # more than comes
    await listening(service.kit.hub, settled.tenant_iri)
    etag = await replace(settled, settled.book, settled.book_etag, "In time")
    # the stream took the first event before the clock moves
    await drained(service.kit.hub, settled.tenant_iri)
    now[0] += timedelta(minutes=6)
    etag = await replace(settled, settled.book, etag, "Too late")
    [first] = (await bob).events  # over at the next wake, and nothing more sent
    again = opening(streams, settled, prefix="/short", events=1, **{"Last-Event-ID": first.id})
    [late] = (await again).events
    assert late.id != first.id, "a resumed stream sends a new activity, not the old one"
    assert late.event == "Replace", "the resumed event is a replace"


# Class: the characters an IRI forbids (a space stands for them); empty and long are boundaries.
@pytest.mark.parametrize("bad", ["a b", "", "x" * 300], ids=["space", "empty", "long"])
async def test_a_last_event_id_that_is_no_activity_id_sends_a_reset_and_the_stream_goes_on(
    settled: Scene,
    fast: str,
    bad: str,
    caplog: pytest.LogCaptureFixture,
    streams: set[asyncio.Task],
) -> None:  # D-21
    bob = opening(streams, settled, events=2, **{"Last-Event-ID": bad})
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await replace(settled, settled.book, settled.book_etag, "Live")
    opened = await bob
    assert opened.status == 200, "a stream with an unknown last event id is still served"
    reset, live = opened.events
    assert reset.event == "reset", "an unknown last event id gets a reset event"
    assert reset.id is None, "a reset event carries no id"
    assert reset.data == "", "an empty data line, or an EventSource client drops it (D-10)"
    assert live.event == "Replace", "the live event after a reset is a replace"
    assert not [r for r in caplog.records if r.levelname in ("ERROR", "CRITICAL")], (
        "the reset logs no error"
    )


@pytest.mark.spec("rp-events", "Server-sent events respect access", "resuming a stream")
async def test_a_resume_sends_what_was_relayed_after_the_id_then_live_events_none_twice(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-37
    listener = opening(streams, settled, events=3)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    etag = await replace(settled, settled.book, settled.book_etag, "One")
    etag = await replace(settled, settled.book, etag, "Two")
    etag = await replace(settled, settled.book, etag, "Three")
    a1, a2, a3 = [e.id for e in (await listener).events]
    bob = opening(streams, settled, events=4, **{"Last-Event-ID": a1})
    witness = opening(streams, settled, "rita", events=2)  # hears the two live events as committed
    # the replay is sent once it is subscribed
    await listening(settled.service.kit.hub, settled.tenant_iri, 2)
    etag = await replace(settled, settled.book, etag, "Four")
    await replace(settled, settled.book, etag, "Five")
    a4, a5 = [e.id for e in (await witness).events]
    got = [e.id for e in (await bob).events]
    assert got == [a2, a3, a4, a5], "the replay in commit order, then both live events, none twice"
    assert len(set(got)) == 4, "four distinct activities"
    assert a1 not in got, "the named one is not sent again"


async def test_an_activity_relayed_after_the_named_one_is_sent_though_applied_before(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-37a
    kit = settled.service.kit
    etag = settled.book_etag
    async with kit.relay.paused():  # the commits stay pending
        for label in ("Applied first", "Applied second"):
            response = await settled.http.put(
                settled.book,
                json={**DUNE_BODY, "label": label},
                headers=settled.headers("ada", **{"If-Match": etag}),
            )
            etag = response.headers["etag"]
        async with kit.session(settled.tenant_iri, kit.tenancy.toolkit.id) as session:
            first, second = [iri for iri, _ in await session.outbox.pending_activities()]
            await session.outbox.mark_relayed(second)  # relayed first
            await session.outbox.mark_relayed(first)  # relayed last
        bob = opening(streams, settled, events=1, **{"Last-Event-ID": second})
        [event] = (await bob).events
    assert event.id == first, "the event sent is the one relayed after the named id"


@pytest.mark.spec("rp-events", "Server-sent events respect access")
async def test_a_resume_does_not_send_what_the_caller_may_not_read(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-37b
    emma_iri, emma, emma_etag = await another_book(settled)
    await reshape_grants(settled, with_carol(hide=settled.book_iri))
    witness = opening(streams, settled, "rita", events=3)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    emma_etag = await replace(settled, emma, emma_etag, "Open to carol")  # a1, visible, the anchor
    # a2 is hidden from carol and in her replay; a3, the sentinel, is visible and committed after it
    await replace(settled, settled.book, settled.book_etag, "Hidden from carol")
    await replace(settled, emma, emma_etag, "Sentinel")
    a1, a2, a3 = [e.id for e in (await witness).events]
    carol = opening(streams, settled, "carol", events=1, **{"Last-Event-ID": a1})
    [resumed] = (await carol).events
    assert resumed.id != a2, "the hidden replace, in the replay, is not sent"
    assert resumed.id == a3, "the event sent is the sentinel, the next one the caller may read"
    assert [g.entity for g in Replace.model_validate_json(resumed.data).generations] == [
        emma_iri
    ], "the sentinel replaced the visible book"


@pytest.fixture
async def under_policy() -> AsyncIterator[Scene]:
    """A scene on a service whose activities are placed under the tenant (activity-iri-policy PD-7)."""
    toy = ToyService(iri_policy=IriPolicy(activity_template="{tenant}/activity/{id}"))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        mount(toy, "/fast")
        yield scene


@pytest.mark.spec(
    "rp-iri-policy",
    "Activities follow the activity template",
    "resuming a stream under the template",
)
async def test_a_follower_resumes_after_an_activity_iri_of_the_policy(
    under_policy: Scene, streams: set[asyncio.Task]
) -> None:  # PD-7, PD-11
    scene = under_policy
    listener = opening(streams, scene, events=3)
    await listening(scene.service.kit.hub, scene.tenant_iri)
    etag = scene.book_etag
    for label in ("One", "Two", "Three"):
        etag = await replace(scene, scene.book, etag, label)
    a1, a2, a3 = [e.id for e in (await listener).events]
    assert a1.startswith(f"{scene.tenant_iri}/activity/"), "the activity sits under the tenant"
    resumed = opening(streams, scene, events=2, **{"Last-Event-ID": a1})
    assert [e.id for e in (await resumed).events] == [a2, a3], (
        "the two later events, once each, in order"
    )
    stale = opening(
        streams, scene, events=1, **{"Last-Event-ID": "urn:uuid:" + a1.rsplit("/", 1)[1]}
    )
    [reset] = (await stale).events
    assert reset.event == "reset", "a urn:uuid id under the policy is reset"


async def test_an_id_that_cannot_anchor_a_resume_sends_one_reset_then_the_live_events(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-38
    bob = opening(streams, settled, events=2, **{"Last-Event-ID": "urn:uuid:nobody"})
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await replace(settled, settled.book, settled.book_etag, "Live")
    reset, live = (await bob).events
    assert reset.event == "reset", "an unanchored resume gets a reset event"
    assert reset.id is None, "a reset event carries no id"
    assert live.event == "Replace", "the live event after the reset is a replace"


async def test_an_id_relayed_before_the_window_sends_a_reset(
    settled: Scene, fast: str, service: ToyService, streams: set[asyncio.Task]
) -> None:  # TC-38
    mount(service, "/late", clock=lambda: datetime.now(UTC) + timedelta(days=8))
    listener = opening(streams, settled, events=1)
    await listening(service.kit.hub, settled.tenant_iri)
    await replace(settled, settled.book, settled.book_etag, "Old news")
    [old] = (await listener).events
    bob = opening(streams, settled, prefix="/late", events=1, **{"Last-Event-ID": old.id})
    [reset] = (await bob).events
    assert reset.event == "reset", "relayed eight days ago, seen from the clock of the route"


async def test_an_id_never_relayed_sends_a_reset(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-38
    kit = settled.service.kit
    async with kit.relay.paused():  # the commit stays pending, so the id is never relayed
        await settled.http.put(
            settled.book,
            json={**DUNE_BODY, "label": "Pending"},
            headers=settled.headers("ada", **{"If-Match": settled.book_etag}),
        )
        async with kit.session(settled.tenant_iri, kit.tenancy.toolkit.id) as session:
            [(pending, _)] = await session.outbox.pending_activities()
        bob = opening(streams, settled, events=1, **{"Last-Event-ID": pending})
        [reset] = (await bob).events
    assert reset.event == "reset", "an unknown id gets a reset event"


@pytest.mark.spec("rp-events", "Server-sent events respect access")
async def test_a_caller_barred_from_reading_the_tenant_gets_a_403_problem_and_no_stream(
    settled: Scene, fast: str
) -> None:  # TC-39
    reader = Grant(assignee=principal_of("dan"), target=settled.tenant_iri, role="reader")
    ban = Prohibition(assignee=principal_of("dan"), target=settled.tenant_iri, action=Action.READ)
    await reshape_grants(
        settled, lambda held: GrantSet(grants=[*held.grants, reader], prohibitions=[ban])
    )
    response = await settled.http.get(events_of(settled), headers=settled.headers("dan"))
    assert response.status_code == 403, "a caller barred from the tenant gets 403"
    assert response.headers["content-type"] == PROBLEM_JSON, "the refusal is a problem document"


@pytest.mark.spec("rp-identity", "Every request carries a valid token")
async def test_no_token_is_a_401_problem(settled: Scene, fast: str) -> None:
    response = await settled.http.get(events_of(settled))
    assert response.status_code == 401, "a call without a token gets 401"
    assert response.headers["content-type"] == PROBLEM_JSON, "the refusal is a problem document"


@pytest.mark.spec("rp-events", "Server-sent events respect access")
async def test_the_follower_of_another_tenant_hears_nothing(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # TC-40
    other = await settled.http.post("/libraries", json=TENANT_BODY, headers=settled.headers("ada"))
    elsewhere = other.headers["location"]
    ada = asyncio.ensure_future(
        open_event_stream(
            settled.service.app,
            f"/fast{elsewhere}/rp-events",
            headers=settled.headers("ada"),
            events=1,
            timeout=FOLLOW_TIMEOUT,
        )
    )
    streams.add(ada)
    await listening(settled.service.kit.hub, other.json()["id"])
    await replace(settled, settled.book, settled.book_etag, "Not for you")
    made = await settled.http.post(
        f"{elsewhere}/books",
        json={**DUNE_BODY, "label": "Sentinel"},
        headers=settled.headers("ada"),
    )  # visible to ada there, committed after the other tenant's replace
    assert made.status_code == 201, made.text
    await settled.service.kit.relay.run_once()
    [first] = (await ada).events
    assert [g.entity for g in Activity.model_validate_json(first.data).generations] == [
        made.json()["id"]
    ], "the first event is the sentinel: nothing of the other tenant came before it"


async def remove(scene: Scene, path: str, etag: str) -> None:
    """Delete a book as ada, relay what that commits."""
    response = await scene.http.delete(path, headers=scene.headers("ada", **{"If-Match": etag}))
    assert response.status_code == 204, response.text
    await scene.service.kit.relay.run_once()


@pytest.mark.spec("rp-events", "Server-sent events respect access", "a delete the follower may see")
async def test_a_delete_of_a_readable_book_reaches_the_follower_with_its_iri_and_no_content(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # D-8, DEC-11
    emma_iri, emma, emma_etag = await another_book(settled)
    rita = opening(streams, settled, "rita", events=2)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await remove(settled, settled.book, settled.book_etag)
    await replace(settled, emma, emma_etag, "Sentinel")  # visible, committed after the delete
    gone, _sentinel = (await rita).events
    removed = Remove.model_validate_json(gone.data)
    assert gone.event == "Remove", "the follower is told of a delete"
    assert [i.entity for i in removed.invalidations] == [settled.book_iri], (
        "the delete names the deleted book's IRI"
    )
    assert not removed.generations, "a delete generates nothing"
    for value in ("Dune", "A planet.", "Herbert"):
        assert value.lower() not in gone.data.lower(), f"no value of the deleted book: {value!r}"
    assert emma_iri not in gone.data, "and nothing of another book"


@pytest.mark.spec(
    "rp-events", "Server-sent events respect access", "a delete the follower may not see"
)
async def test_a_delete_of_a_book_barred_from_the_follower_does_not_reach_it(
    settled: Scene, fast: str, streams: set[asyncio.Task]
) -> None:  # D-8, DEC-11
    emma_iri, emma, emma_etag = await another_book(settled)
    await reshape_grants(settled, with_carol(hide=settled.book_iri))
    carol = opening(streams, settled, "carol", events=1)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    await remove(settled, settled.book, settled.book_etag)
    await replace(settled, emma, emma_etag, "Sentinel")
    [event] = (await carol).events
    assert event.event == "Replace", "the first event is the sentinel: the delete did not come"
    assert [g.entity for g in Replace.model_validate_json(event.data).generations] == [emma_iri], (
        "the one event is the visible book's"
    )


@pytest.mark.spec("rp-events", "Server-sent events respect access", "a revoked grant")
async def test_a_revoked_grant_stops_events_within_the_access_ttl_and_a_second(
    settled: Scene, streams: set[asyncio.Task]
) -> None:  # D-8
    ttl = 1.0
    now = [datetime.now(UTC)]
    mount(settled.service, "/ttl", sse=short_times(access_ttl_seconds=ttl), clock=lambda: now[0])
    await reshape_grants(settled, with_carol())
    # more than comes: the route closes the revoked stream itself, so the read ends on that close
    # (a stream left open would end the read in a TimeoutError, never in a pass)
    carol = opening(streams, settled, "carol", "/ttl", events=3)
    await listening(settled.service.kit.hub, settled.tenant_iri)
    etag = await replace(settled, settled.book, settled.book_etag, "Heard")
    await drained(settled.service.kit.hub, settled.tenant_iri)  # taken before the revoke
    await reshape_grants(settled, without_carol)
    now[0] += timedelta(seconds=ttl + 1)
    await replace(settled, settled.book, etag, "Not heard")
    events = (await carol).events
    assert [e.event for e in events] == ["Replace"], (
        "the replace before the revoke is heard, the one after ttl + 1 s is not"
    )
