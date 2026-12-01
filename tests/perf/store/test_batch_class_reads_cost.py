"""What the extra class read of a batch of replaces costs on Fuseki (batch-class-reads PD-2, DEC-2).

The toy library is served over a real Fuseki. A replace on ``/magazines`` (a class with a subclass)
reads each stored graph once more to learn the class it holds; a replace on ``/books`` (no
subclass) does not. For N in (1, 10, 100) the test stores N magazines and N books, then runs 5
rounds, the two routes alternating (the first one swaps each round), each round replacing every
aggregate under the version the previous round answered. It times only the batch request.

The ratio of a N is the median batch time on magazines over the median on books. The table is
printed (``-s``) and written to ``temp/batch-class-reads-measurement.txt``. The ratio at N = 100
may be at most ``RATIO_BUDGET`` (DEC-2: 1.25); N = 1 and N = 10 are recorded only.
"""

import statistics
import time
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

SIZES = (1, 10, 100)
ROUNDS = 5
RATIO_BUDGET = 1.25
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


def table(rows: list[tuple[int, float, float]]) -> str:
    lines = [f"{'N':>5} {'median magazines s':>20} {'median books s':>16} {'ratio':>7}"]
    lines += [f"{n:>5} {m:>20.4f} {b:>16.4f} {m / b:>7.2f}" for n, m, b in rows]
    return "\n".join(lines)


@pytest.mark.slow
@pytest.mark.timeout(600)  # about 100 s idle; 30 batches up to N = 100 overrun 120 s under load
async def test_a_batch_of_replaces_on_a_family_route_costs_at_most_a_quarter_more_than_on_a_plain_one(
    scene: Scene,
):
    rows: list[tuple[int, float, float]] = []
    for size in SIZES:
        held = {
            "magazines": await stored(scene, "magazines", size),
            "books": await stored(scene, "books", size),
        }
        times: dict[str, list[float]] = {"magazines": [], "books": []}
        for round_ in range(ROUNDS):
            routes = ("magazines", "books") if round_ % 2 == 0 else ("books", "magazines")
            for route in routes:
                times[route].append(await timed_batch(scene, route, held[route], round_))
        rows.append(
            (size, statistics.median(times["magazines"]), statistics.median(times["books"]))
        )
    report = table(rows)
    print(f"\nbatch-class-reads: median of {ROUNDS} rounds per batch of N replaces\n{report}")
    MEASUREMENT.parent.mkdir(exist_ok=True)
    MEASUREMENT.write_text(report + "\n")
    size, magazines, books = next(row for row in rows if row[0] == ASSERTED_SIZE)
    ratio = magazines / books
    assert ratio <= RATIO_BUDGET, (
        f"batch of {size} replaces: magazines {magazines:.4f} s, books {books:.4f} s, "
        f"ratio {ratio:.2f} over the budget {RATIO_BUDGET}\n{report}"
    )
