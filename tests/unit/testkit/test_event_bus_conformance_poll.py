"""The event-bus conformance kit polls at the caller's interval (PD-15, ``rp-testkit`` delta)."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest

from rdf_persistence.events.adapters.generated.rp_events_adapters import EventEnvelope
from rdf_persistence.events.adapters.ports import Receive
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.testkit import InMemoryBroker, InMemoryEventBus, bootstrap
from rdf_persistence.testkit.event_bus_conformance import (
    a_message_reaches_every_started_bus,
    run_case,
)

pytestmark = pytest.mark.spec(
    "rp-testkit",
    "The event-bus conformance kit polls at a caller's interval",
    "a fast poll on a slow-delivering bus",
)

DELIVERY_DELAY_SECONDS = 0.1


class DelayedBus:
    """A bus that returns from ``publish`` at once and delivers a little later."""

    def __init__(self, wrapped: InMemoryEventBus) -> None:
        self.wrapped = wrapped
        self._deliveries: set[asyncio.Task[None]] = set()
        self.fail_next = False

    async def publish(self, envelope: EventEnvelope, body: Activity) -> None:
        if self.fail_next:  # as the in-memory bus does: raise at once, not in the late delivery
            self.fail_next = False
            raise ConnectionError("the delayed bus was told to fail")

        async def deliver() -> None:
            await asyncio.sleep(DELIVERY_DELAY_SECONDS)
            await self.wrapped.publish(envelope, body)

        task = asyncio.create_task(deliver())
        self._deliveries.add(task)
        task.add_done_callback(self._deliveries.discard)

    async def start(self, receive: Receive) -> None:
        await self.wrapped.start(receive)

    async def close(self) -> None:
        for task in self._deliveries:
            task.cancel()
        await self.wrapped.close()


class DelayedPair:
    """The whole ``BusPair`` over the in-memory fake, each bus delivering late."""

    def __init__(self) -> None:
        broker = InMemoryBroker()
        self.a = DelayedBus(InMemoryEventBus(broker))
        self.b = DelayedBus(InMemoryEventBus(broker))

    @asynccontextmanager
    async def failing(self, bus: DelayedBus) -> AsyncIterator[None]:
        bus.fail_next = True
        yield


# These two tests time real waits on purpose: the spec scenario is worded in time ("one interval",
# "sooner than the default"), and the delivery delay is what makes a poll interval observable.
async def test_a_fast_poll_ends_a_delivery_case_before_one_default_interval():
    started = time.monotonic()
    await run_case(a_message_reaches_every_started_bus, DelayedPair(), poll_seconds=0.02)
    assert time.monotonic() - started < bootstrap.POLL_SECONDS, (
        "the case waited in default-interval steps"
    )


@pytest.mark.spec(
    "rp-testkit", "The event-bus conformance kit polls at a caller's interval", "the default"
)
async def test_a_case_run_without_poll_seconds_polls_every_default_interval():
    started = time.monotonic()
    await run_case(a_message_reaches_every_started_bus, DelayedPair())
    # The first probe comes before the 0.1 s delivery, so the case sleeps one default interval.
    assert time.monotonic() - started >= bootstrap.POLL_SECONDS, "a wait polled faster"
