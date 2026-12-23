> Derives from: EPIC `second-store` (proposal.md), DEC-1 to DEC-20.

## Context

The `Store` port (`rdf_persistence/persistence/services/store.py`) has ten members: `query`,
`query_within`, `update`, `put_graph`, `export_quads`, `import_quads`, `create_dataset`,
`drop_dataset`, `list_datasets`, and the attribute `db_system_name` read by `system_name_of`. Its
one adapter is `FusekiStore`, over `SparqlProtocolStore` (httpx). The wrappers `ToolkitStore` and
`TracedStore` take any store and need no change.

`pyoxigraph` 0.5.13 is installed in every environment through `linkml-runtime==1.12.1`. What the
planner measured on it is in `inputs/qa-oxigraph.md` ("Facts measured"): an update request is all
or nothing; `xsd:date` compares with `<`; a query releases the GIL; results serialise to SPARQL
JSON and Turtle; a writer that raises stops a serialisation; there is no timeout, no cancel, no
`close()` and no Python-level transaction; a second open of one directory is refused.

Use cases and scenarios: the three ADDED requirements of
`specs/rp-aggregate-store/spec.md` and the MODIFIED one of `specs/rp-testkit/spec.md`. Model
version and contracts: none changes; no LinkML schema is edited and `make generate` is not run.

## Goals / Non-Goals

**Goals:** `OxigraphStore` passes the conformance suite and every test on the shared `store`
fixture; tenancy and the toy library run on it; its limits are documented.

**Non-Goals:** everything under No-gos of the EPIC; in particular the port, the services and
`FusekiStore` are not edited.

## Decisions

### D-1 One class, one root, one directory per database

DEC-6, DEC-9. `OxigraphStore(root: Path, *, client_queries: int = 4)` in
`rdf_persistence/persistence/adapters/oxigraph.py`; `db_system_name = "oxigraph"`. It is an async
context manager, as `FusekiStore` is: entering makes `root` if it is missing and removes what an
interrupted drop left (D-4); leaving drops every store object it holds, which releases the
directories.

`client_queries` is the number of client queries that may run at once (D-5); 4 is the planner's
choice, with no measurement behind it.

A database `name` is the directory `root / name`; its files live in one generation directory
inside it, a new one for each create, because `pyoxigraph` locks by path string and a dropped
database may still be held by a running query (delivery decision D-12). A name must match
`[A-Za-z0-9][A-Za-z0-9._-]*` (a letter or digit first, no separator); any other name raises
`ValueError` before any file is touched, in every member. Task 1.1 checks that every name the toolkit makes matches; a
name that does not is back with the lead before 1.3 starts.

### D-2 Store objects are opened once and kept

The adapter keeps a `dict` of name to `pyoxigraph.Store`, guarded by one `threading.Lock`. A
member looks the name up; if absent and the directory exists it opens `pyoxigraph.Store(path)` and
keeps it; if the directory does not exist it raises `DatabaseGone`. An `OSError` from the open
(another process holds the directory, or the disk fails) is `StoreUnavailable` naming the
directory (DEC-16). There is no eviction: an object stays until the database is dropped or the
adapter is left (RISK-4).

### D-3 Every call runs in a worker thread; writes to one database are serialised

Each member runs its blocking part with `anyio.to_thread.run_sync`, as the package does elsewhere.
`update`, `put_graph` and `import_quads` hold a `threading.Lock` of their database while they run,
taken inside the worker thread; the locks live in a second `dict` beside the store objects and are
never removed. `drop_dataset` takes the same lock, and a write looks its store object up only
after it holds the lock, so a write that waited behind a drop finds no directory and raises
`DatabaseGone` instead of writing into the dropped tree. Reads take no lock: a query sees the state before or after a write, never half of one. Because: the
store study (`background/soa/angles/stores.adoc`) reports that writers on an on-disk store are not
checked against each other, and the guarded commit needs "of two writers on one version, exactly
one applies"; the lock makes that hold whatever the library does. Not: an `asyncio.Lock` (bound to
one event loop; tests use several).

### D-4 The members

| Member | On `pyoxigraph` | Notes |
|---|---|---|
| `query` | `store.query(sparql)` | rows and booleans: `serialize(format=QueryResultsFormat.JSON)`, read with `rdflib.query.Result.parse`; a construction: `serialize(format=RdfFormat.N_TRIPLES)`, read into a `Graph` wrapped as a `CONSTRUCT` result. The default graph is not the union of the named graphs (`use_default_graph_as_union` stays false), as on the Fuseki test container, whose files under `testkit/containers` set no `unionDefaultGraph`; task 1.1 confirms it on the running container. |
| `query_within` | D-5 | |
| `update` | `store.update(sparql)` under the write lock | one transaction (measured) |
| `put_graph` | `store.update(text)` under the write lock | DEC-18, D-6 |
| `export_quads` | `store.dump(format=RdfFormat.N_QUADS)` | returns `bytes` |
| `import_quads` | `store.load(nquads, format=RdfFormat.N_QUADS)` under the write lock | one transaction; adds to the named graphs |
| `create_dataset` | `mkdir(root / name)`, then open a new generation inside it (D-12) | `FileExistsError` is `Conflict`. A failed open removes the directory. A crash between the two leaves an empty directory, which opens as an empty database: nothing broken is listed (INV-3). |
| `drop_dataset` | under the database's lock: forget the object, rename the directory to `root / ".dropped-<uuid4>"`, then remove that tree | a missing directory is `NotFound`. The rename is the drop: after it the name is free and not listed, even while a running query still holds the old object. If removing the tree fails, the error is logged and the tree is removed when the adapter is next entered. |
| `list_datasets` | the names of the directories under `root` that match D-1's pattern, sorted | `.dropped-*` never matches |

Errors, the same in every member that reaches the library: `SyntaxError` is `BadQuery` (the text
or the N-Quads do not parse); `OSError` and `RuntimeError` are `StoreUnavailable`, as Fuseki's 500
is today (a request that parses and fails at run time; a failing disk). `ToolkitStore` turns
`BadQuery` into `SparqlError` as for any store.

**Retry.** `put_graph` and `drop_dataset` followed by `create_dataset` are safe to repeat;
`update` and `import_quads` are as safe as their text (the services' guards make a repeated commit
a refused one); nothing is retried by the adapter itself.

### D-5 `query_within`: the dataset, the size and the time

DEC-17. `graphs` empty raises `ValueError`, as the base does. `accept` is turned into a format
with `QueryResultsFormat.from_media_type`, then `RdfFormat.from_media_type`; an `accept` neither
knows raises `ValueError` (the only caller passes SPARQL JSON or Turtle,
`api/services/gated_sparql.py:49`). The answer's media type is `accept`.

1. On the event loop, take one of `client_queries` slots (a `threading.BoundedSemaphore` of the
   adapter) without blocking, trying again every 50 ms until the time is up, so a waiting query
   holds no thread; no slot in time is `QueryRefused`, worded as a query past its time. The slot
   is given back in a `finally` of the thread's function, so a query that runs on keeps its slot
   until it really ends.
2. In the worker thread, `store.query(sparql, default_graph=graphs, named_graphs=graphs)`: the dataset is `graphs`,
   whatever the text says, as the base sends them.
3. Serialise into a writer that counts bytes and raises once it has more than `max_bytes`, and
   raises once the deadline has passed. So a query that produces rows stops itself at its next
   write (rows are produced lazily, measured); a query that produces nothing until its end (an
   aggregate over a large join) cannot be stopped.

The thread call is wrapped in `anyio.fail_after` for the time left, with
`abandon_on_cancel=True`: at the limit the caller gets `QueryRefused` with the base's wording
(`the query ran past <n> s`), and the thread is left to finish and give its slot back. More than
`max_bytes` is `QueryRefused` with the base's wording for size (task 1.1 records both wordings).
A result whose kind does not fit the format (rows asked as Turtle) is `BadQuery`.

The library's calls of a client query run on their own thread, whose stack grows with the text,
because `pyoxigraph` overflows a normal stack on deep nesting and kills the process; a text over
128 KiB is `QueryRefused` (delivery decisions D-14, D-17).

Not: `anyio.CapacityLimiter` for the slots (an abandoned call gives its token back at once, so it
would cap nothing).

### D-6 `put_graph` is one update text

DEC-18. `DROP SILENT GRAPH $g ; INSERT DATA { GRAPH $g { … } }`, built with `fill`, `term` and
`triples_block` of `core/domain/sparql.py` (`term` writes a blank node as `_:label`, measured); an
empty graph sends the `DROP` only. One request, so one transaction: a reader never sees the graph
half replaced, and a failure leaves the old graph.

### D-7 What runs on Oxigraph

DEC-2, DEC-4, DEC-15. By fixture, never by changing a test's expectation:

1. **Fixtures** in `tests/integration/conftest.py`: `fuseki_store` (today's `store` body),
   `oxigraph_store` (`OxigraphStore` on a fresh `tmp_path`), both from task 1.3, where `store`
   still answers `fuseki_store`; from task 2.2 `store` is parametrised over the two with the ids
   `fuseki` and `oxigraph` and resolved with `request.getfixturevalue`, so `-k oxigraph` starts
   no container. Every test that uses `store`, directly or through
   `tests/integration/tenancy/conftest.py`, `tests/integration/api/conftest.py` or
   `tests/integration/store/sessions.py`, runs on both. Task 1.1 maps each SPARQL form of DEC-15
   to the test that runs it; a form no such test runs is named to the owner before stage 2.
2. **Files with their own `FusekiStore` fixture** move onto the shared one: `test_catalogue.py`,
   `test_catalogue_search.py`, `test_catalogue_lookup.py`, `test_listing_queries_fuseki.py`
   (renamed `test_listing_queries.py`), `test_transaction.py`, `test_unique_keys.py`, and
   `test_session.py`, whose `RendezvousStore` becomes a forwarding wrapper over any store, as
   `pausing_store.py:26` does.
3. **Fuseki only**, on `fuseki_store`, because they assert Fuseki's own HTTP answers or need a
   second server: `test_fuseki_store.py`, `test_fuseki_smoke.py`,
   `tests/integration/tenancy/test_tenant_stores.py` (its `fuseki_b`), the perf tier,
   `tests/generator/e2e/test_generated_library_served.py`, and in
   `test_query_within_fuseki.py` the cases that call `store.request`, build a `FusekiStore` on a
   mock transport, or state a Fuseki record (the time limit that stops the query, the answer that
   breaks off, `SERVICE`). Its other cases stay on `store`. Task 1.1 lists each such test by name;
   a test not on that list runs on both.
4. **Oxigraph only**, new: `test_oxigraph_store.py` (directories), `test_oxigraph_query_within.py`
   (size, time, slots), `test_oxigraph_concurrency.py` (writers, a second process, a drop under a
   read), `tests/integration/tenancy/test_oxigraph_tenants.py` (Oxigraph as a named store beside
   Fuseki).
5. **The toy library**: `tests/e2e/test_library.py`'s `world` is parametrised over the two stores;
   `running_world` takes the store to build and defaults to Fuseki, so the other e2e files run
   unchanged.

The scenario map (`tests/audit/scenario-map.csv`) keys rows by test name without parameters
(checked: no row holds `[`), so parametrising `store` changes no row; a renamed test or file
changes its rows.

### D-8 The dependency

DEC-19. `pyproject.toml` gains `"pyoxigraph>=0.5.13,<0.6"` in `dependencies`; `uv lock` changes
only the package's own requirement list (0.5.13 is locked already). `OxigraphStore` is added to
the lazy export table of `rdf_persistence/__init__.py`, as `FusekiStore` is, in stage 3 only: the
name becomes public once stage 2 has proven the services' SPARQL on it (RISK-3). Until then tests
import it from its module.

## Algorithm / approach

A worked example, a guarded commit by two writers on the database `t-1`:

1. Both call `update("t-1", text)`; each goes to a worker thread.
2. Thread A takes `t-1`'s lock; thread B waits on it.
3. A's `store.update(text)` finds the version it expects, writes, returns; A releases the lock.
4. B's `store.update(text)` runs on the state A left; its guard finds another version and writes
   nothing; the service reads the outcome and refuses B as a conflict, as on Fuseki.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Branch on the store product in `services` or `domain` | Fix the adapter, or stop and return to the owner | DEC-1, RISK-3 |
| Loosen or skip a case for Oxigraph | Find the cause; an evaluation difference stops the stage | the success measure |
| Open `pyoxigraph.Store(path)` per call | Keep one object per database (D-2) | a second open of a directory is refused |
| Build `put_graph`'s text from serialised N-Triples | `fill`, `term`, `triples_block` (D-6) | "SPARQL is never built by concatenating input" |
| Join `root` and an unchecked name | Check the name first (D-1) | a name must never leave the root |
| Call the library on the event loop | `anyio.to_thread.run_sync` (D-3) | a query can take seconds |
| Remove a database's tree in place | Rename, then remove (D-4) | a drop cut half way must list nothing broken |

## Invariants

INV-1 and INV-2 were accepted by the owner on 2026-12-22 for the gated shape (then INV-2 and
INV-3); INV-3 was confirmed by the owner in the closing round of 2026-12-22. Write paths, by kind: **create** a
database, an aggregate; **update** an aggregate in place (one update request); **replace**
`put_graph`, a transaction's replace; **delete** a database, an aggregate; **bulk or import**
`import_quads` of a restore; **internal** the start-up sweep, and the adapter's own removal of
`.dropped-*` trees.

| Id | Invariant | Example (holds; breaks) | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A tenant's data is only in its own database on its own store | holds: tenant A's book is not seen in tenant B's session on Oxigraph; breaks: a restore imports into a directory another tenant holds | create: tenant and aggregate created (3.2); update: a book replaced (3.2); replace: a loaded graph put (3.2); delete: a tenant deleted, its directory gone and the other's kept (3.2); bulk or import: a restore onto Oxigraph, and one whose id names a held database (3.3); internal: the sweep drops only the orphan (3.2) | `test_oxigraph_tenants.py`, one case per path |
| INV-2 | One update request of several operations applies all or none, and of two guarded writers on one version exactly one applies | holds: a request whose second operation fails leaves the first undone; breaks: both writers' replaces apply | create and update: the suite's atomicity case and guard cases (1.4); replace: `put_graph` fails and the old graph stays (1.5), two sessions replace at one version (1.7, and `test_session.py` in 2.8); delete: a guarded delete is an update request, covered by the same cases (1.4); bulk or import: malformed N-Quads import nothing (1.5); internal: none | the conformance suite under `oxigraph`; `test_oxigraph_concurrency.py`; `test_session.py` |
| INV-3 | A database is listed only while it is whole, and a name never resolves outside the root | holds: a database dropped under a running query is not listed and its name can be created again; breaks: `../outside` makes a directory beside the root | create: a name outside the pattern, an existing name, a directory left empty by a cut create (1.3); update and replace: a write to a dropped name is `DatabaseGone` and makes no directory (1.4, the suite's dropped cases); delete: a drop under a read, a drop of a missing name (1.3, 1.7); bulk or import: an import into a dropped name is `DatabaseGone` (1.5, the suite's dropped cases); internal: a `.dropped-*` tree left behind is removed on entering and never listed (1.3) | `test_oxigraph_store.py`, `test_oxigraph_concurrency.py`, the suite's dropped-database cases |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A conformance case fails on Oxigraph for a reason the adapter controls (error raised, result form, media type) | the case under `oxigraph` | in stage 1, fixed in the task that owns the member; in stage 2, the builder stops and the lead adds one task for it (the fix in `oxigraph.py`, its case in `test_oxigraph_store.py`) |
| A test fails on Oxigraph because a query is evaluated differently | the builder's run under `-k oxigraph`; the difference shown with the same query on both stores | the stage stops; the lead returns to the owner with the query and both answers (RISK-3); no SPARQL of the services is edited |
| A name outside the pattern | D-1's check | `ValueError`; no file touched |
| The database does not exist | no directory | `DatabaseGone` (`NotFound` from `drop_dataset`) |
| `create_dataset` of an existing name | `FileExistsError` | `Conflict` |
| Another process, or a second adapter object in this one, holds the directory | `OSError` on open | `StoreUnavailable` naming the directory; nothing is retried (DEC-16) |
| The adapter is left while an abandoned client query still runs | none | that database's directory stays held until the query ends; entering a new adapter on the root before then gives `StoreUnavailable` for that database only |
| A write waited behind a drop of its database | the lookup after the lock (D-3) | `DatabaseGone`; nothing is written to the dropped tree |
| The disk fails or fills during a write | `OSError` from the library | `StoreUnavailable`; the request is one transaction, so nothing of it is applied |
| The text does not parse; the N-Quads do not parse | `SyntaxError` | `BadQuery`; nothing applied |
| A request parses and fails at run time | `RuntimeError` or `OSError` | `StoreUnavailable`; nothing applied (measured for `CREATE GRAPH` and `LOAD`) |
| A client query runs past its time | `anyio.fail_after`, or the writer at its next write | `QueryRefused`; the thread may run on, holding one slot (RISK-2) |
| Every slot is held by client queries still running | no slot within the caller's time | `QueryRefused`, worded as past its time |
| A client answer larger than `max_bytes` | the counting writer | `QueryRefused` with the base's wording; the query stops at that write |
| A drop while a query on the database runs | none needed | the query finishes on the renamed tree; the name is free at once (D-4) |
| Removing a dropped tree fails | `OSError` from the removal | logged; the drop has succeeded; the tree is removed when the adapter is next entered |
| The process is killed during a write | on the next open | the library's transaction is not applied (the library's guarantee; not tested here, RISK-6) |
| The Fuseki container cannot start | the fixture fails | `-k oxigraph` runs the Oxigraph side alone; the Fuseki side is unchanged from today |

## Risks / Trade-offs

Each was accepted by the owner in the closing round of 2026-12-22.

- **RISK-1 One process only** (DEC-16). A service on `OxigraphStore` cannot run several workers
  or replicas on one directory. Mitigation: refused loudly at first use; documented in
  `howto/serve.adoc`; Fuseki for such deployments. Likely for a growing consumer; cost: a move by
  dump and restore.
- **RISK-2 A client query that cannot be stopped** (DEC-17). An aggregate over a large join keeps
  a thread and a core busy until it ends; `client_queries` such queries make every further client
  query be refused until one ends. The services' own queries (`query`) have no time limit on
  Oxigraph at all; they are written by the toolkit. A shutdown may wait for a query still running
  (not verified). Mitigation: the slots, the gated surface's own subset check, documentation.
- **RISK-3 A query evaluated differently from Jena.** Not seen in the probes (dates, paths,
  `NOT EXISTS`, `STRUUID`, `COALESCE`, language filters). If stage 2 finds one, the EPIC stops and
  returns to the owner; the adapter and stage 1 stay mergeable on their own.
- **RISK-4 Many open stores.** Memory and file handles grow with the number of databases used
  since start, and are not measured. Mitigation: documented; eviction is a later change if a
  consumer needs it.
- **RISK-5 A large graph through `put_graph`** is one update text in memory, about the size of the
  graph's N-Triples. Fuseki holds the same graph as a request body today. Accepted.
- **RISK-6 A 0.x library.** The on-disk format or behaviour may change in 0.6; a crash during a
  write relies on the library's transaction. Mitigation: the pin `<0.6`; a version change is a
  change of its own, with a dump and restore if the format moves.
- **RISK-7 The integration lane runs the shared-fixture tests twice.** The Oxigraph side starts no
  container. Mitigation: `-k fuseki` or `-k oxigraph` while working.
- **RISK-8 Writers queue on a lock inside worker threads.** A burst of writes to one database
  holds one thread each from anyio's shared pool of 40 while they wait. Accepted: a write takes
  milliseconds.
- **RISK-9 The later EPICs edit this adapter.** `streamed-dump-restore` replaces its two
  whole-database members, and `graphdb-store` adds a descriptor to it. Accepted: both are small
  on an embedded store.
- **RISK-10 POSIX only.** Renaming a directory that a running query holds works on Linux and
  macOS; Windows is not tested and not claimed. Accepted: the toolkit's lanes run on Linux.

## Open Questions

None. The owner confirmed A-1 to A-8 of `inputs/qa-oxigraph.md`, INV-3 and RISK-1 to RISK-10 in
the closing round of 2026-12-22.
