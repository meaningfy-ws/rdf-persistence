"""What the extra class read of a batch of replaces costs on Fuseki (batch-class-reads PD-2, DEC-2).

The toy library is served over a real Fuseki. A replace on ``/magazines`` (a class with a subclass)
reads each stored graph once more to learn the class it holds; a replace on ``/books`` (no
subclass) does not. For N in (1, 10, 100) the test stores N magazines and N books, then runs 1
warm-up round (discarded) and 5 measured rounds, the two routes alternating (the first one swaps
each round, the warm-up included), each round replacing every aggregate under the version the
previous round answered. It times only the batch request.

The ratio at each N is the median batch time on magazines over the median on books. The table (the 5
per-round times, the median and the ratio per N) is written to
``temp/batch-class-reads-measurement.txt`` and carried by the failure message; it is not printed.
The ratio at N = 100 is asserted at ``RATIO_BOUND`` (1.35). ``BUILD_TRIGGER`` (1.25, DEC-2) is the
build trigger: a ratio between the two passes with a warning and means run again, then ask the
owner (PD-3). N = 1 and N = 10 are recorded only.
"""

import statistics
import time
import warnings
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pytest

from rdf_persistence import FusekiStore
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import WriteBatchResult
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, ToyService, drop_databases, unique_prefix

pytestmark = pytest.mark.spec("rp-service-api", confidence="medium")

SIZES = (1, 10, 100)
WARM_UP = 1
ROUNDS = 5
BUILD_TRIGGER = 1.25
RATIO_BOUND = 1.35
ASSERTED_SIZE = 100
MEASUREMENT = Path(__file__).parents[3] / "temp" / "batch-class-reads-measurement.txt"
BOOK = {key: value for key, value in DUNE_BODY.items() if key != "chapters"}
BODY = {  # a magazine holds only the described slots; a book adds two (RISK-2: similar size)
    "magazines": {key: BOOK[key] for key in ("label", "description")},
    "books": BOOK,
}


@dataclass
class Stored:
    """An aggregate of a route, with the ``If-Match`` value its next replace takes."""

    iri: str
    tag: str


@pytest.fixture
async def scene(store: FusekiStore) -> AsyncIterator[Scene]:
    prefix = unique_prefix()
    service = ToyService(store, prefix=prefix)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield await Scene.set_up(service, http)
    await drop_databases(store, prefix)


async def stored(scene: Scene, route: str, count: int) -> list[Stored]:
    """``count`` aggregates created under ``route``, each with the ETag its creation answered."""
    made: list[Stored] = []
    for number in range(count):
        response = await scene.http.post(
            f"{scene.tenant}/{route}",
            json={**BODY[route], "label": f"{route} {number}"},
            headers=scene.headers("ada"),
        )
        assert response.status_code == 201, response.text
        made.append(Stored(response.json()["id"], response.headers["etag"]))
    return made


async def timed_batch(scene: Scene, route: str, held: list[Stored], round_: int) -> float:
    """Seconds of one batch replacing every aggregate of ``held``; ``held`` takes the answered versions."""
    operations: list[dict[str, Any]] = [
        {
            "method": "PUT",
            "rp_path": route,
            "id": one.iri.rsplit("/", 1)[1],
            "if_match": one.tag,
            "body": {**BODY[route], "id": one.iri, "label": f"{route} round {round_}"},
        }
        for one in held
    ]
    started = time.perf_counter()
    response: httpx.Response = await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        json={"operations": operations},
        headers=scene.headers("ada"),
    )
    elapsed = time.perf_counter() - started
    assert response.status_code == 200, f"{route} batch of {len(held)}: {response.text}"
    results = WriteBatchResult.model_validate(response.json()).results
    assert [result.iri for result in results] == [one.iri for one in held], "answered in order"
    for one, result in zip(held, results, strict=True):
        one.tag = f'"{result.version}"'
    return elapsed


def table(rows: list[tuple[int, list[float], list[float]]]) -> str:
    """Per N and route the measured round times and their median; the ratio on the magazines row."""
    head = "".join(f"{f'r{number}':>8}" for number in range(1, ROUNDS + 1))
    lines = [f"{'N':>5} {'route':<10}{head} {'median':>8} {'ratio':>7}"]
    for n, magazines, books in rows:
        ratio = statistics.median(magazines) / statistics.median(books)
        for route, times, shown in (("magazines", magazines, f"{ratio:.2f}"), ("books", books, "")):
            cells = "".join(f"{one:>8.4f}" for one in times)
            lines.append(f"{n:>5} {route:<10}{cells} {statistics.median(times):>8.4f} {shown:>7}")
    return "\n".join(lines)


@pytest.mark.slow
# 36 batches (6 rounds per size) up to N = 100 overrun pytest's 120 s under load; 217 s with 30
@pytest.mark.timeout(600)
async def test_a_batch_of_replaces_on_a_family_route_stays_within_the_pd3_bound(
    scene: Scene,
):
    rows: list[tuple[int, list[float], list[float]]] = []
    for size in SIZES:
        held = {
            "magazines": await stored(scene, "magazines", size),
            "books": await stored(scene, "books", size),
        }
        times: dict[str, list[float]] = {"magazines": [], "books": []}
        for round_ in range(WARM_UP + ROUNDS):
            routes = ("magazines", "books") if round_ % 2 == 0 else ("books", "magazines")
            for route in routes:
                elapsed = await timed_batch(scene, route, held[route], round_)
                if round_ >= WARM_UP:
                    times[route].append(elapsed)
        rows.append((size, times["magazines"], times["books"]))
    report = table(rows)
    MEASUREMENT.parent.mkdir(exist_ok=True)
    MEASUREMENT.write_text(
        f"batch-class-reads: per-round times (s), {WARM_UP} warm-up discarded, "
        f"median of {ROUNDS} rounds per batch of N replaces\n{report}\n"
    )
    size, magazine_times, book_times = next(row for row in rows if row[0] == ASSERTED_SIZE)
    magazines, books = statistics.median(magazine_times), statistics.median(book_times)
    ratio = magazines / books
    assert ratio <= RATIO_BOUND, (
        f"batch of {size} replaces: magazines {magazines:.4f} s, books {books:.4f} s, "
        f"ratio {ratio:.2f} over the bound {RATIO_BOUND}: build the up-front class read (batch-class-reads PD-3)\n{report}"
    )
    if ratio > BUILD_TRIGGER:
        warnings.warn(
            f"batch of {size} replaces: ratio {ratio:.2f} is between the trigger {BUILD_TRIGGER} "
            f"and the bound {RATIO_BOUND}: run again, then ask the owner (PD-3); see {MEASUREMENT}",
            stacklevel=1,
        )
