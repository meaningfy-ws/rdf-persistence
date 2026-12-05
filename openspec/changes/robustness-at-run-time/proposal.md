<!-- Parents: backlog EPIC B14 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 12, approved by the owner 2026-12-04); capabilities
     rp-aggregate-store, rp-catalogue, rp-service-api, rp-tenancy, rp-testkit, rp-events,
     rp-messages.
     Seeds: inputs/seed.md, inputs/recheck.md, inputs/qa.md. -->

# EPIC: Run-time robustness

**Golden-thread parents:** backlog EPIC **B14** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 12), answering F-P1A-014, F-P1A-018, F-P1B-004, F-P1B-010, F-P2-015 (its NDJSON half),
F-P1B-024 and F-P1A-025 (measured), and settling F-P1A-012, F-P1A-013, F-P1A-017, F-P1A-021,
F-P1A-024, F-P1A-028 and F-P4-017 by decision (DEC-5 to DEC-8, DEC-10), and F-P7-018 by a second
distribution (DEC-9); capabilities `rp-aggregate-store`, `rp-catalogue`, `rp-service-api`,
`rp-tenancy`, `rp-testkit`.

**Need served (D-12):** any consumer running the service kit (MWBv2 first) keeps serving while a
tenant is dumped or restored, survives a store or identity provider that refuses one connection,
and pays fewer store round trips per write. A consumer that runs the toolkit's test-control tools
installs them as their own distribution (DEC-9); its change names this id when it switches.

**The answers:** the developer answered on 2026-12-05 ([inputs/qa.md](inputs/qa.md)): Q-18 (b), a
second distribution, against the planner's recommendation; Q-19 (d); Q-B14-1, Q-B14-2 and Q-B14-3
(a).

## Appetite

**MEDIUM** (DEC-1). Five small run-time changes (one transport setting in the HTTP base, two
escapes in the NDJSON writer, worker threads around the archive work of dump and restore, one
session per generic write, one value computed once), one measurement, and one new packaging
capability: the test-control tools leave the runtime wheel for a distribution of their own, with
one release of deprecation shims (DEC-9). Three stages, one PR each.

## Why

The review found the service's run-time limits in five places (P8 row B14). Re-checked on develop
(`inputs/recheck.md`), half are already documented limits or are needed as they are, and the rest
are small: a dump or a restore freezes every other request of the process while it reads or writes
its archive (F-P1A-014); one refused connection to the store reaches the caller as 503
(F-P1A-018); a generic `PUT` opens up to three sessions and reads the aggregate twice before
writing (F-P1B-004); a JavaScript reader that splits a stream on U+2028 misreads a line
(F-P2-015). Two costs nobody has measured (SHACL on every write, two process-wide locks) need a
figure before anyone changes them. Now, because B6 (`split-the-api-kit`) puts dump and restore on
REST, where a frozen loop is every caller's problem, and left "the dump off the event loop" as a
todo for this EPIC.

## Solution outline

1. **Measure first** (stage 1). One perf test file records, on the toy schema and the fake store,
   the SHACL share of a write against body size, and the time writes wait on the SPARQL parser lock
   and the JSON-LD lock under concurrent writes. The figures go to `evidence/measurements.md`; a
   figure past its decision rule (DEC-4) opens a follow-up change, never a fix here.
2. **A connection is tried again** (stage 1). The HTTP base gives its client a transport that
   retries a connection it could not open, `max_attempts` times in all (the setting the object
   store already uses). Nothing that reached the server is ever sent twice.
3. **Line separators escaped** (stage 1). The NDJSON stream writes U+2028 and U+2029 as JSON
   escapes, so every line is one line to every reader.
4. **Dump and restore off the event loop** (stage 1). Every read and write of the archive, and the
   parsing, rewriting and serialising of the tenant's quads, run in a worker thread; the loop keeps
   serving. Memory stays as documented (the quads are held whole).
5. **One session per generic write** (stage 2, after B5 and B6). A generic `PUT` and `POST` open
   one tenant session and read the aggregate once before writing; the batch route finds the
   stored-file class once.
6. **The test-control tools as their own distribution** (stage 3, no dependency; it may run before
   stage 2). The test queue, the selection data, the changed-tests planner and the wide-run plugin
   move to `rdf-persistence-test-control` (import package `rdf_persistence_test_control`), built
   from `test-control/` in this repository as a uv workspace member and released with the main
   package at the same version. Their old module paths stay one release as shims that warn.

## Key decisions

- **DEC-1** (leader's choice): **appetite MEDIUM**, the row's size. The re-check
  (`inputs/recheck.md`) left five small code changes and one measurement (SMALL: the events and the
  tenant move were documented limits already); the developer's Q-18 (b) adds a new distribution, a
  release change and a deprecation, which brings the EPIC back to MEDIUM. Rejected: a separate EPIC
  for the packaging (one concern of this row).
- **DEC-2** (developer, Q-B14-3 (a), 2026-12-05): **retry the connection only.** The HTTP base
  mounts `httpx.AsyncHTTPTransport(retries=max_attempts - 1)` at `all://` when no transport is
  given (a mount, not `transport=`, so environment proxies are kept; design D-1); httpx retries only a failure to connect (`ConnectError`, `ConnectTimeout`), so no request
  that reached the server is sent twice and every method is safe, an update included. It covers a
  single refused or timed-out connect (the back-off window is 0.5 s at the default 3); an
  unreachable store answers 503 later than today (design RISK-1: 15.5 s for a black-holed store). Reason: the
  simplest policy that removes the transient 503 without a retry library or a list of idempotent
  requests (P-0008: httpx already has it). Rejected: retrying reads on a read timeout or a 502, 503
  or 504 (needs a per-request idempotence rule and back-off, and a timed-out query may still run on
  the store); a retry library such as tenacity (a new dependency for one loop).
- **DEC-3** (leader's choice): **one session, one read** for a generic write. `Aggregates.replace`
  and `Aggregates.create` open one tenant session and pass it to the steps that read; the stored
  graph read once serves the class check, the transformers' `old` and the replacement. The answer is
  still read after the write (the store holds what the service filled in). Reason: the guarded
  write already refuses a stale `If-Match`, so one read is as safe as three. Rejected: answering from
  the replacement without a read (the stored internal slots and version would have to be rebuilt by
  hand).
- **DEC-4** (leader's choice): **measure before changing SHACL or the locks** (R-0021). Decision
  rules: SHACL is a follow-up when it takes more than half of a write's time for a body of 100
  owned parts (a toy book of 100 chapters); a lock is a follow-up when 8 concurrent writes wait on it for more than a tenth of their
  summed time (wait ÷ (wall × 8)), or when the event loop's thread waits on it longer than 50 ms
  once. Reason: both locks guard real races (`sparql_parsing.py:1-13`,
  `tests/pyld_race.py`) and, under CPython's global interpreter lock, serialise work that is mostly
  serialised already; a change without a figure risks a race for nothing. Rejected: lifting the
  locks or caching validation now.
- **DEC-5** (developer, Q-B14-1 (a), 2026-12-05): **live events stay one process per deployment**, as
  `howto/event-driven.adoc` § "Limits of the relay" already says. Reason: no consumer runs two
  processes of one deployment (MWBv2 runs one, unverified); feeding every process's hub needs a
  fan-out channel and a relay lease, a MEDIUM change of its own. Rejected: (b) build the scale-out
  now.
- **DEC-6** (developer, Q-B14-2 (a), 2026-12-05): **observers stay at most once, in process**, as
  `howto/event-driven.adoc` § Limits already says; durable work goes through the relay to another
  deployment. Rejected: (b) observers the relay calls at least once (a second dispatch path, and
  observers must then be idempotent).
- **DEC-7** (developer, Q-19 (d), 2026-12-05): **neither a same-id restore nor a store move.** A restore keeps
  making a new tenant id; a copy to another store is a dump and a restore with `store=`, as
  `howto/dump-restore.adoc` and `howto/tenant-stores.adoc` already say. Reason: whether the consumer
  holds tenant IRIs in links is unverified (Q-25), and both options change tenant identity, the
  P8 row's medium risk. Rejected: (a), (b), (c).
- **DEC-8** (leader's choice): **the `ASK` after a commit stays** (F-P1A-024). SPARQL 1.1 Update
  answers nothing a commit could be confirmed with, so the second round trip is the confirmation
  itself; nothing to measure.
- **DEC-9** (developer, Q-18 (b), 2026-12-05, against the planner's (a)): **the test-control
  tools become a second distribution**, `rdf-persistence-test-control`, import package
  `rdf_persistence_test_control`, built from `test-control/` in this repository (its own
  `pyproject.toml`, a uv workspace member). It takes `run_queue`, `selection_data`,
  `changed_tests` and `wide_run` (1,318 lines). It depends on `rdf-persistence` at the same version
  (the generated types `SelectionDataOutcome`, `ChangedSelection` and `ChangedTestsLayout` stay in
  the testkit's model, so no LinkML change) and on `pytest`, `pytest-testmon` and `pytest-xdist`.
  Both are released together at one version by the existing release-please run (lockstep). The
  old module paths stay for one release as shims that warn (`FutureWarning`) and forward; the next
  minor release removes them. Leader's choice inside the answer: `reaper` (136 lines) and
  `memory`, `memory_plugin` (149 lines) stay in the wheel, because the library's container
  fixtures import the reaper (`testkit/containers/fixtures.py:42`) and `release_memory` is a public
  testkit name; moving them would make the `testkit` extra depend on the second distribution (a
  cycle through an extra) or break the container fixtures for a consumer without it. Rejected: (a)
  keep all in the wheel (the developer's call); an optional extra (cannot leave modules out of a
  wheel); a separate repository (a second release pipeline for one tool set); removal without shims
  (consumers' Makefiles call the old names with `python -m`).
- **DEC-10** (leader's choice): `Lookups` stays built per call (F-P1B-010, first half): its
  constructor stores four references (`api/services/lookup.py:48-54`), so there is nothing to save.

## Rabbit-holes

- **What `max_attempts` means for the S3 client.** boto counts attempts of any retryable error;
  the HTTP base counts connection attempts only. One setting, two meanings: the description says so
  rather than splitting the setting.
- **A thread that outlives its caller.** A worker thread cannot be stopped; a cancelled request
  must not close the archive while a thread still reads it. Use anyio's thread runner, which waits
  for the thread before the cancellation takes effect (design D-3).
- **Retrying in tests.** A test transport given to the adapter bypasses the retrying transport;
  the retry is proven on the client the adapter builds itself, not by a fake server.
- **Order with B4, B5, B6.** Stage 2 edits `aggregates.py`, which B5 rewrites (`may_read` becomes
  `guard`), and `_written_class`, which B6 moves to `transaction_routes.py`. Stage 2 starts after
  both are delivered and uses their names; stage 1 touches none of their files.
- **Measuring on a shared machine.** Figures vary with load; the measurement runs three times and
  records the median, and a decision rule needs a clear margin (DEC-4).

## No-gos

- Streaming the N-Quads of a dump or a restore, or bounding their memory: the `Store` port's
  `export_quads` and `import_quads` take whole bytes and a restore migrates the dataset in memory;
  that is a port change for `second-store`'s `dataset_quads` capability (todo).
- Live events across several processes, a relay lease, durable observers (DEC-5, DEC-6).
- A same-id restore, a tenant move between stores (DEC-7; also `second-store`'s no-go).
- Any change to SHACL validation or to the two locks in this EPIC (DEC-4).
- Retrying a request that reached the server (DEC-2).
- The dump and restore routes, their buffers and their limits (B6 `split-the-api-kit` D-10).
- The catalogue port of `Session` (B4 `split-the-session` DEC-8).
- Changes to the relay, the outbox, server-sent events or the provenance record (`ldes-view`
  builds on them as they are).
- Moving the reaper or the memory helpers out of the wheel (DEC-9).
- Publishing to PyPI: both distributions ship as GitHub Release assets and git tags, as today.
- Any consumer term, model or code.

---

## What Changes

- `rdf_persistence/core/adapters/_http.py`: the client's default transport retries a failed
  connection; `rp_core_services.yaml` says `max_attempts` covers every HTTP client.
- `rdf_persistence/api/entrypoints/catalogue_routes.py`: `ndjson_lines` escapes U+2028 and U+2029.
- `rdf_persistence/tenancy/services/tenant_dump.py` and `tenancy.py` (`Tenancy.restore`): archive
  work and quad processing in worker threads; `Tenancy.restore` takes the blobs as an async
  iterable (**BREAKING** for a direct caller of `Tenancy.restore`; `ServiceKit.restore_tenant` and
  `tenant_dump.restore` keep their signatures).
- `rdf_persistence/api/services/aggregates.py`: one session per generic create and replace.
- `transaction_routes.py` (B6's; `router.py` today): the stored-file class found once.
- `tests/perf/test_write_costs.py` (new) and `evidence/measurements.md`.
- `test-control/` (new): `pyproject.toml` and `rdf_persistence_test_control/` with the four moved
  modules; root `pyproject.toml` (`[tool.uv.workspace]`, `[tool.uv.sources]`, the dev group) and
  `uv.lock`; the four old modules in `rdf_persistence/testkit/` become shims for one release
  (**BREAKING** at the release after: `python -m rdf_persistence.testkit.run_queue` and the plugin
  name `rdf_persistence.testkit.wide_run` stop working); `Makefile`, `tests/conftest.py`,
  `tests/changed.py`, `testkit/public_imports.py`, `.importlinter`, `release-please-config.json`,
  `.github/workflows/release.yaml`.
- Docs: `howto/dump-restore.adoc` (the loop keeps serving), `reference/settings.adoc:28`
  (`max_attempts` covers every HTTP client), `howto/test.adoc` § test-control and
  `develop/testing.adoc` (the new distribution and module names), `reference/upgrade-notes.adoc`
  (every change a consumer can see).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: an HTTP adapter tries a connection again (ADDED).
- `rp-catalogue`: the stream escapes line separators (MODIFIED "The stream gives every match").
- `rp-service-api`: a generic write reads the aggregate once (ADDED).
- `rp-tenancy`: dump and restore keep the service answering (ADDED).
- `rp-testkit`: the test-control tools are their own distribution (ADDED); the queue and
  selection requirement and the wide-run requirement name it (MODIFIED).

## Impact

- No new runtime dependency; no route, setting or stored data changes. Each GitHub Release
  carries a second wheel, `rdf_persistence_test_control-X.Y.Z-py3-none-any.whl`. `max_attempts` (default 3) now also
  governs the SPARQL store, the identity provider and the JWKS clients: a deployment that set it
  for the object store changes those too.
- `Tenancy.restore(..., blobs=...)` takes an `AsyncIterable` (BREAKING for a direct caller only).
- Fewer store round trips per generic write; the same answers.

## Position in the backlog

Row 12 of 17, "as capacity allows" after B8, B11, B9 (P8 § Order). Depends on no EPIC for stage 1.
Stage 2 needs B5 `enforcement-in-the-core` stage 2 (the `guard` keyword in `aggregates.py`, its task 2.4) and B6
`split-the-api-kit` stage 3 (`transaction_routes.py`) delivered. Stage 3 depends on none and may
run before stage 2; it edits the `Makefile`, which B3 `faster-tests-and-ci-lanes` also edits (the
later PR rebases). Closes the dump half of B6's RISK-11 on the library
side; the restore half (the route copying the body into its buffer on the loop) stays B6's. Overlaps: `second-store` stops at the `Store` port
(this EPIC changes no port); `ldes-view` reads the provenance graph and changes no relay (this EPIC
changes neither).
