# Decisions log: second-store

## Shaping and planning

- 2026-11-06 · EPIC · shaped from the v1 future list (`inputs/seed.md`) · the developer named three
  candidates: Tentris, Oxigraph, GraphDB.
- 2026-11-12 · DEC-5 to DEC-11 · reshaped; the leader answered Q-0 to Q-5 by the developer's
  standing "accept recommendations"; appetite cut from LARGE to MEDIUM by DEC-6 · fourth of the
  four tenancy candidates; the PLAN to be derived at the start of its epic session.
- 2026-11-13 · DEC-5 · confirmed by the developer ("second store yes").
- 2026-11-17 · inputs · `inputs/reuse-rdflib-contrib.md` added from `manual-revision-notes` B-6 ·
  the spike also weighs rdflib's GraphDB and RDF4J clients.
- 2026-11-30 · priority · set low by the developer; not planned until raised.
- 2026-12-18 · portfolio review · unchanged, EPIC only, deferred pool; takes issue #1051 (stream
  the quads of a tenant dump and restore) as an input; every change it named as a dependency is
  archived.
- 2026-12-22 · re-shape · the owner asked to shape and plan it. The two status banners moved here.
  Checked every DEC against `develop` at `fda2c4a26`: DEC-1 to DEC-9 hold, with paths corrected
  (`persistence/services/store.py`, `persistence/adapters/`, `core/domain/sparql.py`,
  `model/technical/persistence/`); DEC-10 and DEC-11 rewritten as present facts (all five changes
  they named are archived); the rabbit-hole "each divergence is fixed in the adapter" narrowed,
  because an adapter builds no SPARQL (DEC-1): a difference in query evaluation now stops the
  EPIC (RISK-2); "CI gains a container job" removed, because CI runs no container
  (`.github/workflows/ci.yaml:10-11`); the spike gains the points the code added since November
  (the date filter of RISK-8, `query_within`, the database names). Kind, success measure, demo and
  `Starts after:` added. #1051 and the start order are assumptions A-1 and A-2
  (`inputs/qa.md`) · the code moved since November and #1051 was assigned.
- 2026-12-22 · PLAN · `design.md` and `tasks.md` derived by the planner, not yet attacked or gated;
  the roadmap entry leaves the deferred pool.
- 2026-12-22 · closing round · answered · the owner answered A-1 to A-6 through the coordinating
  session (`inputs/qa.md`): A-1 (b) stream end to end; A-2 (a); A-5 (a); A-3, A-4, A-6 accepted.
- 2026-12-22 · re-shape · DEC-12 (stream end to end, #1051), DEC-13 (starts after
  `gated-sparql-graphql`), DEC-14 (own httpx subclass), DEC-15 (the services' SPARQL on GraphDB);
  the Assumptions section removed; appetite MEDIUM to LARGE, four stages to seven (the streaming
  port and the streaming dump and restore before the GraphDB adapter); `rp-tenancy` joins the
  modified capabilities · the owner's answer to A-1 and plan-attack finding 2.

- 2026-12-22 · DEC-9 · rewritten: Oxigraph next, GraphDB parked, embedded `pyoxigraph` preferred ·
  the owner's word ("plan implementing oxygraph next as the second store, park graphdb work for
  now"; "pyoxugraph implementation shall be used if it make sesnse or possible").
- 2026-12-22 · EPIC · re-shaped as "Oxigraph, embedded, as the second store", LARGE to MEDIUM,
  seven stages to three · the bet changed product; the gated PLAN (run 1, 9.0) no longer applies
  and stays in git at `eb4fb2537`.
- 2026-12-22 · DEC-3, DEC-5, DEC-7, DEC-8, DEC-14 · moved to `graphdb-store` (its DEC-3, DEC-1,
  DEC-4, DEC-5, DEC-2), parked · GraphDB and the capability descriptor are that EPIC's.
- 2026-12-22 · DEC-12 · moved to `streamed-dump-restore` (its DEC-1), parked, with the spec delta
  of `rp-tenancy` and the streamed N-Quads requirement · the planner's assumption A-2; the owner
  was asked and has not answered.
- 2026-12-22 · DEC-13 · retired · `gated-sparql-graphql` is archived; nothing waits for it.
- 2026-12-22 · DEC-6 · rewritten: a database is a directory · the old text refused every store
  without datasets, which refused Oxigraph; an embedded store per directory keeps a database per
  tenant (assumed, A-1).
- 2026-12-22 · DEC-16 to DEC-20 · new: one process per root, a best-effort time limit,
  `put_graph` as one update text, `pyoxigraph` declared, no descriptor and no streaming here ·
  each assumed by the planner (A-2 to A-7 of `inputs/qa-oxigraph.md`) and sent to the owner in
  the closing round.
- 2026-12-22 · elicitation · two questions asked, one answered; the cap of three rounds was not
  reached, the owner asked for the shape and the plan · the open concerns are assumptions A-1 to
  A-8.
- 2026-12-22 · readiness check · pass · kind, success measure with baseline and what is not
  allowed, a demo the owner can run, no-gos and every decision as a `DEC-` are present.

## Re-shape for Oxigraph: the inline attack, 2026-12-22

- attack · H1 · a write that waited behind a drop would write into the dropped tree and report
  success · D-3: `drop_dataset` takes the database's lock and a write looks its store up after
  the lock; error row; a case in task 1.7.
- attack · H2 · an `anyio.CapacityLimiter` gives its token back when a call is abandoned, so it
  would cap nothing · D-5: a semaphore released in the thread's `finally`.
- attack · H3 · a client query waiting for a slot inside a worker thread would hold a thread of
  the shared pool · D-5: the slot is tried on the event loop every 50 ms.
- attack · H4 · task 2.1 changed more than three files · split: 2.1 moves the Fuseki-only files
  onto `fuseki_store` (made in 1.3), 2.2 parametrises `store`.
- attack · H5 · the adapter's name would be public after stage 1, before the services' SPARQL is
  proven on it · the public name moved to stage 3 (task 3.1; D-8).
- attack · H6 · a consumer's prefix with a dot would be refused by D-1's first pattern; Windows
  cannot rename a directory in use · the pattern allows a dot after the first character; RISK-10.
- 2026-12-22 · gate · run 1 8.9, run 2 9.2, not passed: INV-3 is proposed, not confirmed
  (`clarity-gate.md`) · item 10 allows no waiver; the owner is asked in the closing round.
- 2026-12-22 · closing round · sent, not answered.
- 2026-12-22 · closing round · answered · the owner: "yes to all". A-1 to A-8 confirmed (the
  directory per database, the split into `streamed-dump-restore` and `graphdb-store`, the
  descriptor with `graphdb-store`, the best-effort time limit with four slots, `pyoxigraph`
  declared, one process per root, `put_graph` as one update text, the resume conditions); INV-3
  confirmed; RISK-1 to RISK-10 accepted. Gate run 2 passes (`clarity-gate.md`).

## Plan attack, 2026-12-22, how each finding was folded

- F1 concurrent writers on GraphDB · PLAN fix: spike S-10; `test_session.py` rendezvous on both
  stores (task 6.6); INV-3 gains the concurrent-writer row; a spec scenario.
- F2 the services' SPARQL tested on Fuseki only · PLAN fix, widened: DEC-15; the shared `store`
  fixture parametrised (D-6, task 6.1); seven own-fixture files moved onto it (6.4 to 6.6); each
  SPARQL form sent by hand in S-6 and mapped to a test in 1.1; the success measure names them.
- F3 inference and the default graph · PLAN fix: spike S-11; the fixed configuration names its
  ruleset (D-5, task 5.3); error-matrix row.
- F4 S-3 could pass without the first operation running · PLAN fix: S-3 requires the evidence and
  no longer assumes `LOAD` is allowed; error-matrix row; OQ-3 if another request is needed.
- F5 task 2.2 edited six files · PLAN fix: every task holds at most three edited files, tests
  included (stage 2 split into 2.1 to 2.6; the streaming tasks sized the same way).
- F6 task 3.6 against "Tests moved or rewritten: none" · PLAN fix: the list names each moved or
  rewritten test and file; the Fuseki cases run in `make test-containers` under the id `fuseki`.
- F7 one restore direction · PLAN fix: task 7.2 restores both ways and adds the hostile restore into
  a repository another tenant holds (INV-2, INV-4); spec scenarios.
- F8 nothing runs GraphDB after the close · RISK-8, with what the lead runs at each close; OQ-2.
- F9 S-7 passed if the timeout was ignored · PLAN fix and error-matrix row: an ignored timeout with
  no parameter the adapter can send fails S-7; task 5.5 if another parameter exists.
- F10 basic auth only recorded · PLAN fix: S-9 is pass or fail.
- F11 stage 2 before the answers · PLAN fix: the answers are in; the PLAN no longer cites A-n.
- F12 a bare `Session` skips the check · error-matrix row and RISK-7; task 2.5 names its files.
- F13 minor · PLAN fix: 2.1 and 5.2 are in different stages and 5.2 states it follows 2.1's merge;
  5.3 waits for 5.2 only unless it is dropped; 7.3 keeps `running_world`'s Fuseki default and runs
  `test_library_policy.py` and `test_generated_library_served.py` unedited; docs split into 7.4
  and 7.5.
- 2026-12-22 · closing round, second part · answered · OQ-1 (a): a dump at an older schema
  version keeps the in-memory path; a dump at the running version streams. OQ-2 (b): a later
  small change, outside this EPIC, says when the container lane must run.

## Attack 2 (streaming stages 3, 4, 6), 2026-12-22

- attack 2 · G1 · each stage 4 task moves the gates and overrides it stops firing (4.1 `:528`; 4.7 `:1303`, `:1312`, `:1653-1654`, `:1694`, adversarial `:484-490`); "green with no edit" dropped where false; old 4.8 removed.
- attack 2 · G2 · old 4.5 split into 4.5 (facade takes a source, older path `lambda: iter([parsed])`, `test_tc15e`), 4.6 (pass 2), 4.7 (pass 3), 4.8 (switch); BREAKING in 4.13, RISK-3 and the error matrix; OQ-5 opened for the owner.
- attack 2 · G3 · D-9 names who closes each temporary file (`dump`'s `finally`; `close_reader` for `Head`); INV-6 with tests in 4.1 and 4.4; RISK-14 for a tmpfs `/tmp`.
- attack 2 · G4 · the set of graph names replaced by the smallest offending name (`offending_graph`, 4.3); no memory bound claimed in D-9 or the spec delta.
- attack 2 · G5 · pass 2 collects, then checks in today's order (4.6, test of a foreign graph plus an application-class object); error row and 4.2 for the batch-relative line number.
- attack 2 · G6 · D-8 and error rows: a streamed 400 is read then `BadQuery`; `RemoteProtocolError` mid-iteration is `StoreUnavailable`; tests in 3.2.
- attack 2 · G7 · the import-fails row no longer says "unchanged"; RISK-13; spike point S-12 records Fuseki and GraphDB (unverified today).
- attack 2 · G8 · RISK-12; 3.4 tests the span on early close and on an anyio cancellation; wording now "passes through unchanged".
- attack 2 · G9 · D-6: per-test database names, `-k fuseki` way out, one GraphDB container per xdist worker (RISK-6, RISK-10); the 343 CSV rows edited by the task that changes their ids (6.1, 6.4 to 6.7; 12 in 6.6).
- attack 2 · G10 · 7.4 adds `data-flows.adoc`; 7.5 adds `access.adoc` and `telemetry.adoc`; new 7.6 regenerates `python-api.adoc` with `make docs-reference` (generated, no hand edit).
- attack 2 · G11 · RISK-9 extended: no bound on a dump's disk use, concurrent dumps multiply it, a slow spool keeps the export open; accepted.
- attack 2 · G12 · rdflib 7.6.0 read: one `bnode_context` dict passed to each parse keeps labels across batches (`ntriples.py:138-141`, `:304-324`); written into D-9 and 4.2; the 4.2 stop clause removed.
- attack 2 · surplus · helpers written once over the streamed members (3.5, after the implementers and port 3.1 to 3.4); old 4.7 removed. Stages 7, tasks 58.

## Gate run 1, 2026-12-22 (9.0/10, pass with gaps)

- gate 1 · gap 1 · tasks.md preamble gains a lane table (test, `make` target from the `Makefile`, what it still proves) for the callers of 3.6 to 3.11, `test_tc15e` (4.5) and the e2e world (7.3).
- gate 1 · gap 2 · D-8 names `QUAD_CHUNK_BYTES` in `testkit/fake_store.py` and `tenancy/services/tenant_archive.py`, 64 KiB as `CHUNK_BYTES` in `api/entrypoints/responses.py:44`; D-9 names `QUAD_BATCH_LINES` in `tenant_archive.py`, 10 000, assumed; tasks 3.1 and 4.2 cite them.
- gate 1 · gap 4 · the suite row states the date filter's fact (`xsd:date` `<`, a Jena extension) without another change's risk number; S-7 names the fields `query_within` sends without naming the change.
- gate 1 · gap 6 · 6.1's done-when states plainly that other files on `store` may be red under `graphdb` until 6.2 and 6.3, and that `make test-containers` runs at 6.8 only (fewer edits than an opt-in parameter).
- gate 1 · gap 8 · D-5 gives the ADR's full path; `python-api.adoc:3410` replaced by the symbol `Tenancy.restore` (design Context, OQ-5, task 7.6).
- 2026-12-22 · closing round, third part · answered · OQ-5 (a): `Tenancy.restore` breaks and takes only a source of batches; BREAKING in the changelog task.

## Delivery decisions

- 2026-12-23 · D-9 · `test_the_union_graph_names_read_no_more_than_the_dataset` goes on `fuseki_store`
  in task 2.3, added to D-7 item 3 · it records Jena's own `urn:x-arq:` graph names, which answer
  nothing on Oxigraph (probe, `inventory.md` finding 1), so no graph beyond the dataset is read on
  either store; task 1.6 adds that case for Oxigraph. Undo: leave it on `store` with a per-store
  expectation.
- 2026-12-23 · D-10 · the default graph not being the union on the Fuseki test container is taken from
  the container files (`inventory.md`), not from a running container; `make test-containers` at the
  stage close runs both. Undo: query the running container.
- 2026-12-23 · D-11 · `pyoxigraph` 0.5.13 sends outbound requests for `SERVICE` (query and update)
  and `LOAD` (update), with no option to switch it off (builder's loopback probe) · accepted as a
  documented risk, no code: the gated surface refuses `SERVICE` before `query_within`
  (`core/domain/client_query.py`), update texts are the toolkit's, Fuseki attempts `SERVICE` too,
  and an adapter builds and filters no SPARQL. Stage 3's `howto/serve.adoc` (task 3.6) says to
  restrict the process's outbound network. Undo: a task that refuses such texts in the adapter.
- 2026-12-23 · D-12 · a database's files live in `root/<name>/<generation>/`, not in `root/<name>`
  itself (narrows D-1 and D-4) · `pyoxigraph` keys its directory lock by the path string, so after
  a drop under a running query the name could not be created again and a half-made directory was
  left listed (builder's probe, INV-3). Undo: flat layout, with a drop that waits for reads.
- 2026-12-23 · D-13 · stage 1 runs its review and adversarial tester before the full gates, and the
  gates once, on the fixed head · the machine is heavily loaded and the owner's order is one gate run
  per stage. Undo: the stage loop's order.
- 2026-12-23 · D-14 · accepted Critical: a client query the gate admits, under 16 KB, segfaults the
  process inside `pyoxigraph` (review C1, tester 1) · the adapter gives the library a stack sized to
  the longest text it can be handed, and refuses nested triple terms in `import_quads` past a small
  depth; no public behaviour changes. External library, no fork. Undo: drop the thread and the bound.
- 2026-12-23 · D-15 · accepted Critical: a second process can drop and recreate a held database and
  the holder then loses acknowledged writes (review C2) · `drop_dataset` of a database this adapter
  has not opened takes its lock first, so a held one is `StoreUnavailable`. Undo: the unlocked drop.
- 2026-12-23 · D-16 · rejected under the floor, one line each in the follow-up issue: raw errors for
  a 256-character name and a damaged database (W1, tester 2 and 3), a symlink under the root
  (tester 4), a kept `BadQuery` holding the lock (tester 5), review W2 to W6; their failing tests
  are deleted. The follow-up issue: meaningfy-ws/rdf-persistence#1203.
- 2026-12-23 · D-17 · under D-14 a client query text over 128 KiB is `QueryRefused` on Oxigraph,
  whatever `max_query_bytes` says (default 16 KiB), and `import_quads` refuses triple terms nested
  past 8 · 1 MiB would reserve 4 GiB of stack a query; factor measured on x86-64, `pyoxigraph`
  0.5.13. Documented with task 3.6. Undo: a higher limit, or process isolation.
- 2026-12-23 · D-18 · open, with the owner (RISK-3): a triple held in two of `graphs` is answered
  once by Fuseki (`COUNT(*)` 1) and twice by Oxigraph (`COUNT(*)` 2) in `query_within`; no
  adapter-only way in `pyoxigraph` 0.5.13.
- 2026-12-23 · D-19 · closes D-18: the owner accepted the recommendation · merge stage 1 as it is,
  state the `COUNT(*)` difference in the port docstring and the spec delta, let stage 2 go on, and
  claim the public name (stage 3, task 3.1) only once the difference is stated in the docs. The
  upstream issue is drafted in `upstream-pyoxigraph-issue.md`, not filed: that needs the owner's
  yes. Undo: hold the EPIC until upstream deduplicates.
- 2026-12-23 · D-20 · accepted Critical (checker U1): the triple-term bound of `import_quads` is
  bypassed by a comment ended with a bare carriage return, and the process still dies · one fix now,
  no second pass.
- 2026-12-23 · D-21 · the difference of D-19 and the crash of D-14 are filed upstream, with the
  owner's yes, as oxigraph/oxigraph#2145 and #2146 · the port docstring is still to cite #2145.
- 2026-12-23 · D-22 · second-store held: the owner chose B (item 179) · stage 2 found queries
  evaluated differently (RISK-3): `pyoxigraph` 0.5.13 removes every solution under `NOT IN ()`
  (104 cases) and refuses a space before `(` after `CONCAT` or `COALESCE` (1 case); `ADD GRAPH` of
  a missing graph succeeds where Fuseki fails (1 case). No service SPARQL and no adapter text is
  changed; the drafts for the first two are in `upstream-pyoxigraph-issue.md`, not filed. Resume
  when `pyoxigraph` fixes them.
