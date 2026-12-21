"""The helpers of the profile tests (performance-assessment D-1, D-9).

Copies of ``timed``, ``Timing``, ``Served``, ``toy``, ``serve`` (``test_catalogue_budgets``) and
``book_of`` (``test_write_costs``): a test file may not import a test module, and those two budget
files stay unchanged (DEC-13).
"""

import statistics
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from math import ceil

import httpx
import pytest

from rdf_persistence import FusekiStore
from rdf_persistence.api import ToolkitSettings
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from tests.perf.store import catalogue_fixture as fx
from tests.toy_service import (
    ADA,
    DUNE_BODY,
    TENANT_BODY,
    ToyService,
    drop_databases,
    unique_prefix,
)


@dataclass(frozen=True)
class Timing:
    """The samples of one measurement, in milliseconds."""

    samples: list[float]

    @property
    def median(self) -> float:
        return statistics.median(self.samples)

    @property
    def p95(self) -> float:
        ordered = sorted(self.samples)
        return ordered[ceil(0.95 * len(ordered)) - 1]


async def timed(
    run: Callable[[], Awaitable[object]], runs: int, warmups: int, record_property
) -> Timing:
    """``runs`` timed calls of ``run`` after ``warmups`` untimed ones; the p95 is recorded."""
    for _ in range(warmups):
        await run()
    samples = []
    for _ in range(runs):
        started = time.perf_counter()
        await run()
        samples.append((time.perf_counter() - started) * 1000)
    timing = Timing(samples)
    record_property("median_ms", round(timing.median, 1))
    record_property("p95_ms", round(timing.p95, 1))
    print(f"median {timing.median:.1f} ms, p95 {timing.p95:.1f} ms over {runs} runs")
    return timing


@dataclass(frozen=True)
class Served:
    """A tenant of the app holding a catalogue: the client, its headers and the tenant's path."""

    http: httpx.AsyncClient
    headers: dict[str, str]
    tenant: str


@pytest.fixture
async def toy(store: FusekiStore) -> AsyncIterator[tuple[ToyService, httpx.AsyncClient]]:
    prefix = unique_prefix()
    # A relay round on its timer would add queries to the timed reads; commits still wake it.
    toolkit = ToolkitSettings(events=EventSettings(relay_interval_seconds=3600))
    service = ToyService(store, prefix=prefix, toolkit=toolkit)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield service, http
    await drop_databases(store, prefix)


async def serve(
    store: FusekiStore, toy: tuple[ToyService, httpx.AsyncClient], classes: fx.Classes
) -> Served:
    """A tenant made through the API, then the catalogue written into its database."""
    service, http = toy
    headers = service.bearer(ADA)
    made = await http.post("/libraries", json=TENANT_BODY, headers=headers)
    assert made.status_code == 201, made.text
    iri = str(made.json()["id"])
    catalogue = fx.entries(classes, iri)
    database = service.kit.iris.resource_name(iri)
    await store.import_quads(
        database, fx.dataset(catalogue, iri).serialize(format="nquads").encode()
    )
    return Served(http, headers, str(made.headers["location"]))


def book_of(chapters: int) -> dict:
    """The toy book body with ``chapters`` chapters of one note each."""
    note = DUNE_BODY["chapters"][0]["notes"][0]
    return {
        **DUNE_BODY,
        "chapters": [{"number": n, "notes": [note]} for n in range(1, chapters + 1)],
    }
