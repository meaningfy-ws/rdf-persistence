"""Probe (search, D-8, DEC-12): the query time of lookup and search at 1,226 and 12,260 aggregates.

Usage: uv run --all-extras python probe_search_timing.py <results.json>
Starts the Fuseki test container (the vendored image, `make fuseki-image` loads it), and for each of
the scales 1 and 10 of tests/perf/store/catalogue_fixture.py seeds its own database, times each row
(3 warm-ups, then 20 runs; median and p95 by nearest rank) and drops the database. It calls
`SparqlCatalogue.lookup` and `SparqlCatalogue.search` directly through a `FusekiStore`: no HTTP, no
framing, query time only. The plans are built as `Lookups.plan` and `Searches.find` build them (the
label slot of every class, and the description as the marked slot of the classes that mark it); a
lookup's candidates are left empty (the fixture's ids are not the texts looked up). Run once by the
lead, on an idle machine; the results go to evidence/search-timing.md.
"""

import asyncio
import json
import statistics
import sys
import time
from collections.abc import Awaitable, Callable
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from math import ceil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))

from rdf_persistence import FusekiStore  # noqa: E402
from rdf_persistence.persistence.services.generated.rp_persistence_services import (  # noqa: E402
    LookupKind,
    LookupPlan,
    LookupRow,
    SearchPlan,
)
from rdf_persistence.persistence.services.sparql_catalogue import SparqlCatalogue  # noqa: E402
from rdf_persistence.testkit.bootstrap import environment  # noqa: E402
from rdf_persistence.testkit.containers.fixtures import FUSEKI, _fuseki_answering  # noqa: E402
from rdf_persistence.testkit.reaper import stack_name  # noqa: E402
from tests.perf.store import catalogue_fixture as fx  # noqa: E402

WARMUPS, RUNS, LIMIT = 3, 20, 20
SCALES = (1, 10)
DATABASE = "search-timing"
MARKED_CLASSES = (fx.BOOK, fx.PAMPHLET)  # the classes whose description is a search slot
# (kind, text, language): the rows of D-8.
ROWS = (
    ("lookup", "d", None),
    ("lookup", "dun", None),
    ("search", "desert", None),
    ("search", "desert planet", None),
    ("search", "long description catalogue entry", None),
    ("search", "desert planet", "en"),
)


@dataclass(frozen=True)
class Stat:
    """The samples of one row, in milliseconds."""

    label: str
    samples: list[float]

    def row(self) -> dict:
        ordered = sorted(self.samples)
        return {
            "label": self.label,
            "median_ms": round(statistics.median(ordered), 1),
            "p95_ms": round(ordered[ceil(0.95 * len(ordered)) - 1], 1),
        }


def rows() -> list[LookupRow]:
    """The label slot of every class, and the description of those that mark it."""
    found = [
        LookupRow(class_iri=str(cls), row_predicate=str(fx.LABEL), row_kind=LookupKind.LABEL)
        for _, cls, _ in fx.CLASSES
    ]
    found += [
        LookupRow(class_iri=str(cls), row_predicate=str(fx.DESCRIPTION), row_kind=LookupKind.MARKED)
        for cls in MARKED_CLASSES
    ]
    return found


async def timed(label: str, run: Callable[[], Awaitable[object]]) -> Stat:
    """3 warm-ups then 20 timed runs of ``run``."""
    for _ in range(WARMUPS):
        await run()
    samples = []
    for _ in range(RUNS):
        started = time.perf_counter()
        await run()
        samples.append((time.perf_counter() - started) * 1000)
    stat = Stat(label, samples)
    print(f"{label}: {stat.row()}", flush=True)
    return stat


def runner(catalogue: SparqlCatalogue, kind: str, text: str, lang: str | None):
    """The call of one row, its plan built once."""
    types = [str(cls) for _, cls, _ in fx.CLASSES]
    if kind == "lookup":
        lookup = LookupPlan(
            lookup_text=text, types=types, candidates=[], rows=rows(), hidden_graphs=[], limit=LIMIT
        )
        return lambda: catalogue.lookup(lookup)
    search = SearchPlan(
        search_words=text.split(),
        types=types,
        rows=rows(),
        search_language=lang,
        hidden_graphs=[],
        limit=LIMIT,
        offset=0,
    )
    return lambda: catalogue.search(search)


async def measure(store: FusekiStore, scale: int) -> list[dict]:
    """Seed a database at ``scale``, time every row, drop the database."""
    entries = fx.entries(scale=scale)
    await fx.load(store, DATABASE, entries)
    try:
        catalogue = SparqlCatalogue(store, DATABASE, fx.REGISTRY)
        found = []
        for kind, text, lang in ROWS:
            suffix = f" lang={lang}" if lang else ""
            label = f"{kind} '{text}'{suffix} at {len(entries)}"
            found.append((await timed(label, runner(catalogue, kind, text, lang))).row())
        return found
    finally:
        await store.drop_dataset(DATABASE)


@contextmanager
def container():
    """The Fuseki test container, under its own stack name."""
    answering = contextmanager(_fuseki_answering)
    with ExitStack() as stack:
        stack.enter_context(environment(COMPOSE_PROJECT_NAME=stack_name()))
        yield stack.enter_context(answering(FUSEKI, "RP_FUSEKI_PORT"))


async def main(out: Path) -> None:
    report: dict = {"results": []}
    with container() as server:
        async with FusekiStore(server.url, server.user, server.password) as store:
            for scale in SCALES:
                report["results"] += await measure(store, scale)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
