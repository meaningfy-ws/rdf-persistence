"""The event stream while the broker is down and when the service stops (issue 125, h4 and h5)."""

import asyncio
import signal
from collections.abc import AsyncIterator, Iterator

import pytest

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.events.services.event_hub import CLOSED
from rdf_persistence.testkit import InMemoryBroker, InMemoryEventBus, OpenedStream
from tests.events_follow import (
    another_book,
    bodies,
    changes,
    follow,
    listening,
    opening,
    replace,
    reshape_grants,
    with_carol,
)
from tests.scene import Scene
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec("rp-events", "Open streams hear commits while the broker is down")

STOP = "Open streams end when a signal stops the service"
SIGNAL = pytest.mark.spec("rp-events", STOP, "a signal")
GOES_ON = pytest.mark.spec("rp-events", STOP, "another run of the application goes on")

WITH_GRAPHQL = ToolkitSettings(graphql=GraphqlSettings(enabled=True))


class SwitchedBus(InMemoryEventBus):
    """A bus whose every publish fails while ``down``."""

    down = False

    async def publish(self, envelope, body) -> None:
        if self.down:
            raise ConnectionError("the broker is down")
        await super().publish(envelope, body)


@pytest.fixture
def bus() -> SwitchedBus:
    return SwitchedBus(InMemoryBroker())


@pytest.fixture
async def outage(bus: SwitchedBus) -> AsyncIterator[Scene]:
    """The scene over a running service with a bus: what it committed is relayed, then the broker goes down."""
    service = ToyService(event_bus=bus, deployment="here", toolkit=WITH_GRAPHQL)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        made = await Scene.set_up(service, http)
        await service.kit.relay.run_once()
        bus.down = True
        yield made


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


def ids(opened: OpenedStream) -> list[str | None]:
    return [event.id for event in opened.events]


@pytest.mark.spec(
    "rp-events", "Open streams hear commits while the broker is down", "the commits of an outage"
)
async def test_a_follower_hears_each_commit_of_an_outage_once_and_resumes_among_them(
    outage: Scene, bus: SwitchedBus, streams: set[asyncio.Task]
) -> None:
    listener = opening(streams, outage, prefix="", events=4)
    await listening(outage.service.kit.hub, outage.tenant_iri)
    etag = outage.book_etag
    for label in ("One", "Two", "Three"):
        etag = await replace(outage, outage.book, etag, label)
    bus.down = False
    await replace(outage, outage.book, etag, "Four")
    heard = ids(await listener)
    assert len(set(heard)) == 4, "each commit once: those of the outage and the one after it"
    resumed = opening(streams, outage, prefix="", events=3, **{"Last-Event-ID": str(heard[0])})
    assert ids(await resumed) == heard[1:], "a resume after the outage sends the same order"


@pytest.mark.spec(
    "rp-events", "Open streams hear commits while the broker is down", "a resume during an outage"
)
async def test_a_resume_during_the_outage_sends_what_was_offered_before_it(
    outage: Scene, bus: SwitchedBus, streams: set[asyncio.Task]
) -> None:
    hub = outage.service.kit.hub
    listener = opening(streams, outage, prefix="", events=3)
    await listening(hub, outage.tenant_iri)
    etag = outage.book_etag
    for label in ("One", "Two", "Three"):
        etag = await replace(outage, outage.book, etag, label)
    heard = ids(await listener)
    resumed = opening(streams, outage, prefix="", events=3, **{"Last-Event-ID": str(heard[0])})
    await listening(hub, outage.tenant_iri)
    bus.down = False
    await replace(outage, outage.book, etag, "Four")
    found = await resumed
    assert [e.event for e in found.events] == ["Replace"] * 3, "no reset: the id is known"
    assert ids(found)[:2] == heard[1:], "what it missed, once, before the new commit"


async def test_a_follower_hears_only_what_it_may_read_while_the_broker_is_down(
    outage: Scene, streams: set[asyncio.Task]
) -> None:
    emma_iri, emma, emma_etag = await another_book(outage)
    await reshape_grants(outage, with_carol(hide=outage.book_iri))
    await outage.service.kit.relay.run_once()
    carol = opening(streams, outage, "carol", prefix="", events=1)
    await listening(outage.service.kit.hub, outage.tenant_iri)
    await replace(outage, outage.book, outage.book_etag, "Hidden")
    await replace(outage, emma, emma_etag, "Emma 2")
    [event] = (await carol).events
    assert emma_iri in (event.data or ""), "the book the reader may read"
    assert outage.book_iri not in (event.data or ""), "and not the one it is barred from"


async def test_a_graphql_subscription_hears_a_commit_while_the_broker_is_down(
    outage: Scene, streams: set[asyncio.Task]
) -> None:
    follower = await follow(streams, outage)
    await replace(outage, outage.book, outage.book_etag, "Dune Messiah")
    [body] = bodies(await follower)
    assert [c["id"] for c in changes(body)] == [outage.book_iri], "the commit of the outage"


@pytest.mark.spec("rp-events", STOP, "a start after a stop")
async def test_open_streams_end_at_a_signal_and_a_new_start_serves_again(
    streams: set[asyncio.Task], handled: tuple[signal.Signals, list[int]]
) -> None:
    service = ToyService(toolkit=WITH_GRAPHQL)
    hub, lifespan = service.kit.hub, service.app.router.lifespan_context
    async with service.client() as http:
        async with lifespan(service.app):
            scene = await Scene.set_up(service, http)
            await service.kit.relay.run_once()
            plain = opening(streams, scene, prefix="", events=1)
            await listening(hub, scene.tenant_iri)
            graphql = await follow(streams, scene)
            signal.raise_signal(handled[0])
            ended = await asyncio.wait_for(asyncio.gather(plain, graphql), 5)
        assert [opened.events for opened in ended] == [[], []], "both ended, with nothing sent"
        assert hub.followers(scene.tenant_iri) == 0, "and nobody follows"
        async with lifespan(service.app):
            again = opening(streams, scene, prefix="", events=1)
            await listening(hub, scene.tenant_iri)
            await replace(scene, scene.book, scene.book_etag, "Dune Messiah")
            assert len((await again).events) == 1, "a service started again serves the stream"


@GOES_ON
async def test_a_stream_is_served_after_one_of_two_lifespans_of_an_app_ends() -> None:
    """As with one app on two servers, the first of them stopped."""
    service = ToyService()
    first, second = (service.app.router.lifespan_context(service.app) for _ in range(2))
    async with service.client() as http:
        await first.__aenter__()
        async with second:
            scene = await Scene.set_up(service, http)
            await service.kit.relay.run_once()
            await first.__aexit__(None, None, None)
            async with service.kit.hub.subscribe(scene.tenant_iri) as queue:
                assert queue.empty(), "a new stream is not ended: the app still runs"
                await replace(scene, scene.book, scene.book_etag, "Dune Messiah")
                offered = await asyncio.wait_for(queue.get(), 5)
                assert offered is not CLOSED, "and hears the next commit"


@GOES_ON
async def test_two_testkit_streams_at_once_each_hear_what_they_wait_for(
    streams: set[asyncio.Task],
) -> None:
    """The first call runs the app's lifespan, which ends with it while the second still reads."""
    service = ToyService()
    async with service.client() as http:
        async with service.app.router.lifespan_context(service.app):
            scene = await Scene.set_up(service, http)
            await service.kit.relay.run_once()
        short = opening(streams, scene, prefix="", events=1)
        long = opening(streams, scene, prefix="", events=2)
        await listening(service.kit.hub, scene.tenant_iri, 2)
        etag = await replace(scene, scene.book, scene.book_etag, "One")
        assert len((await short).events) == 1
        await replace(scene, scene.book, etag, "Two")
        assert len((await long).events) == 2, "the stream outlives the lifespan of the other call"


@pytest.fixture(params=[signal.SIGTERM, signal.SIGINT], ids=["SIGTERM", "SIGINT"])
def handled(request: pytest.FixtureRequest) -> Iterator[tuple[signal.Signals, list[int]]]:
    """A stop signal and the numbers the handler set for it before the service started was called with."""
    called: list[int] = []
    before = signal.signal(request.param, lambda number, _: called.append(number))
    yield request.param, called
    signal.signal(request.param, before)


@SIGNAL
async def test_a_signal_closes_the_hub_and_the_handler_is_called_and_put_back(
    handled: tuple[signal.Signals, list[int]],
) -> None:
    number, called = handled
    service, before = ToyService(), signal.getsignal(number)
    async with service.app.router.lifespan_context(service.app):
        assert signal.getsignal(number) is not before, "the service's step is in front"
        signal.raise_signal(number)
        await asyncio.sleep(0)
        assert called == [number], "the handler set before is called"
        async with service.kit.hub.subscribe("urn:t") as queue:
            assert queue.get_nowait() is CLOSED, "and a late stream ends at once"
    assert signal.getsignal(number) is before, "put back"


@SIGNAL
def test_the_handler_is_called_after_two_services_stop_in_the_order_they_started(
    handled: tuple[signal.Signals, list[int]],
) -> None:
    async def both() -> None:
        first, second = (s.app.router.lifespan_context(s.app) for s in (ToyService(), ToyService()))
        await first.__aenter__()
        await second.__aenter__()
        await first.__aexit__(None, None, None)
        await second.__aexit__(None, None, None)

    number, called = handled
    asyncio.run(both())
    signal.raise_signal(number)
    assert called == [number], "the signal is not lost, though the loop is closed"
