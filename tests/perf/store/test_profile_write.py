"""#1052 under load: what a book write costs by size, on Fuseki and on the fake store (performance-assessment D-1, D-3 rows W and W-phase).

Runs per D-2: one 1-chapter write as the warm-up, then 5 timed writes (1,000 chapters: one). Run one
file at a time with ``-s``; the lead takes the large sizes.
"""

import cProfile
import io
import pstats
from collections.abc import AsyncIterator

import httpx
import pytest

from rdf_persistence import FusekiStore
from rdf_persistence.api import ToolkitSettings
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from tests.perf.store.profile_support import book_of, timed
from tests.toy_service import ADA, TENANT_BODY, ToyService, drop_databases, unique_prefix

pytestmark = [
    pytest.mark.slow,
    pytest.mark.spec(none="design decision D-1"),
]

SIZES = (1, 10, 100, 1000)
PROFILE_ROWS = 25


@pytest.fixture(params=["fuseki", "fake"])
async def served(
    request: pytest.FixtureRequest, store: FusekiStore
) -> AsyncIterator[tuple[str, ToyService, httpx.AsyncClient]]:
    """The toy service on Fuseki (databases dropped afterwards) or on the fake store."""
    # A relay round on its timer would add queries to the timed writes; commits still wake it.
    toolkit = ToolkitSettings(events=EventSettings(relay_interval_seconds=3600))
    fake = request.param == "fake"
    prefix = unique_prefix()
    service = (
        ToyService(toolkit=toolkit) if fake else ToyService(store, prefix=prefix, toolkit=toolkit)
    )
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield request.param, service, http
    if not fake:
        await drop_databases(store, prefix)


async def a_tenant_path(http: httpx.AsyncClient, headers: dict[str, str]) -> str:
    made = await http.post("/libraries", json=TENANT_BODY, headers=headers)
    assert made.status_code == 201, made.text
    return made.headers["location"]


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("size", [pytest.param(n, id=f"n{n}") for n in SIZES])
async def test_a_book_write(served, size: int, record_property):
    kind, service, http = served
    headers = service.bearer(ADA)
    path = await a_tenant_path(http, headers)
    warm = await http.post(f"{path}/books", json=book_of(1), headers=headers)
    assert warm.status_code == 201, warm.text
    body = book_of(size)

    async def write() -> None:
        answer = await http.post(f"{path}/books", json=body, headers=headers)
        assert answer.status_code == 201, answer.text

    runs = 1 if size >= 1000 else 5
    timing = await timed(write, runs, 0, record_property)
    print(
        f"write store={kind} size={size} runs={runs} "
        f"median_ms={timing.median:.1f} p95_ms={timing.p95:.1f}"
    )


@pytest.mark.slow
@pytest.mark.timeout(600)
@pytest.mark.parametrize("size", [pytest.param(n, id=f"n{n}") for n in (100, 1000)])
async def test_where_a_book_write_spends_its_time(store: FusekiStore, size: int):
    """One write on Fuseki under ``cProfile``, after the warm-up; its times are no figure (D-3)."""
    prefix = unique_prefix()
    toolkit = ToolkitSettings(events=EventSettings(relay_interval_seconds=3600))
    service = ToyService(store, prefix=prefix, toolkit=toolkit)
    try:
        async with service.app.router.lifespan_context(service.app), service.client() as http:
            headers = service.bearer(ADA)
            path = await a_tenant_path(http, headers)
            warm = await http.post(f"{path}/books", json=book_of(1), headers=headers)
            assert warm.status_code == 201, warm.text
            profile = cProfile.Profile()
            profile.enable()
            answer = await http.post(f"{path}/books", json=book_of(size), headers=headers)
            profile.disable()
            assert answer.status_code == 201, answer.text
    finally:
        await drop_databases(store, prefix)
    out = io.StringIO()
    pstats.Stats(profile, stream=out).sort_stats("cumulative").print_stats(PROFILE_ROWS)
    print(
        f"write-profile store=fuseki size={size} top={PROFILE_ROWS} by cumulative time\n{out.getvalue()}"
    )
