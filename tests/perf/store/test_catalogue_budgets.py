"""The catalogue's read budgets on a real Fuseki, through the in-process app (catalogue-port, DEC-9).

A tenant holds the 1,226 aggregates of ``catalogue_fixture`` (written straight to its database, as
the timing spike wrote them). Each test asserts the median of its measurement and records the 95th
percentile as a test property and in the output, never asserts it: the machine is shared (Q-21).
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
from rdf_persistence.core.domain.media import NDJSON
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from tests.perf.store import catalogue_fixture as fx
from tests.toy_service import ADA, TENANT_BODY, ToyService, drop_databases, unique_prefix

pytestmark = pytest.mark.spec("rp-catalogue", confidence="medium")

PAGE_MEDIAN_MS = 300  # DEC-9: a summary page of 100 (the spike met it: 156 ms p95)
# DEC-10 applied (D-22): the spike's (g) median, 871 ms, times 1.2; DEC-9 asks 1,000 ms.
STREAM_MEDIAN_MS = 1045
# No DEC-9 target: a regression guard of 1.5 times the first median measured through the route.
# Measured in stage 4 (task 5.5) on the shared dev machine: 150 ms median, 162 ms p95, for
# the text "dun" over the four classes of the fixture, 20 runs after 3 warm-ups.
LOOKUP_FIRST_MEDIAN_MS = 150.0
LOOKUP_MEDIAN_MS = 1.5 * LOOKUP_FIRST_MEDIAN_MS
# The same form for search (search D-8). Measured in task 2.3 on the shared dev machine
# (2026-12-07, load 16 on 20 cores): 95.0 ms median, 109.9 ms p95, for the text "desert planet"
# over the four classes of the fixture, 20 runs after 3 warm-ups.
SEARCH_FIRST_MEDIAN_MS: float | None = 95.0
SEARCH_MEDIAN_MS = None if SEARCH_FIRST_MEDIAN_MS is None else 1.5 * SEARCH_FIRST_MEDIAN_MS
SEARCH_TEXT = "desert planet"
PAGE = 100
LOOKUP_TEXT = "dun"  # 3 characters; the spike's worst realistic case, over every class
BOOKS: fx.Classes = (("books", fx.BOOK, fx.TOTAL),)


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


@pytest.fixture
async def books(store: FusekiStore, toy) -> Served:
    """All 1,226 aggregates are books: a stream of one class holds them all."""
    return await serve(store, toy, BOOKS)


@pytest.fixture
async def catalogue(store: FusekiStore, toy) -> Served:
    """The 1,226 aggregates of the demo, in four classes."""
    return await serve(store, toy, fx.CLASSES)


@pytest.mark.spec("rp-catalogue", "The reads meet their targets", "a page of summaries")
async def test_a_summary_page_of_100_has_a_median_within_300_ms(books: Served, record_property):
    async def page() -> None:
        answer = await books.http.get(
            f"{books.tenant}/books?fields=&limit={PAGE}", headers=books.headers
        )
        assert answer.status_code == 200, answer.text
        assert len(answer.json()["items"]) == PAGE, "the page holds 100 summaries"

    timing = await timed(page, runs=20, warmups=3, record_property=record_property)
    assert timing.median <= PAGE_MEDIAN_MS, f"median {timing.median:.0f} ms of a page of 100"


@pytest.mark.spec("rp-catalogue", "The reads meet their targets", "the whole class streamed")
async def test_the_stream_of_all_1226_has_a_median_within_the_budget(
    books: Served, record_property
):
    async def stream() -> None:
        answer = await books.http.get(
            f"{books.tenant}/books", headers={**books.headers, "Accept": NDJSON}
        )
        assert answer.status_code == 200, answer.text
        assert len(answer.text.splitlines()) == fx.TOTAL, "the stream holds every aggregate"

    timing = await timed(stream, runs=5, warmups=1, record_property=record_property)
    assert timing.median <= STREAM_MEDIAN_MS, f"median {timing.median:.0f} ms of the stream"


async def test_a_lookup_across_every_class_keeps_its_first_median(
    catalogue: Served, record_property
):
    async def lookup() -> None:
        answer = await catalogue.http.get(
            f"{catalogue.tenant}/rp-lookup?text={LOOKUP_TEXT}", headers=catalogue.headers
        )
        assert answer.status_code == 200, answer.text
        assert answer.json()["items"], "the lookup finds the labels that hold the text"

    timing = await timed(lookup, runs=20, warmups=3, record_property=record_property)
    assert timing.median <= LOOKUP_MEDIAN_MS, f"median {timing.median:.0f} ms of a lookup"


@pytest.mark.spec("rp-catalogue", "Search meets its budget", "a two-word search on the fixture")
@pytest.mark.skipif(
    SEARCH_MEDIAN_MS is None,
    reason="SEARCH_FIRST_MEDIAN_MS is unset: the lead writes in the first median measured",
)
async def test_a_search_across_every_class_keeps_its_first_median(
    catalogue: Served, record_property
):
    async def search() -> None:
        answer = await catalogue.http.get(
            f"{catalogue.tenant}/rp-search?text={SEARCH_TEXT.replace(' ', '%20')}",
            headers=catalogue.headers,
        )
        assert answer.status_code == 200, answer.text
        assert answer.json()["items"], "the search finds the descriptions that hold the words"

    timing = await timed(search, runs=20, warmups=3, record_property=record_property)
    assert SEARCH_MEDIAN_MS is not None
    assert timing.median <= SEARCH_MEDIAN_MS, f"median {timing.median:.0f} ms of a search"


# search-in-list-screens RISK-1: a text match over two slots costs at most twice a contains on one.
# The bound is assumed. Measured (lead, 2026-12-20, shared dev machine under load, 20 runs after 3
# warm-ups, a page of 100): `q` over label and description 643.9 ms median, 886.5 ms p95;
# `label~` 614.4 ms median, 930.2 ms p95; ratio 1.05.
TEXT_MATCH_MAX_RATIO = 2.0


@pytest.mark.spec("rp-service-api", "A listing matches a text in any of several string slots")
async def test_a_text_match_over_two_slots_costs_at_most_twice_a_contains_on_one(
    books: Served, record_property
):
    """A page of 100 of ``books``: ``q`` over label and description against ``label~``."""

    def getting(query: str) -> Callable[[], Awaitable[None]]:
        async def page() -> None:
            answer = await books.http.get(
                f"{books.tenant}/books?{query}&limit={PAGE}", headers=books.headers
            )
            assert answer.status_code == 200, answer.text
            assert len(answer.json()["items"]) == PAGE, "the page holds 100 books"

        return page

    text = LOOKUP_TEXT
    text_match = await timed(
        getting(f"q={text}&q_in=label,description"),
        20,
        3,
        lambda k, v: record_property(f"q_{k}", v),
    )
    contains = await timed(
        getting(f"label~={text}"), 20, 3, lambda k, v: record_property(f"contains_{k}", v)
    )
    assert text_match.median <= TEXT_MATCH_MAX_RATIO * contains.median, (
        f"q median {text_match.median:.0f} ms, label~ median {contains.median:.0f} ms"
    )
