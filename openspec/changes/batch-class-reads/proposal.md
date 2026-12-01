<!-- Parents: issue #594, left open by family-filters-follow-ups task 2.4b (from #587, F-S21).
     Code read on develop at b69e6a228. -->

# EPIC: measure a batch's class reads, and cut them only if they matter

## Appetite

**SMALL.** One measurement with its guard, one decision, and at most one service method and one
session read changed. One stage, one PR.

## Why

A batch of N replaces on a route whose class has descendants reads each aggregate's stored class
in its own short session while it plans (`Aggregates._plan` → `_replace_class`), then reads each
graph again when it commits (`_apply`). #594 asks whether those N reads matter before anything
changes. Nobody has measured them: the issue's worry is N sessions, but a session costs no store
call (`open_session` sends nothing, the tenant's store is cached), so the real cost is N extra
`READ_GRAPH` queries in a batch that already sends N.

## Solution outline

1. **Measure first.** A unit guard counts the graph reads of a batch of N replaces on the
   in-memory store (family route against a route without descendants), and a Fuseki perf test
   times both batches at N = 1, 10, 100. The numbers go to `evidence/measurement.md`.
2. **Decide by the threshold (DEC-2).** Under it, #594 closes with the guard and the perf
   budget, and no production code changes. Over it, build DEC-1's option (b): `write_all` reads
   the stored classes of its family replaces in one query before it plans, and the guard's
   expected count drops to N + 1.

Tests, anti-patterns, the error matrix and the risks are in the PLAN:
[design.md#test-plan](design.md#test-plan), [#anti-patterns](design.md#anti-patterns),
[#error-matrix](design.md#error-matrix), [#risks](design.md#risks).

## Key decisions

- **DEC-1 What to do about the N class reads** (accepted by the owner as recommended, 2026-11-30, as are DEC-2 and DEC-3).
  Context: the reads are linear and bounded by `max_roots` (500); a session is free, a query is
  not; generic-write-contract already accepted "a planning session per transformed batch
  operation" (its PD-7). Options: (a) close #594 as acceptable, the measurement kept as a guard;
  (b) one `VALUES` query up front for the stored classes of every family replace without a
  transformer, in one session, the transformer sessions left alone; (c) one session across the
  whole plan. **Recommended: (b), built only when the measurement exceeds DEC-2; otherwise (a).**
  Reason: (b) is the only option that removes queries (N family reads become one) and it stays
  inside `Aggregates` with one caller (`TenantApi.transactions`). (c) removes no query, since a
  session costs none, and it would either nest the transformer's own session (PD-7 step 4) or
  hold one session open across every operation's validation and transformers. Rejected also:
  reusing the planning reads at commit time (a stale read under the transaction's guard).
- **DEC-2 The threshold.** Context: the count is known in advance (about 2N against N), so a
  count cannot say whether the reads matter; time on a real store can. Options: a query-count
  limit; a wall-clock ratio on Fuseki; an absolute budget. **Recommended: the ratio.** Build (b)
  when, on Fuseki at N = 100, the median of 5 rounds of the family batch exceeds 1.25 times the
  median of the no-descendant batch; a ratio between 1.25 and 1.35 is run once more and, still
  there, goes to the owner (design PD-3). Reason: it answers "do they matter" relative to what the
  batch costs anyway and holds on a faster or slower machine; an absolute budget would not.
- **DEC-3 Transformed families keep today's path** (applies only if (b) is built). Context:
  F-S21 hands the class read's graph to the transformer, so a transformed family replace reads
  once. Options: include them in the up-front query (their transformer would then read the graph
  again: no saving, one more query); leave them out. **Recommended: leave them out.**

## Rabbit-holes

- Caching `get_graph` in a session, or carrying planning reads into the commit: each changes what
  a guard sees and is a different change.
- Timing on the in-memory store: its reads cost nothing, so only Fuseki can decide DEC-2.

## No-gos

- No change to the single-route replace (`Aggregates.replace`), to the transformer's session
  contract (generic-write-contract PD-7) or to the commit pass.
- No change to the router (`TenantApi._plan`, `_version_of`), nor to the read an `If-Match: *`
  costs per operation.
- No new setting or limit; `max_roots` stays as it is.

---

## What Changes

- Always: a unit guard of a batch's graph reads (`tests/unit/api/test_subclass_under_parent_path.py`,
  helper in `tests/unit/api/subclass_issue.py`), a Fuseki perf test
  (`tests/perf/store/test_batch_class_reads_cost.py`, new) and `evidence/measurement.md`.
- Only over the threshold: `Aggregates.write_all` and `_plan` take the stored classes from one
  up-front read; `Session.root_types(iris)` (new generic read, one `VALUES` query); the session's
  list of generic reads in `architecture/index.adoc`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none: a batch answers exactly as before; only the number of store reads changes, design D-4)

**As delivered:** the "always" part only. On Fuseki a batch of 100 replaces took 1.11 times as long
on `magazines` as on `books`, under DEC-2's 1.25, so DEC-1 (a) holds and nothing "over the
threshold" was built (design D-2, [evidence/measurement.md](evidence/measurement.md)).

## Impact

- Under the threshold (as delivered): tests and evidence only.
- Over it: `rdf_persistence/api/services/aggregates.py`, `rdf_persistence/persistence/services/session.py`
  (one public read added to `Session`), one docs page. No API, schema or generated artefact.
