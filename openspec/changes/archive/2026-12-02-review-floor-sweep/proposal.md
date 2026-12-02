<!-- Parents: issues #620, #608, #607, #516 (the open items of #252, #192, #189, #125 are triaged,
     none is in scope). No consumer need. Code read on develop at 6561fd18a.
     Amendment 2026-12-01 (develop b57109fbb): #643, #644, #645, the follow-ups of the delivered
     collections-of-route (its design.md, Review findings W3, S7, F-2). -->

> **Amendment (2026-12-01):** #643, #644, #645 and the same defect in `collection_class` and
> `located` (Q-13 b), decided by the owner (`inputs/qa.md` Round 2); re-planned as a stage 3 with
> a MEDIUM appetite (DEC-10) and the rule's new home (DEC-9's module), both decided by the owner
> on 2026-12-01 as recommended (Round 3).
> Stages 1 and 2 stand as decided.

# EPIC: sweep the review floors

## Appetite

**MEDIUM** (was SMALL; DEC-10). Stages 1 and 2 as decided: no new concept and no
behaviour change: tests, docstrings, docs, two tooling refactors, one spec scenario for behaviour
that already exists, and four small refactors of the batch route. Stage 3 (the amendment): one
class rule shared by the collections route, the referrers' address and the collection checks,
two subclass collections in the toy (a fixture schema change, `make generate`), a testkit
argument and a test trim. Three stages, one PR each (DEC-5, DEC-10).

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
3. **Stage 3, one class rule** (amendment, DEC-7 to DEC-10): the toy gains two subclass
   collections (lead, `make generate`); the "most specific class" rule moves from `Documents` to
   one shared module; the collections route (#644), the referrers' address and `collection_class`
   (Q-13 b) use it; `fake_session` takes a `database` (#645); the route's unit tests the feature
   file repeats go (#643).
4. **The issues** (lead; approved by the owner on 2026-12-01): #189 and #192 closed now, the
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

- **DEC-7 #643, #644 and #645 join this change after stage 1; #644 is a behaviour change**
  (Q-11 a). Decided by the owner on 2026-12-01, as recommended. It narrows DEC-2 and the first
  No-go for the amendment only: spec deltas and feature files. Evidence: `inputs/triage.md`
  *Amendment*. Rejected: #644 in its own TINY change (Q-11 b).
- **DEC-8 The fixes are proven over HTTP on an extended toy** (Q-12). Decided by the owner on
  2026-12-01, changed from the planner's recommendation (unit tests over toy copies): the toy
  library gains `SpecialShelf` (is_a `Shelf`, no path) and `StudyShelf` (is_a `Shelf`, its own
  path), a lead-only fixture schema change (`make generate`, goldens, snapshot); a holder or
  collection stored with two types stays a unit test (the write path writes one type,
  `persistence/services/mapper.py:249`).
- **DEC-9 One rule for "the most specific class", used by the route, the referrers' address and
  the collection checks** (Q-13 b, Q-14 a, Q-17). Scope decided by the owner on 2026-12-01
  (changed from the recommendation: fix `collection_class` and `located` here). Its home was
  decided by the owner on 2026-12-01 as recommended, (a); evidence: `collaboration/services` must
  not import `api` and both import `schema/services` (design details D-13). Options (Q-19): (a) a new `schema/services/specificity.py` that `Documents` delegates to
  (recommended: no manifest input, both packages reach it); (b) `schema_structure.py` (a manifest
  input); (c) `referrer_naming.py`.
- **DEC-10 Stage 3, MEDIUM** (Q-18). Decided by the owner on 2026-12-01 as recommended, (a); evidence:
  `design.md` past SMALL's byte budget, a fixture schema change and three behaviour changes.
  Options: (a) stage 2 stays the batch-route refactor, the amendment is
  stage 3, one PR, after stage 2 (recommended: a refactor PR and a behaviour PR read apart, and both
  edit `router.py`); (b) one stage 2 with everything; (c) the amendment as its own change.

## Rabbit-holes

- The referrer queries (252-b, 252-c, 516-5): changing them needs the predicate "this class or a
  descendant refuses deletion"; a wrong one leaks referrer names (review-floors OPEN-2). Not here.
- Moving `_written_class`'s id check (516-7, design D-6): its checks' order decides the `detail`
  of an operation wrong on two counts; replace the `assert` in place, leave the order alone.
- A router split: stage 2 edits `router.py` in place; it neither splits nor moves it (#630's).
- A fourth "most specific" rule: every user calls the one in `specificity.py` (DEC-9); `Documents`
  keeps its methods and delegates.
- A referrer stored with two types is listed twice (`named`): a listing change, not the address;
  a follow-up (Q-20).
- Hand-merging the toy's generated files or goldens on a rebase: take `develop`'s side and
  regenerate (RISK-7).

## No-gos

- No change to what any route, method or check answers, except stage 3's class and address of a
  subclass collection or referrer (DEC-7, DEC-9); no new refusal; no change to the toolkit's
  models or OpenAPI; the only `make generate` is stage 3's, for the toy fixture (DEC-8).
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
- Amendment (stage 3): the toy gains `SpecialShelf` and `StudyShelf`; one "most specific class"
  rule in `schema/services/specificity.py`, used by `Documents`, the `…/collections` route, the
  referrers' address (`located`) and `collection_class`; `testkit.fake_session` takes `database`
  (additive); four route unit tests the feature file repeats are dropped.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-reference-collections`: the cascade requirement gains the scenario for the skip moment, and
  its text loses a stray line break; the behaviour is unchanged.
- `rp-reference-collections` (amendment, DEC-9): the nesting requirement says a stored
  collection's class is its most specific collection class, with two scenarios.
- `rp-service-api` (amendment, DEC-7, DEC-9): the collections route's requirement says which class
  names a holder and where it is addressed (three scenarios); "A referrer says where to read it"
  addresses a subclass at its most specific served root (one scenario).

## Impact

Code: `docs/tools/check_docs.py`, `tests/audit/refresh_map.py`,
`rdf_persistence/collaboration/services/reference_collections.py` (docstrings),
`rdf_persistence/api/entrypoints/router.py`, `rdf_persistence/api/services/aggregates.py`.
Tests: `tests/unit/tooling/`, `tests/unit/api/`, `tests/toy_service.py`,
`tests/unit/api/transition_scene.py`, `tests/audit/scenario-map.csv`. Docs:
`howto/reference-collections.adoc`, `howto/workflow.adoc`, `user-manual/serve.adoc`. No consumer
impact: no public symbol changes (`DocumentApi` and `TenantApi` are not in
`tests/fixtures/public-surface.json`).
Amendment (stage 3): `rdf_persistence/schema/services/specificity.py` (new),
`api/services/documents.py` (delegates), `router.py`'s `collection_items`,
`collaboration/services/referrer_naming.py` (`located`), `reference_collections.py` and
`write_guards.py` (`collection_class`), `testkit/fakes.py`; the toy fixture
`tests/fixtures/library/books.yaml` and everything `make generate` writes from it, the served
goldens and the tests that enumerate the toy (design details D-15); new unit and feature tests;
`user-manual/test.adoc`. Consumer impact: a new optional testkit argument; a subclass collection
or referrer gets its own class name and the address the router reads it at, and a collection
stored with two types decodes as the subclass (CHANGELOG *Fixed*).

## As delivered

| Stage | PR | State |
|---|---|---|
| 1: tooling, tests, docs and docstrings (#620, #608, #607, #516) | #676 | merged |
| 2: the batch route's tidies (#516, #607) | #687 | merged |
| 3: one most-specific rule, subclass collections (#643, #644, #645, Q-13 b) | stage 3's PR | merged with this text |

What Changes, Capabilities and Impact hold as written, with these differences (design.md,
Delivery decisions D-18 to D-21 and the reviews):
- Stage 2 kept one adversarial probe the owner asked for (D-20), `test_batch_refactor_attack.py`.
- Stage 3: `most_specific` takes an optional `family_iris`, so `Documents` keeps its precomputed
  family table (F1); `served_root` has no `roots` option (F2); five more pages state the new
  address rule (`architecture/api.adoc`, `howto/reverse-references.adoc`,
  `user-manual/store-and-read.adoc`, `reference/http-api.adoc`, `howto/reference-collections.adoc`,
  F3); shared feature steps and the graph compare moved to non-test helper modules
  (`tests/feature/holder_steps.py`, `tests/unit/api/graph_helpers.py`); the toy's enumerations the
  D-15 table missed were edited with it (`test_openapi.py`, `test_write_guards.py`,
  `test_collection_members_route.py`, `tests/unit/layout_table.py`, `test_lock.py`).
- Late: the checker of stages 1 and 2 (MEDIUM's review set has one per stage) did not run at its
  stage; it ran after the archive (2026-12-02): both pass (design.md, Delivery decisions). Stage 3's
  ran in its stage (pass). Stage 2's fix pass skipped a second `make check-all` (P-0049), which let
  a cross-test import reach `develop`: `test_no_cross_test_imports` red from #687 until #689.
- Acceptance demo: skipped by the owner, recorded in `evidence/acceptance.md`.
- Out of scope, opened as follow-up issues: a referrer stored with two types is listed twice
  (#691, Q-20); a `StudyShelf` created through `POST …/shelves` is addressed at `study-shelves`
  (#693, D-21); `aggregate_validators._most_specific` is an older, stricter second rule (#694, the
  full review).
