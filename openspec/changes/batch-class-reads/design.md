# Design: batch-class-reads

> Derives from: EPIC `batch-class-reads` (proposal.md, DEC-1 to DEC-3). Issue #594.
> DEC-1, DEC-2 and DEC-3 accepted by the owner as recommended, 2026-11-30 (inputs/qa.md).

## Context

Facts on `develop` at `b69e6a228`:

- `TenantApi.transactions` (`router.py` l.466) refuses more than `mapper.max_roots` operations
  (default 500), plans each in `TenantApi._plan` (with one strong `If-Match` tag it reads
  nothing), then calls `Aggregates.write_all`, its only caller.
- `write_all` (`aggregates.py` l.314) plans each write in `_plan` (l.363); for a PUT `_plan`
  calls `_replace_class` (l.80), which, for a class with descendants, opens a session and sends
  one `READ_GRAPH`, then `_transformed`, which opens its own session only for a class with a
  transformer and reuses the graph read (F-S21). The commit pass `_apply` (l.399) sends one more
  `READ_GRAPH` per replace in the transaction's session.
- `open_session` (`session.py` l.2127) only builds a `Session`; `tenant_session` caches the store
  per tenant. A session costs no store call; a `get_graph` costs one query.
- **H-1** (to be confirmed by TC-1): a batch of N replaces sends 2N `READ_GRAPH` on `magazines`
  (family) and N on `books` (no descendant). T8 already pins the single-route count (3 and 2).
- `ToyService` wires no write transformer unless a test passes `write_transformers`, so both
  routes plan without a transformer session; the perf fixtures live in
  `tests/integration/conftest.py` (`toolkit`, `store`) and `tests/integration/api/conftest.py`.

## Decisions

### PD-1

**The guard (always).** `batch_graph_reads(scene, iris)` in `subclass_issue.py` sums
`stored_graph_reads` over the IRIs. The test stores N magazines, sends one batch of N PUTs with a
strong `If-Match` each, asserts 200 and the count of H-1; the same for N books.

### PD-2

**The measurement (always).** `tests/perf/store/test_batch_class_reads_cost.py` serves the toy
over Fuseki (`ToyService` with the fixtures named in Context), stores N magazines and N books
through `kit.session` (as built: by `POST`, see [D-4](#delivery-decisions)), and runs 5 rounds per N in (1, 10, 100), the two routes alternating, each
round with the versions the last one answered. The ratio is the median batch time on `magazines`
over the median on `books`, per N; N = 1 and 10 are recorded only. It prints both and asserts
`ratio <= RATIO_BUDGET = 1.25` at N = 100 (DEC-2). The lead copies the numbers to
`evidence/measurement.md`.

### PD-3

**The decision.** Ratio ≤ 1.25: DEC-1 (a); tasks 2.x are struck with the measurement as the
reason. Ratio > 1.35: build (b). Between (noise, RISK-1): one more run; still between, the owner
decides with the numbers, and if the owner keeps (a), `RATIO_BUDGET` becomes 1.35 so the kept
test passes on the state it guards.

### PD-4

**Option (b), built only over the threshold.**

1. `Session.root_types(iris: Sequence[str]) -> dict[str, set[str]]`: one query
   `SELECT ?root ?type WHERE { VALUES (?root ?g) { … } GRAPH ?g { ?root rdf:type ?type } }`;
   every asked IRI is a key, an unstored one with no types; no IRI, no query.
2. `write_all`, before its loop: the IRIs of its PUTs whose class has descendants and no
   transformer (DEC-3); if any, one `tenant_session(tenant, principal, may_read=may_read)` reads
   `root_types`. `_plan` takes the map.
3. `_plan`, for an IRI in the map: `documents.serves(cls, types)` or `NotFound` (404, as
   `_require_class`), then `kind = documents.stored_class(cls, types)`, `stored = None`. Every
   other PUT keeps `_replace_class`. The check runs in `_plan`, after `at(i)`, so refusals keep
   their order and their `Operation-Index`.
4. TC-1's expected count becomes N `READ_GRAPH` plus one `root_types` query.

### PD-5

**No spec delta** (`skip_specs: true` in `.openspec.yaml`). A batch answers as before (statuses,
bodies, refusals and their index); only the number of reads changes, which no requirement of
`rp-service-api` states.

## Worked example

A batch of 3 replaces on `magazines`, no transformer. Today: 3 class reads + 3 commit reads = 6
queries. With (b): 1 `root_types` + 3 commit reads = 4. On `books`: 3, before and after.

## Anti-patterns

| Do not | Instead | Because |
|---|---|---|
| Hold one session across the plan (option c) | one `root_types` query ([PD-4](#pd-4)) | it saves no query and nests the transformer's session (generic-write-contract PD-7) |
| Put transformed families in the up-front read | leave them on `_replace_class` | their transformer reads the graph again: one more query, not one less (DEC-3) |
| Raise `NotFound` from the up-front read | check the map in `_plan`, after `at(i)` | an earlier operation's 422 would lose to a later 404; the index would be wrong |
| Assert wall-clock time in the unit lane | count queries there, time in `tests/perf/store` | the in-memory store's reads cost nothing |
| Build (b) before [PD-3](#pd-3) says so | measure first | the issue asks for it |

## Error matrix

With (b); without it every row is today's behaviour and TC-5 keeps it.

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| Operation k's aggregate is not stored | no types for its IRI in the map | 404 `not-found`, `Operation-Index: k` | none: nothing is written |
| Operation k's IRI holds a class outside the route's family | `documents.serves` false | 404, index k | none |
| Operation j < k has an invalid body, k is not stored | `_plan` of j runs first | 422 at j | none |
| The aggregate is deleted or re-typed after the up-front read | `_apply`'s `get_graph` and `_require_class`, the version guard | 404 or 409, as today | none: the transaction sends nothing |
| No PUT on a family route without a transformer | the IRI list is empty | no session, no query | not needed |

## Test plan

| TC | Scenario | Succeeds when | Fails when | Where |
|---|---|---|---|---|
| TC-1 | batch of N = 1, 10 PUTs, magazines and books | count equals H-1 (after (b): PD-4 step 4) | any other count, or a non-200 | `tests/unit/api/test_subclass_under_parent_path.py` |
| TC-2 | Fuseki, N = 1, 10, 100 | ratio at 100 ≤ 1.25 | ratio > 1.25: the build trigger (PD-3) | `tests/perf/store/test_batch_class_reads_cost.py`, `make test-perf` |
| TC-3 | (b) `root_types`: two stored, one unstored, empty list | types per IRI, empty set, no query | a missing key or a query for no IRI | `tests/unit/persistence/` (new file) |
| TC-4 | (b) error rows 1 to 3 through `rp-transactions` (row 2: a `Book` graph stored at an IRI minted under `magazines`) | status and index as the matrix | another status or index | the unit file of TC-1 |
| TC-5 | (b) existing batch and T8 tests | unchanged | any change | `tests/unit/api/test_write_all.py`, T8 |

Red first: TC-1 is a guard of today's counts (it passes at once, D-1); TC-3 and TC-4 red before
PD-4. Checked by `uv run pytest <file>`, `make lint`, the task gate `make test-changed
check-quality`; TC-2 by `make test-perf` (Fuseki, the lead).

## Risks

- **RISK-1 Timing noise** (outside: the shared machine and other repositories' runs; likelihood
  medium, impact low). Medians of 5, routes alternating, the 1.25 to 1.35 band to the owner
  (PD-3).
- **RISK-2 The two routes differ in more than the class read** (body size, shapes; likelihood
  high, impact low: the ratio carries some validation cost). Similar-size bodies; the ratio is
  read with TC-1's counts beside it. Accept.
- **RISK-3 The perf lane is not in CI** (`make test-perf` is outside `check-all`; likely, impact
  low), so TC-2 can rot. Accept: TC-1, in the unit lane, guards the count.
- **RISK-4 H-1 is wrong** (a guard reads too; likelihood low, impact low). TC-1 pins what it
  observes and D-1 records it; the decision rests on TC-2.

## Delivery decisions

- **D-1** TC-1 observes H-1 exactly: a batch of N replaces reads the stored graphs 2N times on
  `magazines` (2 and 20 at N = 1 and 10) and N times on `books` (1 and 10). The guard pins them.
- **D-2** TC-2 on Fuseki, medians of 5 rounds: N = 1: 0.236 s against 0.281 s (0.84); N = 10:
  0.972 s against 0.607 s (1.60, recorded only); N = 100: 6.747 s against 6.069 s, **ratio 1.11**.
  Re-run after the rebase onto the merged `toy-service-without-workarounds`: 0.98, 1.75, **1.08**.
  Under 1.25, so PD-3 gives DEC-1 (a): no production code changes, tasks 2.1 to 2.3 are struck,
  TC-1 and TC-2 stay as the guard. Details: [evidence/measurement.md](evidence/measurement.md).
- **D-3** The lead ran TC-2 with the flags of `make test-perf` restricted to its file, not the
  whole perf folder: the other perf tests (a tenant of 5 000 books) measure nothing this change
  decides and would have doubled the Fuseki time on the shared machine.
- **D-4** TC-2 creates its aggregates by `POST`, not through `kit.session` (PD-2), each route with
  its own body (a magazine holds only `label` and `description`; a book adds `authors` and
  `genre`). Only the set-up differs; the timed batch is as PD-2 says.
- **D-5** Builders read and edited by absolute worktree path, without Serena: the session's Serena
  project is the main checkout (`develop/agents.adoc#serena-worktree`).
- **D-6** Builders ran their test file and `make lint check-quality`, not `make test-changed`
  (rule P-0049, which supersedes the task gate named in `tasks.md`); so no `make test-seed`
  (P-0022).
- **D-7** Review (one L2+L3 pass, no Critical). Lead-fixed as light chores in the spine: W1 (the
  ratio is biased low by the larger book body, now stated in `evidence/measurement.md`), W2 (the
  N = 10 explanation was wrong; now "unexplained"), S1 (branch name in `tasks.md`), S2 (PD-2 points
  at D-4).

- **D-8** After the rebase TC-2 overran pytest-timeout's 120 s default on the busier machine (the
  first run fitted). The test carries `@pytest.mark.timeout(600)`; it then took 217 s in all.

Under the floor (not fixed, follow-up issue):

- W3: TC-2 hard-fails at 1.25 on a single run, while PD-3 says a ratio between 1.25 and 1.35 is
  re-run, then goes to the owner. A noisy machine can turn `make test-perf` red where PD-3 says
  "run again" (perf lane outside CI, RISK-3).
- W2, optional part: record the 5 per-round times per cell and discard one warm-up round, so the
  N = 10 ratio (1.60 and 1.75 on two runs) can be judged.
- S3: TC-2 also writes its table to `temp/batch-class-reads-measurement.txt`, duplicating the
  printed table; kept, so the lead can read the numbers without `-s`.
