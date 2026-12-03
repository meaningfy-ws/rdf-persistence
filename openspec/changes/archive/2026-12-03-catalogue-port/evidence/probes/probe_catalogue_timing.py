"""Probe (catalogue-port, DEC-10, Q-20): the timings (a) to (h) of design.md#spike.

Usage: uv run python probe_catalogue_timing.py <results.json>
Starts the Fuseki test containers (the vendored image, `make fuseki-image` loads it), writes the
1,226-aggregate catalogue of tests/perf/store/catalogue_fixture.py, times each measurement (3
warm-ups, then 20 runs; median and p95 by nearest rank), and writes the table as JSON. (h) is for
comparison only: any failure of it is recorded as skipped with its error and the rest goes on.
"""

import asyncio
import json
import statistics
import sys
import inspect
import time
from collections.abc import Callable
from contextlib import ExitStack, asynccontextmanager, contextmanager
from math import ceil
from pathlib import Path

import httpx
from rdflib import RDF, Graph, Literal, URIRef

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))

from rdf_persistence import FusekiStore  # noqa: E402
from rdf_persistence.core.domain.generated.rp_core import RegistryKind  # noqa: E402
from rdf_persistence.persistence.services import jsonld  # noqa: E402
from rdf_persistence.persistence.services.generated.rp_persistence_services import (  # noqa: E402
    ListPlan,
)
from rdf_persistence.persistence.services.listing import listing_query  # noqa: E402
from rdf_persistence.schema.services import vocabulary as v  # noqa: E402
from rdf_persistence.testkit.bootstrap import environment  # noqa: E402
from rdf_persistence.testkit.containers.fixtures import (  # noqa: E402
    FUSEKI,
    FUSEKI_B,
    _fuseki_answering,
)
from rdf_persistence.testkit.reaper import stack_name  # noqa: E402
from tests.perf.store import catalogue_fixture as fx  # noqa: E402

LIBRARY = ROOT / "tests/fixtures/library/domain/generated"
CONTEXT = json.loads((LIBRARY / "context.jsonld").read_text(encoding="utf-8"))["@context"]
BOOK_FRAME = {**json.loads((LIBRARY / "Book.frame.jsonld").read_text()), "@context": CONTEXT}
SUMMARY_FRAME = {
    "@context": CONTEXT,
    "@omitGraph": True,
    "@embed": "@never",
    "@omitDefault": True,
    "@type": ["Book", "Pamphlet", "Magazine", "Author"],
}
WARMUPS, RUNS, PAGE_WALK = 3, 20, 200
HIDDEN = "https://example.org/hidden"
TEXTS = ("d", "dun", "chronicl")  # 1, 3 and 8 characters; the labels are "Dune Chronicle 0001"
SUMMARY_SLOTS = (fx.LABEL, fx.WRITTEN_BY)
MARKED = (fx.DESCRIPTION, fx.CODE)
NATIVE = {"useNativeTypes": True}
DATABASE, TEXT_DATABASE = "catalogue", "catalogue-text"


def iri(node: URIRef) -> str:
    return f"<{node}>"


def values(nodes: list[URIRef] | tuple[URIRef, ...]) -> str:
    return " ".join(iri(n) for n in nodes)


ALL_TYPES = [cls for _, cls, _ in fx.CLASSES]
MATCHING = f"""
  GRAPH {iri(fx.REGISTRY)} {{ ?graph {iri(v.REGISTRY_KIND)} {iri(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ;
                                    {iri(v.REGISTRY_OWNED_BY)} ?root }}
  GRAPH ?graph {{ ?root a ?type . VALUES ?type {{ {values(ALL_TYPES)} }} }}
  FILTER (?graph NOT IN ({iri(URIRef(HIDDEN))}))
"""


def summary_select(limit: int, after: str | None = None, total: bool = False) -> str:
    """The summary page: one row per statement of the page's roots, the page cut by keyset."""
    keyset = f'FILTER (?root_key > "{after}")' if after else ""
    page = f"""{{ {{ SELECT DISTINCT ?root ?graph ?root_key WHERE {{ {MATCHING}
        BIND (STR(?root) AS ?root_key) {keyset} }} ORDER BY ASC(?root_key) LIMIT {limit} OFFSET 0 }}
      GRAPH ?graph {{ {{ ?root a ?type }} UNION {{ ?root ?p ?o VALUES ?p {{ {values(SUMMARY_SLOTS)} }} }} }} }}"""
    count = (
        f"{{ SELECT (COUNT(DISTINCT ?root) AS ?total) WHERE {{ {MATCHING} }} }} UNION" if total else ""
    )
    return f"SELECT DISTINCT ?total ?root ?root_key ?type ?p ?o WHERE {{ {count} {page} }} ORDER BY ASC(?root_key)"


def count_with_keyset(after: str) -> str:
    return f"""SELECT (COUNT(DISTINCT ?root) AS ?total) WHERE {{ {MATCHING}
      BIND (STR(?root) AS ?root_key) FILTER (?root_key > "{after}") }}"""


def lookup_select(text: str, types: list[URIRef], marked: bool, limit: int = 10) -> str:
    """The lookup design.md gives: rank per root, best wins; the candidate IRIs of the text first."""
    low = text.lower()
    rows = [(t, fx.LABEL, "label") for t in types]
    if marked:
        rows += [(t, p, "marked") for t in types for p in MARKED]
    table = " ".join(f'({iri(t)} {iri(p)} "{kind}")' for t, p, kind in rows)
    labels = " ".join(f"({iri(t)} {iri(fx.LABEL)})" for t in types)
    candidates = values([URIRef(f"{fx.TENANT}/{path}/{text}") for path, cls, _ in fx.CLASSES if cls in types])
    return f"""SELECT ?root ?best ?key ?root_key WHERE {{
  {{ SELECT ?root (MIN(?rank) AS ?best) (MIN(?k) AS ?key) WHERE {{
    {MATCHING.replace(values(ALL_TYPES), values(types))}
    {{ VALUES ?root {{ {candidates} }} BIND (0 AS ?rank) }}
    UNION
    {{ GRAPH ?graph {{ ?root a ?type ; ?p ?value }} VALUES (?type ?p ?kind) {{ {table} }}
      BIND (LCASE(STR(?value)) AS ?v) FILTER (CONTAINS(?v, "{low}"))
      BIND (IF(?kind = "marked", 4, IF(?v = "{low}", 1, IF(STRSTARTS(?v, "{low}"), 2, 3))) AS ?rank) }}
    OPTIONAL {{ GRAPH ?graph {{ ?root ?lp ?l }} VALUES (?type ?lp) {{ {labels} }} BIND (LCASE(STR(?l)) AS ?k) }}
  }} GROUP BY ?root }}
  BIND (STR(?root) AS ?root_key) BIND (!BOUND(?key) AS ?key_absent)
}} ORDER BY ASC(?best) ASC(?key_absent) ASC(?key) ASC(?root_key) LIMIT {limit}"""


def label_read(hits: list[URIRef]) -> str:
    """The second read of lookup (D-17): the label slot of the hits, framed once after it."""
    return f"""SELECT DISTINCT ?root ?type ?p ?o WHERE {{
  GRAPH {iri(fx.REGISTRY)} {{ ?graph {iri(v.REGISTRY_KIND)} {iri(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE])} ;
                                    {iri(v.REGISTRY_OWNED_BY)} ?root }}
  VALUES ?root {{ {values(hits)} }}
  GRAPH ?graph {{ {{ ?root a ?type }} UNION {{ ?root ?p ?o VALUES ?p {{ {iri(fx.LABEL)} }} }} }} }}"""


def graph_of(rows) -> Graph:
    """The statements the rows of a summary read carry, as the graph one frame takes."""
    graph = Graph()
    for row in rows:
        if row.root is None:
            continue
        graph.add((row.root, row.p, row.o) if row.p is not None else (row.root, RDF.type, row.type))
    return graph


def frame(graph: Graph, shape: dict) -> object:
    expanded = jsonld.from_rdf(jsonld.dataset_of(graph), NATIVE)
    return jsonld.frame(expanded, shape, jsonld.LOADER)


class Stat:
    def __init__(self, label: str, samples: list[float]) -> None:
        ordered = sorted(samples)
        self.label = label
        self.median = statistics.median(ordered) * 1000
        self.p95 = ordered[ceil(0.95 * len(ordered)) - 1] * 1000

    def row(self) -> dict:
        return {"label": self.label, "median_ms": round(self.median, 1), "p95_ms": round(self.p95, 1)}


async def call(run: Callable[[int], object], i: int) -> None:
    result = run(i)
    if inspect.isawaitable(result):
        await result


async def timed(label: str, run: Callable[[int], object]) -> Stat:
    """3 warm-ups then 20 runs of ``run(i)``, a function or a coroutine function, each in seconds."""
    for i in range(WARMUPS):
        await call(run, i)
    samples = []
    for i in range(RUNS):
        started = time.perf_counter()
        await call(run, i)
        samples.append(time.perf_counter() - started)
    stat = Stat(label, samples)
    print(f"{label}: median {stat.median:.1f} ms, p95 {stat.p95:.1f} ms", flush=True)
    return stat


@contextmanager
def containers():
    """The first Fuseki, and a function that starts the second one on demand."""
    answering = contextmanager(_fuseki_answering)
    with ExitStack() as stack:
        stack.enter_context(environment(COMPOSE_PROJECT_NAME=stack_name()))
        first = stack.enter_context(answering(FUSEKI, "RP_FUSEKI_PORT"))
        yield first, lambda: stack.enter_context(answering(FUSEKI_B, "RP_FUSEKI_B_PORT"))


@asynccontextmanager
async def client(server):
    async with FusekiStore(server.url, server.user, server.password) as store:
        yield store


def rows_of(result) -> list:
    return list(result)


async def measure_store(store: FusekiStore, catalogue: list[fx.Entry]) -> list[Stat]:
    stats: list[Stat] = []
    keys = sorted(str(e.root) for e in catalogue)
    books = [e for e in catalogue if e.type == fx.BOOK]

    def plan(limit: int) -> str:
        return listing_query(
            fx.REGISTRY,
            ListPlan(target=str(fx.BOOK), targets=[str(t) for t in ALL_TYPES], limit=limit, offset=0),
        )

    async def construct(limit: int):
        query = plan(100).replace("LIMIT 100", f"LIMIT {limit}")
        return await store.query(DATABASE, query)

    stats.append(await timed("a1 today's CONSTRUCT, 100 items", lambda i: construct(100)))
    stats.append(await timed("a2 today's CONSTRUCT, all 1226 items", lambda i: construct(fx.TOTAL)))

    stats.append(
        await timed(
            "b framing of one full item (Book frame)", lambda i: frame(books[i].graph, BOOK_FRAME)
        )
    )

    async def summary(limit: int):
        return rows_of(await store.query(DATABASE, summary_select(limit, total=True)))

    stats.append(await timed("c1 summary SELECT, page of 100 (with total)", lambda i: summary(100)))
    stats.append(await timed("c2 summary SELECT, all 1226 (with total)", lambda i: summary(fx.TOTAL)))

    for limit in (100, 200):
        rows = rows_of(await store.query(DATABASE, summary_select(limit, total=True)))
        graph = graph_of(rows)
        stats.append(
            await timed(f"d one frame of a summary page of {limit}", lambda i, g=graph: frame(g, SUMMARY_FRAME))
        )

    async def page_100():
        rows = rows_of(await store.query(DATABASE, summary_select(100, total=True)))
        frame(graph_of(rows), SUMMARY_FRAME)

    stats.append(await timed("cd summary page of 100: SELECT + frame (DEC-9, 300 ms p95)", lambda i: page_100()))
    await measure_lookup(store, stats)

    async def count(i: int):
        return await store.query(DATABASE, count_with_keyset(keys[len(keys) // 2]))

    stats.append(await timed("f count with a keyset filter", count))

    async def walk(i: int):
        after, seen = None, 0
        while True:
            rows = rows_of(await store.query(DATABASE, summary_select(PAGE_WALK + 1, after)))
            roots = sorted({str(r.root) for r in rows})
            page = roots[:PAGE_WALK]
            wanted = set(page)
            keep = [r for r in rows if str(r.root) in wanted]
            frame(graph_of(keep), SUMMARY_FRAME)
            seen += len(page)
            if len(roots) <= PAGE_WALK:
                return seen
            after = page[-1]

    seen = await walk(0)
    assert seen == fx.TOTAL, f"the walk met {seen} of {fx.TOTAL}"
    stats.append(await timed("g full keyset walk of 1226, pages of 200, framed, no COUNT (DEC-9, 1 s p95)", walk))
    return stats


async def lookup_pair(store: FusekiStore, database: str, text: str, types: list[URIRef], marked: bool):
    """Lookup's two reads together (D-14, D-17): the hits, then their label slot framed once."""
    hits = [row.root for row in await store.query(database, lookup_select(text, types, marked))]
    if hits:
        rows = rows_of(await store.query(database, label_read(hits)))
        frame(graph_of(rows), SUMMARY_FRAME)
    return hits


async def measure_lookup(store: FusekiStore, stats: list[Stat]) -> None:
    scopes = {"every class": ALL_TYPES, "one class": [fx.BOOK]}
    for scope, types in scopes.items():
        for marked in (False, True):
            for text in TEXTS:
                label = f"e lookup '{text}' ({len(text)} ch), {scope}, {'labels+marked' if marked else 'labels only'}, two reads"
                stats.append(await timed(label, lambda i, t=text, ty=types, m=marked: lookup_pair(store, DATABASE, t, ty, m)))


# -- (h) jena-text, for comparison only ------------------------------------------------------------


def text_query(field: URIRef, text: str, prefix: bool) -> str:
    pattern = f"{text}*" if prefix else text
    return f"""SELECT DISTINCT ?s WHERE {{ (?s ?score) <http://jena.apache.org/text#query> ({iri(field)} "{pattern}") }}"""


def contains_hits(catalogue: list[fx.Entry], field: URIRef, text: str) -> set[str]:
    low = text.lower()
    return {
        str(e.root)
        for e in catalogue
        for o in e.graph.objects(e.root, field)
        if isinstance(o, Literal) and low in str(o).lower()
    }


async def measure_text(server, catalogue: list[fx.Entry]) -> tuple[list[Stat], list[str]]:
    stats: list[Stat] = []
    notes: list[str] = []
    assembler = (Path(__file__).parent / "fuseki-text.ttl").read_bytes()
    async with httpx.AsyncClient(base_url=server.url, auth=(server.user, server.password), timeout=120) as http:
        answer = await http.post(
            "/$/datasets", content=assembler, headers={"Content-Type": "text/turtle"}
        )
        if not answer.is_success:
            raise RuntimeError(f"the admin answered {answer.status_code}: {answer.text[:400]}")
    async with client(server) as store:
        await store.import_quads(TEXT_DATABASE, fx.dataset(catalogue).serialize(format="nquads").encode())
        smoke = {str(r.s) for r in await store.query(TEXT_DATABASE, text_query(fx.LABEL, "dun", False))}
        assert smoke, "the smoke test: jena-text answered no hit for a label of the fixture"
        for field in (fx.LABEL, *MARKED):
            for text in TEXTS:
                for prefix in (False, True):
                    mode = "prefix" if prefix else "token"
                    query = text_query(field, text, prefix)
                    hits = {str(r.s) for r in await store.query(TEXT_DATABASE, query)}
                    expected = contains_hits(catalogue, field, text)
                    missed, extra = len(expected - hits), len(hits - expected)
                    notes.append(f"h {field.split('/')[-1].split('#')[-1]} '{text}' {mode}: {len(hits)} hits, contains {len(expected)}, missed {missed}, extra {extra}")
                    label = f"h jena-text {field.split('/')[-1]} '{text}' {mode}"
                    stats.append(await timed(label, lambda i, q=query: store.query(TEXT_DATABASE, q)))
    return stats, notes


async def main(out: Path) -> None:
    catalogue = fx.entries()
    assert len(catalogue) == fx.TOTAL
    report: dict = {"results": [], "notes": []}
    with containers() as (server, second):
        async with client(server) as store:
            await fx.load(store, DATABASE, catalogue)
            report["results"] = [s.row() for s in await measure_store(store, catalogue)]
        try:
            report["results"] += [s.row() for s in (await run_text(second(), catalogue, report))]
        except Exception as error:  # (h) is comparison only: any failure skips it
            report["h_skipped"] = f"{type(error).__name__}: {error}"
            print("h skipped:", report["h_skipped"], flush=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")


async def run_text(server, catalogue, report) -> list[Stat]:
    stats, notes = await measure_text(server, catalogue)
    report["notes"] = notes
    return stats


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
