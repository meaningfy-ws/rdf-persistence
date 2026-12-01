<!-- Parents: issues #620, #608, #607, #516 (the open items of #252, #192, #189, #125 are triaged,
     none is in scope). No consumer need. Code read on develop at 6561fd18a. -->

# EPIC: sweep the review floors

## Appetite

**SMALL.** No new concept and no behaviour change: tests, docstrings, docs, two tooling
refactors, one spec scenario for behaviour that already exists, and four small refactors of the
batch route. Two stages, one PR each (DEC-5).

## Why

Eight issues hold review findings left "under the floor" by past changes. Some were done since,
some were parked behind a trigger, and the issues no longer say which. Left as they are, they read
as open debt that nobody can size, and the real open items (a test that proves less than its name,
a how-to table that misses three statuses, a refactor the review already designed) wait
indefinitely. [inputs/triage.md](inputs/triage.md) checked every item against `develop`: 26 are
still open and worth doing now; the rest are done (most of #252, #192, #189 and #125's non-load
items, by `review-floors` and `floor-behaviour-fixes`), wait on a trigger, are not worth doing, or
belong to another issue. This change does those 26; with it, #620, #608, #607 and #516 can close
on merge and #192 and #189 at once.

## Solution outline

1. **Stage 1, no production code but docstrings.** The tooling tidies of #620; the cascade's
   docstrings, how-to and spec of #608 (plus #516's cold-read notes on the same pages); the
   transition route tests, map rows and refusal table of #607; `assert_problem` for an `in-use`
   body and the rest of `serve.adoc#transactions` from #516.
2. **Stage 2, the batch route's code tidies** from #516: the reach into `_version_of`, the
   `assert`, the hand-set `Operation-Index`, the rules `write_all` repeats; a characterisation test
   that a planned write missing a field stores nothing; and the unused `caller` of #607.
3. **The issues** (lead; approved by the owner on 2026-12-01): #189 and #192 closed now, the
   rest after the merge, as the per-issue proposal at the end of
   [inputs/triage.md](inputs/triage.md) says.

Tests, the error matrix and the risks are in the PLAN: [design.md#tests](design.md#tests),
[#error-matrix](design.md#error-matrix), [#risks](design.md#risks).

## Key decisions

Each decided by the owner on 2026-12-01, as recommended (`inputs/qa.md`); the rejected options
stay rejected.

- **DEC-1 Scope is the triage's "b" items only.** Evidence: [inputs/triage.md](inputs/triage.md).
  Options: all b items (recommended); docs and tests only (`qa.md` Q-1 b). Reason: every b item
  has a fix the review already named, and the code items are a few lines each.
- **DEC-2 No behaviour changes; no Gherkin.** The one spec delta adds a scenario for existing
  behaviour (a member removed before the cascade added its removal is skipped) and mends a line
  break; it is proven by existing unit tests, now mapped as `scenario`. Evidence:
  `tests/unit/collaboration/test_collaboration_cascade.py` (`test_a_member_that_is_already_gone_is_skipped`,
  `test_a_member_that_goes_after_the_heads_is_skipped_too`). Rejected: a feature file restating a
  unit-tested scenario (Q-10 b).
- **DEC-3 "Another class" is proven with a flat IRI policy** (Q-5 a). Evidence:
  `tests/unit/api/test_cascade_delete_route.py:225` uses `IriPolicy(aggregate_template="{tenant}/{id}")`
  for the same claim. Rejected: renaming the tests (they would then prove a weaker requirement).
- **DEC-4 Leftovers move, they are not done here.** The referrer query costs (252-b, 252-c,
  516-5) stay in #252 behind their trigger (Q-2 a); 192-c, d, g and `router.py`'s size go to #630
  (Q-3 a); 516-2 gets no code change, only one doc sentence (design D-10), and 516-11 closes as
  won't do (Q-4 a); #125's load items stay in #125 (brief).
- **DEC-5 Two stages** (Q-6 a): stage 2 holds every production-code edit, so it alone is exposed
  to #630's restructuring.
- **DEC-6 516-3 characterises, it does not fix.** Reading the code says a missing field is refused
  (a `""` version never matches; a `""` IRI or body is not a valid aggregate). The test proves it;
  if it finds a write that stores, the builder stops and the lead brings it to the owner as a new
  item (Q-9 a). Rejected: an explicit `InvalidBody` per missing field (a behaviour change for a
  state no route can produce).

## Rabbit-holes

- The referrer queries (252-b, 252-c, 516-5): changing them needs the predicate "this class or a
  descendant refuses deletion"; a wrong one leaks referrer names (review-floors OPEN-2). Not here.
- Moving `_written_class`'s id check (516-7, design D-6): its checks' order decides the `detail`
  of an operation wrong on two counts; replace the `assert` in place, leave the order alone.
- A router split: stage 2 edits `router.py` in place; it neither splits nor moves it (#630's).

## No-gos

- No change to what any route, method or check answers; no new refusal; no OpenAPI or model
  change (no `make generate`).
- No code change for 516-2 (its doc sentence is in D-10); none of 252-b, 252-c, 516-5, 192-c, 192-d, 192-g, #125's load items, #235/#515, #629.
- No GitHub issue edit by a builder or the planner; the lead does them, as approved.
- No reshaping of `router.py` or the generator's modules (#630).

---

## What Changes

- Tooling: a fixer test case after a code span; `check_changelog` reads `top` from its parsed
  sections and gets a helper for the repeated-heading check; `refresh_map.check` returns the row
  count; the directory-link case moves to its own test.
- Cascade: two docstrings, six how-to fixes, one spec scenario and its map row.
- Transitions: three tests made to prove their names, map rows fixed and added, the move's refusal
  table completed, the unused `caller` dropped.
- Batch route: `Operation-Index` marked by one helper, no `assert`, a shared version reader, the
  shared create/replace rules in `Aggregates`, a characterisation test; `assert_problem` can
  validate an `in-use` body; `serve.adoc#transactions` completed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-reference-collections`: the cascade requirement gains the scenario for the skip moment, and
  its text loses a stray line break; the behaviour is unchanged.

## Impact

Code: `docs/tools/check_docs.py`, `tests/audit/refresh_map.py`,
`rdf_persistence/collaboration/services/reference_collections.py` (docstrings),
`rdf_persistence/api/entrypoints/router.py`, `rdf_persistence/api/services/aggregates.py`.
Tests: `tests/unit/tooling/`, `tests/unit/api/`, `tests/toy_service.py`,
`tests/unit/api/transition_scene.py`, `tests/audit/scenario-map.csv`. Docs:
`howto/reference-collections.adoc`, `howto/workflow.adoc`, `user-manual/serve.adoc`. No consumer
impact: no public symbol changes (`DocumentApi` and `TenantApi` are not in
`tests/fixtures/public-surface.json`).
