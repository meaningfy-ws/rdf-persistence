<!-- Parents: issues #1057, #949, #692, #969, #698 (item 2); #1050 triaged, not in scope (DEC-3).
     No consumer need. Code read on develop at 7c5d1b882. Seed: inputs/seed.md. Triage:
     inputs/triage.md. -->

# EPIC: sweep the review floors, again

> **Shaped 2026-12-18** by the planner on the owner's delegation ("take decisions yourself"); every
> choice is under *Open questions* for the owner to overrule at the PLAN's sign-off. The PLAN is
> not derived yet.

**Golden-thread parent:** `review-floor-sweep` (archived 2026-12-02), whose pattern this change
repeats; the portfolio review of 2026-12-18 (`openspec/changes/README.md`, § The portfolio review);
the archived changes whose floors the issues hold: `robustness-at-run-time` (#1057),
`split-the-api-kit` (#949), `write-rule-hidden-matches` (#692), `generic-api-client-types` (#698).

**Starts after:** none

## Appetite

**MEDIUM**, three stages, one PR each (DEC-4). No new concept and no behaviour change: 31 items
that the triage found still true, of which 22 are tests, docs and tooling, 8 are small refactors
and one is a plain fix of a flaky test. The seed guessed SMALL to MEDIUM by the count of items
that survive; 31 survive (DEC-1). Stage 1 is TINY on its own: the flaky test (DEC-2).

## Why

Five issues hold review findings that "work today but read or prove less than they should", and
no open change owns them. [inputs/triage.md](inputs/triage.md) checked all 49 rows against the
checkout: 31 are still true and worth doing, 9 are already done (eight of #692's nine boxes, one
of #949's), 8 are still true but stay in their issue, and 1 has no action. The issues do not say
which is which, so the debt cannot be sized, and one of them, #969, makes a gate fail now and then
on code that did not change. Left as they are, the test that proves less than its name and the
repeated `"with"` keep costing a reader each time. This change does the 31 and lets #969 and #692
close.

## Solution outline

1. **Stage 1, a plain fix** (DEC-2): #969. The deep-braces parse test runs between `gc.collect()`
   and `gc.disable()`, with the collector back on in a `finally`, so a collection never fires near
   the pinned recursion limit.
2. **Stage 2, tests, docs and tooling, no production code** (22 items): the sharper and the missing
   tests of `robustness-at-run-time` (#1057 R-1, R-2, R-6 to R-10, R-13, R-21, R-22, R-24, R-27,
   R-38b), its docs and docstring (R-12, R-16, R-28 and the recorded 404-first order of R-23), and
   #949's face-helper fold, positive control, two parts-test cases, the `.importlinter` comment and
   a bad-query case for `GET …/comments`. Test-first does not apply to a test that is the change;
   each sharpened test is shown to fail on a planted fault where it claims to catch one.
3. **Stage 3, small refactors, behaviour preserved** (8 items): the repeated `"with"` and
   `["label"]` become constants beside `DEEP` (#698 item 2); `_transformed` and `_replace_triples`
   read `tenant`, `principal` and `guard` from the session; `Session.completed` tests `is None`
   (R-26, R-38a); `tenant_dump` imports public names from `tenant_archive` and one helper builds
   the budget refusal (R-32, R-34); the two kit-parts tests no longer use the shim of
   `aggregate_validators` and the shim goes (#692 S11); `checked_families` refuses a bare string
   by name (#949 6b, DEC-7). Stage 2's tests guard these edits, which is why it comes first (DEC-4).
4. **The issues** (the lead, as approved): #969 closes at stage 1 and #692 at stage 3; the other
   issues are ticked and keep their left-over items, as the end of
   [inputs/triage.md](inputs/triage.md) says (DEC-8).

Tests, the error matrix and the risks are in the PLAN, not here.

## Key decisions

All taken by the planner on the owner's delegation, 2026-12-18; each has its options under
*Open questions*.

- **DEC-1 Scope is the triage's "true, in" rows only.** Evidence: [inputs/triage.md](inputs/triage.md)
  totals (31 in, 8 out, 9 done, 1 n/a). A row "done" or "n/a" is not redone; a row "out" is named
  in No-gos. Recommended over taking every checkbox: three of the eight "out" rows need a design
  decision, two need `make generate` and one waits for a trigger.
- **DEC-2 #969 is stage 1, alone.** A flaky test is a gate failing on unchanged code
  (`tests/unit/migrations/test_migration_files_adversarial.py`); its fix is one test file and
  waits for nothing, so it lands first and can merge before the rest is reviewed.
- **DEC-3 #1050 is not in this change.** Its factory goes to `schema/services/vocabulary.py`, a
  generator input (`make generate`, a stop for every pytest session), and `split-the-themes` D-4
  moves the factories to `schema/services/template_terms.py` in its task 3.3, which is not done.
  Done before, it would be moved by stage 3 of that change; done in this change, it would hold
  this change's start. It stays a small refactor in its issue, for the first outbox edit after
  `split-the-themes` stage 3 (AGENTS.md: a small change outside an EPIC).
- **DEC-4 Tests before refactors: stage 2, then stage 3.** The refactors of stage 3 edit the write
  path (`Aggregates`), the dump's helpers and a shim; the tests of stage 2 (R-22, R-24, R-8) say
  what must still hold. The stages are PR-sized and touch disjoint files.
- **DEC-5 R-23 is recorded, not narrowed.** The 404-first order of a batch is written into
  `architecture/api.adoc` with R-28; making `_planning_read` fire only for the rules selected for
  the body's class would change which refusal a batch answers first, a behaviour change.
- **DEC-6 Left in their issues:** #1057 R-17 (no problem named), R-25 (a split of
  `aggregates.py` that the archived design says needs "a change of its own" and that
  `split-the-themes` 4a, `file-routes-per-class` and `fine-grained-access` also edit), R-35 (it
  changes a write path's reads, a design change), R-38c (it needs a decision on a message);
  #949 3a and 7 (generator files, `make generate`; they belong with `generator-layers`, which
  splits those modules), 8 (a trigger: "if a profile shows it").
- **DEC-7 #949 6b changes a message only.** `checked_families` already raises `ValueError` for a
  name outside `FAMILIES`; a bare string now fails naming one character, and will name the
  mistake. Same exception, same refusal, a better text; flagged because it is the one change a
  caller of the service kit can read.
- **DEC-8 The lead edits the issues, never a builder** (as the archived sweep did): close #969
  and #692; tick the rest; #1057, #949, #698 and #1050 stay open with their left-over items
  named.

## Rabbit-holes

- **`aggregates.py` is a shared file.** Stage 3 edits `Aggregates._transformed` and
  `_replace_triples` while `split-the-themes` (4a), `file-routes-per-class` and
  `delete-with-referenced` also name the file. Two changes that only edit the same file both
  start; the second to land rebases, and its proposal says so. Keep R-20 to the signatures; do
  not move code.
- **R-20 rests on an assumption**: that the session holds `tenant`, `principal` and `guard`, as
  the finding says. The builder checks first; if a parameter is not on the session, that
  parameter stays (no new session field).
- **A sharper test must fail for the reason it names.** R-1 counts closes of the tar, R-8 orders
  two closes, R-2 asserts the missing end blocks: each is shown red against a planted fault, not
  only green on today's code.
- **Dropping the `aggregate_validators` shim** (S11) changes imports of test code only, but the
  module is public inside the package: grep every importer first, tests and docs included.
- **R-6 moves a test to another tier**: `tests/integration/network/` is stamped `integration`; the
  scenario map and the lane lists must follow (`make check-map`).

## No-gos

- No behaviour change, except DEC-7's message text. No new refusal, no new route, no change to a
  model, an OpenAPI document or a generated file; so no `make generate` and no edit of a file
  under an `rp-manifest.json` `inputs` list.
- No generator item: #629, #695, #698 item 1, #949 3a and 7 go with `generator-layers`.
- No #1050 (DEC-3), none of #1057's R-17, R-25, R-35, R-38c, and none of #949 8 (DEC-6).
- No GitHub issue edit by a builder or the planner (DEC-8).
- No test of untouched code and no refactor beyond the 31 items: the reviewer's reuse note on
  `hidden_referrers._is_hidden` (#692) is not an item.

## Open questions (for the owner)

None asked: the owner delegated. Each choice below can be overruled at the PLAN's sign-off.

- **Q-1: #1050 (DEC-3).** (a) leave it out, a refactor after `split-the-themes` stage 3
  (recommended: this change starts at once, and the factory is written once, in its final
  module); (b) a stage 4 here that starts after `split-the-themes` is archived (it holds the whole
  change for weeks); (c) do it now in `vocabulary.py` (stage 3 of that change then moves it, and
  it needs `make generate` and a pytest stop).
- **Q-2: #969 first (DEC-2).** (a) its own stage 1 (recommended: a gate that fails on unchanged
  code costs every other change); (b) with the tests of stage 2 (one fewer PR, the flake stays
  longer).
- **Q-3: the order of stages 2 and 3 (DEC-4).** (a) tests first (recommended: the refactors are
  guarded); (b) refactors first (fewer rebases on `aggregates.py`, less guarded).
- **Q-4: R-23 (DEC-5).** (a) record the 404-first order in the docs (recommended: no behaviour
  change); (b) narrow `_planning_read`'s condition (a behaviour change; a spec delta and a
  scenario would follow).
- **Q-5: R-25, the split of `aggregates.py` (DEC-6).** (a) leave it for its own change
  (recommended: three open changes edit the file); (b) take it as a stage 4 (a larger move, more
  rebases).
- **Q-6: the generator-side items 3a and 7 (DEC-6).** (a) leave them for `generator-layers`
  (recommended: it splits those modules, so each is touched once, and they need `make generate`);
  (b) take them here, with a lead-run `make generate` in a worktree.
- **Q-7: #949 6b's message (DEC-7).** (a) take it, a text change only (recommended); (b) leave it
  in the issue to keep "no behaviour change" literal.
- **Q-8: the leftovers' homes (DEC-8).** (a) the issues stay open with the left-over items listed
  (recommended); (b) the lead opens one issue per leftover group and closes the old ones.

## What Changes

- Stage 1: `tests/unit/migrations/test_migration_files_adversarial.py` (the garbage collector held
  off around the deep parse).
- Stage 2: tests (`tests/unit/tenancy/test_tenant_dump.py`, `tests/unit/core/test_http.py` and a
  moved network case, `tests/perf/test_write_costs.py`, `tests/feature/test_catalogue_stream.py`
  and its feature, `tests/unit/tooling/test_ci_workflows.py`, `tests/unit/api/`
  `test_subclass_under_parent_path.py`, `test_write_round_trips.py`, `test_api_parts.py`,
  `test_router_hardening.py`, a bad-query case for the comments route,
  `tests/unit/persistence/test_session_face.py` and `tests/face_helpers.py`, `tests/audit/scenario-map.csv`);
  `.importlinter` (a comment); `test-control/rdf_persistence_test_control/run_queue.py` (a docstring);
  `docs/modules/ROOT/pages/howto/test.adoc` and `architecture/api.adoc`.
- Stage 3: `rdf_persistence/api/entrypoints/route_doc_constants.py`, `reach_queries.py`,
  `aggregate_openapi.py`, `route_assembly.py`; `rdf_persistence/api/services/aggregates.py`;
  `rdf_persistence/persistence/services/session.py`; `rdf_persistence/tenancy/services/tenant_dump.py`
  and `tenant_archive.py`; `rdf_persistence/collaboration/services/aggregate_validators.py` and
  the two tests that import from it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No requirement changes (`.openspec.yaml` holds `skip_specs: true`). The triage found no
item that needs a spec delta; R-27's scenario-map rows are a map edit, not a spec edit.

## Impact

Code: stage 3's modules above, behaviour preserved; the one visible change is DEC-7's error text
for `declined_routes` given a bare string. Tests and docs: stage 2's. No public symbol of
`tests/fixtures/public-surface.json` changes (to be confirmed by `make check-all` at each stage).
No consumer impact. The shared files and their order are in Rabbit-holes.
