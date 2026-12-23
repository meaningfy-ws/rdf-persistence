"""The event costs of #125 on a real Fuseki: relay backlog (h1), resume (h2), open streams (h3).

Run one file alone, with ``-s``: each test prints ``<suspect> store=fuseki size=<n> runs=<k>
median_ms=<m> p95_ms=<p>`` (performance-assessment D-1, D-3 rows E1 to E3). A test asserts only that
the operation answered right, never a time (DEC-13).
"""

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
import pytest

from rdf_persistence import FusekiStore
from rdf_persistence.api import ToolkitSettings
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.testkit import InMemoryBroker, InMemoryEventBus, open_event_stream
from tests.perf.store.profile_support import Timing, book_of, timed
from tests.toy_service import ADA, TENANT_BODY, ToyService, drop_databases, unique_prefix

pytestmark = [
    pytest.mark.slow,
    pytest.mark.spec(none="design decision D-1"),
]

SIZES = [pytest.param(n, id=f"n{n}") for n in (10, 100, 1000)]
STREAM_TIMEOUT = 600
ACCESS_TTL_WAIT = 1.0  # access_ttl_seconds: after it each open stream re-reads its access (D-3, E3)


class DownBus(InMemoryEventBus):
    """A bus whose publish always raises: every commit stays pending (the form of test_relay_adversarial)."""

    async def publish(self, envelope, body) -> None:
        raise ConnectionError("the bus is down")


@dataclass(frozen=True)
class World:
    service: ToyService
    http: httpx.AsyncClient
    headers: dict[str, str]
    iri: str  # the tenant's IRI
    path: str  # the tenant's path

    async def commit(self) -> None:
        made = await self.http.post(f"{self.path}/books", json=book_of(1), headers=self.headers)
        assert made.status_code == 201, made.text

    async def pending(self) -> int:
        async with self.service.kit.session(self.iri, ADA) as session:
            return len(await session.outbox.pending_activities())


def report(suspect: str, size: int, timing: Timing) -> None:
    print(
        f"{suspect} store=fuseki size={size} runs={len(timing.samples)} "
        f"median_ms={timing.median:.1f} p95_ms={timing.p95:.1f}"
    )


async def hold(store: FusekiStore, bus: InMemoryEventBus | None) -> AsyncIterator[World]:
    """A tenant made through the API on a fresh prefix; the databases are dropped after."""
    prefix = unique_prefix()
    # No timed round runs on the timer; a commit still wakes the relay (D-3).
    toolkit = ToolkitSettings(events=EventSettings(relay_interval_seconds=3600))
    deployment = "perf" if bus else None  # a bus needs a deployment: the origin of its messages
    service = ToyService(
        store, prefix=prefix, toolkit=toolkit, event_bus=bus, deployment=deployment
    )
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        headers = service.bearer(ADA)
        made = await http.post("/libraries", json=TENANT_BODY, headers=headers)
        assert made.status_code == 201, made.text
        yield World(service, http, headers, str(made.json()["id"]), str(made.headers["location"]))
    await drop_databases(store, prefix)


@pytest.fixture
async def behind_a_down_bus(store: FusekiStore) -> AsyncIterator[World]:
    async for world in hold(store, DownBus(InMemoryBroker())):
        yield world


@pytest.fixture
async def without_a_bus(store: FusekiStore) -> AsyncIterator[World]:
    async for world in hold(store, None):
        yield world


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("size", SIZES)
async def test_a_relay_round_behind_a_down_bus(
    behind_a_down_bus: World, size: int, record_property
):
    world = behind_a_down_bus
    before = await world.pending()  # the tenant's own creation may be pending already
    async with world.service.kit.relay.paused():
        for _ in range(size):
            await world.commit()
    relay = world.service.kit.relay

    async def round_() -> None:
        await relay.run_once()

    timing = await timed(round_, runs=5, warmups=1, record_property=record_property)
    assert await world.pending() == before + size, "every commit stays pending behind a down bus"
    report("relay-backlog", size, timing)


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("size", SIZES)
async def test_a_resume(without_a_bus: World, size: int, record_property):
    world = without_a_bus
    listener = asyncio.ensure_future(_all(world, size))  # reads all N live, to name the first
    await _followers(world, 1)
    for _ in range(size):
        await world.commit()
    await world.service.kit.relay.run_once()
    first = (await listener).events[0]

    async def resume() -> None:
        opened = await _all(world, size - 1, **{"Last-Event-ID": first.id})
        assert len(opened.events) == size - 1, "a resume gets every event after the first"

    timing = await timed(resume, runs=5, warmups=1, record_property=record_property)
    report("resume", size, timing)


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("size", SIZES)
async def test_a_commit_reaches_n_open_streams(without_a_bus: World, size: int):
    world = without_a_bus
    samples: list[float] = []
    for round_ in range(1 + 5):  # one warm-up, five timed (D-2)
        # A closed stream leaves the hub only at the app's next wake, so count from what is there.
        held = world.service.kit.hub.followers(world.iri)
        streams = [asyncio.ensure_future(_all(world, 1)) for _ in range(size)]
        await _followers(world, held + size)
        await asyncio.sleep(ACCESS_TTL_WAIT)  # each stream re-reads its access
        started = time.perf_counter()
        await world.commit()
        opened = await asyncio.gather(*streams)
        if round_:
            samples.append((time.perf_counter() - started) * 1000)
        assert all(len(o.events) == 1 for o in opened), "each stream holds the event"
    report("open-streams", size, Timing(samples))


async def _all(world: World, events: int, **headers: str):
    return await open_event_stream(
        world.service.app,
        f"{world.path}/rp-events",
        headers={**world.headers, **headers},
        events=events,
        timeout=STREAM_TIMEOUT,
    )


async def _followers(world: World, n: int) -> None:
    """Until the hub holds at least ``n`` followers of the tenant."""
    while world.service.kit.hub.followers(world.iri) < n:
        await asyncio.sleep(0.001)
