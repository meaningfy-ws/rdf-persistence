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

- 2026-12-22 · D-10 · stage 1 works on `feature/second-store` in one EPIC worktree, not `feat/second-store-<n>`
  as `tasks.md`'s preamble says: the branch rule of `meaningfy-git-workflow` allows no `feat/`
  prefix. Undo: rename the branch before the PR merges.
- 2026-12-22 · D-11 · task 1.1 found that `tests/audit/scenario-map.csv` is generated (`make scenario-map`) and
  keyed without parameter ids. Stage 6 runs that target and edits no row by hand (D-6 and the
  `tasks.md` preamble say otherwise). Undo: none needed, no code yet.
- 2026-12-22 · D-12 · the CRITICAL impact of `Store`, `ToolkitStore` and `TracedStore` (152 symbols) is the
  port change the EPIC is for (RISK-3, accepted); reported to the owner, not a stop by itself.
- 2026-12-22 · stage 1 · spike: S-1 to S-5 and S-9 to S-11 pass, S-8 licence passes, **S-6 and S-7
  fail** (`spike.md`). By task 1.2's rule the EPIC is stopped until the owner records go or stop
  (task 1.3); the question is under Open in `handover.md`.
- 2026-12-22 · D-13 · the stage check found the S-6 reductions misreported (the `FILTER` had been dropped) and an
  S-7 server setting untried; one fix run. S-6: only the `CONCAT(STRUUID(), …)` rewrite gives
  distinct tokens on both stores; S-7: the setting changed nothing. Both verdicts stay.
- Upstream (this repository): two faults in `query_within` found by the spike, filed as issues.
- 2026-12-22 · D-14 · stop (task 1.3): the owner first answered a (re-spike with a query rewrite and
  an adapter clock), then replaced that answer: Oxigraph is the second store (PR #1201), GraphDB is
  parked. The re-spike is stopped unfinished (`spike.md`); PR #1200 stays open, unmerged; no stage
  starts from the GraphDB plan.
