"""The event stream while the broker is down and when the service stops (issue 125, h4 and h5)."""

import asyncio
from collections.abc import AsyncIterator

import pytest

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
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

pytestmark = pytest.mark.spec("rp-events", "Server-sent events respect access")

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


async def test_open_streams_end_when_the_service_stops_and_a_new_start_serves_again(
    streams: set[asyncio.Task],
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
        ended = await asyncio.wait_for(asyncio.gather(plain, graphql), 5)
        assert [opened.events for opened in ended] == [[], []], "both ended, with nothing sent"
        assert hub.followers(scene.tenant_iri) == 0, "and nobody follows"
        async with lifespan(service.app):
            again = opening(streams, scene, prefix="", events=1)
            await listening(hub, scene.tenant_iri)
            await replace(scene, scene.book, scene.book_etag, "Dune Messiah")
            assert len((await again).events) == 1, "a service started again serves the stream"
