<!-- SECONDARY INPUT: the Oxigraph re-shape session of 2026-12-22 (the second session of that day).
     Never groomed. The EPIC (../proposal.md) is the shaped truth. The earlier session of the same
     day is in qa.md; the rounds of 2026-11-06 and 2026-11-12 are in seed.md. -->

# Q&A record for second-store, the Oxigraph re-shape, 2026-12-22

## Seeds, in the owner's words

1. "plan implementing oxygraph next as the second store, park graphdb work for now"
2. "add a mention that pyoxugraph implementation shall be used if it make sesnse or possible"
3. "revise the epcis and shape and plan"
4. Earlier in the session, on GraphDB: "we have partnershi with graph db, we will have trial
   licence".

## Inputs read

- This change as gated the same day: `../proposal.md` (DEC-1 to DEC-15), `design.md` and
  `tasks.md` (58 tasks, gate run 1 at 9.0), the three spec deltas, `qa.md`,
  `../evidence/clarity-gate.md`, `../evidence/decisions-log.md`. The gated PLAN stays in git at
  `eb4fb2537` (`develop`).
- Code on `develop` at `eb4fb2537`: `rdf_persistence/persistence/services/store.py`,
  `persistence/adapters/sparql_protocol.py`, `persistence/adapters/fuseki.py`,
  `testkit/fake_store.py`, `testkit/store_conformance.py`, `api/services/gated_sparql.py`,
  `tests/integration/conftest.py`, `tests/integration/store/test_query_within_fuseki.py`,
  `tests/e2e/world.py`, `pyproject.toml`, `uv.lock`, `rdf_persistence/__init__.py` (the lazy
  export table).
- Living specs: `rp-aggregate-store`, `rp-testkit` (`:18`), `rp-sparql-surface` (`:103`).
- Docs: `background/soa/angles/stores.adoc` (the store study), `architecture/index.adoc:334,563`.
- `openspec/roadmap.yaml`, `openspec/changes/README.md`; issue #1051 (open).

fit: extends `rp-aggregate-store` and `rp-testkit`; no new capability; no living requirement is
contradicted; the building block "Second store (Oxigraph, Virtuoso)" of the architecture page is
the planned home.

## Evidence on speed (named sources; none measured here)

- T. Garg, master's thesis, University of Freiburg, 2025
  (`ad-publications.cs.uni-freiburg.de/theses/Master_Tanmay_Garg_2025.pdf`), tables 2 to 7:
  seven engines, eight benchmarks, read-only, queries one at a time. GraphDB 11.0.0 (free) was
  faster than Jena 5.5.0 on all eight; Oxigraph 0.4.11 was the slowest of the three from 50
  million triples up, and that version had no query timeout.
- Small data: `open-triplestore` pull request 472 (Oxigraph 0.5.11 about eight times Fuseki on
  BSBM at 0.4 and 3.6 million triples; one `NOT EXISTS` query took 112 s); Comunica pull request
  10 (Oxigraph 0.5.13 on disk two to six times faster than Jena TDB2 on small WatDiv and BSBM,
  slower on LDBC).
- No published comparison of writes was found. Oxigraph's README makes no claim against Fuseki.
- So Oxigraph is chosen for being embedded (no server to run), not for speed.

## Facts measured in this session (pyoxigraph 0.5.13, in memory unless said)

Read-only probes, no file of the repository changed.

| Probe | Result |
|---|---|
| `Store.query` signature | no timeout and no cancel argument; `default_graph=` and `named_graphs=` restrict the dataset |
| An update of two operations whose second fails at run time (`CREATE GRAPH` of an existing graph; `LOAD` of a missing file) | raises (`RuntimeError`; `OSError`), and the first operation is not applied |
| `xsd:date` compared with `<` | true, as on Jena |
| `STRUUID()`, `NOW()`, `COALESCE`, a property path with `+`, `FILTER NOT EXISTS`, `langMatches` | all answer |
| A syntax error | `SyntaxError` |
| Results | `serialize(format=QueryResultsFormat.JSON)` for rows, `RdfFormat.TURTLE` for a construction; rows are produced lazily (first row at once), an aggregate is not (2 s inside one call) |
| A query in a worker thread | the main thread kept running (198 ticks of 10 ms in 2.05 s): the GIL is released |
| `DROP SILENT GRAPH <g> ; INSERT DATA { GRAPH <g> {…} }` | replaces the graph in one request |
| On disk: a second `Store(path)` in the same process | `OSError`, "lock hold by current process" |
| On disk: reopen after the first object is collected | works, the data is there |
| No `close()`, no context manager, no Python-level transaction | read from the class |
| `pyoxigraph` in `uv.lock` | 0.5.13, required by `linkml-runtime==1.12.1`, which is a base dependency: every install has it already |

Not measured, left to delivery: two guarded writers at once on an on-disk store without the
adapter's lock; dropping a directory while a query still holds its store; memory and file
handles of many open stores.

## Questions and answers

**Q1** (asked 2026-12-22). Oxigraph has no datasets, and DEC-6 refused every mapping of tenants
onto such a store. Which mapping: (1a) the embedded library, one store directory per database,
inside the service; (1b) one Oxigraph server per tenant; (2) a graph prefix per tenant in one
store; (3) one tenant per deployment?
**A1.** "add a mention that pyoxugraph implementation shall be used if it make sesnse or possible".
Read as (1a). **A-1 (assumed):** the owner means one embedded store directory per database.

**Q2** (asked 2026-12-22). The gated PLAN also streams dump and restore (#1051, old DEC-12). Keep
it in this EPIC, or split it off? Recommended: split, so this EPIC is Oxigraph only.
**A2.** Not answered; the owner said "revise the epcis and shape and plan". **A-2 (assumed):**
split. Streaming becomes the parked EPIC `streamed-dump-restore`; GraphDB becomes the parked EPIC
`graphdb-store`.

## Assumptions sent to the owner in the closing round

- **A-1** One embedded store directory per database (above).
- **A-2** Streaming and GraphDB each become a parked EPIC (above).
- **A-3** The capability descriptor leaves this EPIC and goes with `graphdb-store`: Fuseki and the
  Oxigraph adapter would both declare all four capabilities true, so here it would refuse nothing.
- **A-4** `query_within`'s time limit on Oxigraph is best effort: the caller is refused on time,
  the query may run on in its thread, and at most a fixed number of such queries run at once.
- **A-5** `pyoxigraph` becomes a declared dependency of the package (`>=0.5.13,<0.6`), not an
  extra: it is installed already through `linkml-runtime`.
- **A-6** One service process per store directory: a second worker or replica on the same
  directory is refused. Accepted as the meaning of "embedded".
- **A-7** `put_graph` on Oxigraph is one update request written by the adapter (the library has
  no other atomic replace), the one exception to "an adapter builds no SPARQL".
- **A-8** Resume conditions: `graphdb-store` when the owner un-parks it (the trial licence in
  hand); `streamed-dump-restore` when the owner schedules #1051.

**Closing round, answered 2026-12-22.** The owner: "yes to all, commit and open the draft PR".
A-1 to A-8 are confirmed, the new invariant (a database is listed only while whole; a name never
leaves the root) is confirmed, and the risks RISK-1 to RISK-10 of `../design.md` are accepted.

## Test scenarios the EPIC must prove (from the gated PLAN, kept)

The conformance suite; every integration test on the shared `store` fixture on both stores; two
writers on one version; tenants apart, swept and deleted with Oxigraph as a named store; a dump
from one store restored onto the other; a hostile restore; the toy library end to end. New for an
embedded store: a database name that would leave the root directory; a second process on the same
directory; a client query past its time; a drop cut half way.

## Invariants

INV-2 and INV-3 of the gated PLAN are kept (a tenant's data only in its own database; one update
request all or none, one of two guarded writers). INV-1 (capabilities) goes with the descriptor;
INV-4 to INV-6 go with streaming. New: a database is listed only while it is whole (a drop or a
create cut half way lists nothing broken).

## Risks named

One process only; a client query that cannot be stopped; many open stores; a large `put_graph` as
one update text; a 0.x library; a query evaluated differently from Jena. Each is a `RISK-` in
`../design.md`.
