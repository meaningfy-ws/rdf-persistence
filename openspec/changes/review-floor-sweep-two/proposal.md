<!-- Parents: issues #1057, #949, #692, #698 (item 2); #969 left the change (DEC-2); #1050 triaged, not
     in scope (DEC-3). No consumer need. Code read on develop at 7c5d1b882. Seed: inputs/seed.md.
     Triage: inputs/triage.md. Cut: inputs/cut-2026-12-19.md. -->

# EPIC: sweep the review floors, again

> **Shaped 2026-12-18** by the planner on the owner's delegation ("take decisions yourself"); every
> choice is under *Open questions* for the owner to overrule at the PLAN's sign-off. The PLAN was
> derived on 2026-12-19.

> **Cut 2026-12-19 by owner decision** ("apply the recommended cuts and order changes"): the change
> goes from MEDIUM, three stages, to SMALL, one stage, one PR. Cut: #969 (a small fix of its own,
> done outside this change) and 16 of the 22 test, docs and tooling items, namely every docs,
> docstring and comment item and every item that only sharpens an existing test. Stays: 6 tests
> (a missing test, or a guard of a kept refactor) and the 8 small refactors, 14 items in all. A cut
> item stays on its issue as "fix on touch", done by whoever next edits that file; the table is
> [inputs/cut-2026-12-19.md](inputs/cut-2026-12-19.md).

**Golden-thread parent:** `review-floor-sweep` (archived 2026-12-02), whose pattern this change
repeats; the portfolio review of 2026-12-18 (`openspec/changes/README.md`, § The portfolio review);
the archived changes whose floors the issues hold: `robustness-at-run-time` (#1057),
`split-the-api-kit` (#949), `write-rule-hidden-matches` (#692), `generic-api-client-types` (#698).

**Starts after:** none

## Appetite

**SMALL**, one stage, one PR (DEC-4). No new concept and no behaviour change: 14 items, of which 6
are tests and 8 are small refactors. The seed guessed SMALL to MEDIUM by the count of items that
survive; the triage found 31 and the owner's cut of 2026-12-19 leaves 14 (DEC-1). The one stage does
the 6 tests first, then the 8 refactors (DEC-4).

## Why

Five issues hold review findings that "work today but read or prove less than they should", and
no open change owns them. [inputs/triage.md](inputs/triage.md) checked all 49 rows against the
checkout: 31 are still true and worth doing, 9 are already done (eight of #692's nine boxes, one
of #949's), 8 are still true but stay in their issue, and 1 has no action. The owner then cut the
31 to 14 ([inputs/cut-2026-12-19.md](inputs/cut-2026-12-19.md)): what can break unseen (a missing
test, a refactor and its guard) is done now; what only reads better waits for the next edit of its
file. Left as they are, the repeated `"with"`, the write path that passes three values the session
already holds, and the untested release workflow keep costing a reader each time. This change does
the 14 and lets #692 close.

## Solution outline

One stage, one PR; the tests first, then the refactors (DEC-4).

1. **The 6 kept tests, no production code.** Missing tests: a text test of the release workflow's
   check steps (#1057 R-13), a test that pins that httpx reads `getproxies` (R-38b) and a bad-query
   case for `GET …/comments` (#949 6a). Guards of the refactors: R-22 (`_planning_read`'s
   slot-rules and no-read branches), R-24 (the tenant-root replace answers its body) and R-8 (the
   generator closes before the tar). Test-first does not apply to a test that is the change; R-8
   is shown to fail on a planted fault, as it claims to catch one.
2. **The 8 small refactors, behaviour preserved:** the repeated `"with"` and `["label"]` become
   constants beside `DEEP` (#698 item 2); `_transformed` and `_replace_triples` read `tenant`,
   `principal` and `guard` from the session; `Session.completed` tests `is None` (R-26, R-38a);
   `tenant_dump` imports public names from `tenant_archive` and one helper builds the budget
   refusal (R-32, R-34); the two tests that import from it (`test_aggregate_validators.py`, `test_find_adversarial.py`) no longer use the shim of `aggregate_validators`
   and the shim goes (#692 S11); `checked_families` refuses a bare string by name (#949 6b,
   DEC-7). The tests above guard these edits, which is why they come first (DEC-4).
3. **The cut items** (16, named in [inputs/cut-2026-12-19.md](inputs/cut-2026-12-19.md)) stay on
   their issues as "fix on touch". #969 is fixed on its own, outside this change (DEC-2).
4. **The issues** (the lead, as approved): #692 closes at the merge; the other issues are ticked
   and keep their left-over and cut items, as the end of [inputs/triage.md](inputs/triage.md) says
   (DEC-8).

Tests, the error matrix and the risks are in the PLAN, not here.

## Key decisions

All taken by the planner on the owner's delegation, 2026-12-18, and revised by the owner's cut of
2026-12-19; each has its options under *Open questions*.

- **DEC-1 Scope is the triage's "true, in" rows, cut by the owner's rule of 2026-12-19.** Evidence:
  [inputs/triage.md](inputs/triage.md) totals (31 in, 8 out, 9 done, 1 n/a), then
  [inputs/cut-2026-12-19.md](inputs/cut-2026-12-19.md). The rule: of the stage-2 items keep only a
  test that is missing for logic that can break and a test that guards a kept refactor (R-22,
  R-24, R-8); cut an item that only sharpens an existing test and every docs, docstring or comment
  item; keep the 8 refactors. Result: 14 kept (6 tests, 8 refactors), 16 cut, 0 undecided, and
  #969 outside the change. A row "done" or "n/a" is not redone; a row "out" or cut is named in
  No-gos. Recommended over taking every checkbox: three of the eight "out" rows need a design
  decision, two need `make generate` and one waits for a trigger.
- **DEC-2 #969 is outside this change.** A flaky test is a gate failing on unchanged code
  (`tests/unit/migrations/test_migration_files_adversarial.py`); its fix is one test file and
  waits for nothing, so the owner has it done now, on its own, as a small fix outside an EPIC.
  This change neither fixes nor closes it.
- **DEC-3 #1050 is not in this change.** Its factory goes to `schema/services/vocabulary.py`, a
  generator input (`make generate`, a stop for every pytest session), and `split-the-themes` D-4
  moves the factories to `schema/services/template_terms.py` in its task 3.3, which is not done.
  Done before, it would be moved by stage 3 of that change; done in this change, it would hold
  this change's start. It stays a small refactor in its issue, for the first outbox edit after
  `split-the-themes` stage 3 (AGENTS.md: a small change outside an EPIC).
- **DEC-4 Tests before refactors, inside the one stage.** The refactors edit the write path
  (`Aggregates`), the dump's helpers and a shim; the 6 kept tests (R-22, R-24, R-8 among them) say
  what must still hold. The PLAN orders the tasks tests first; the PR is one.
- **DEC-5 R-23 is cut.** **Cut 2026-12-19 (owner):** the record of the 404-first order of a batch
  in `architecture/api.adoc` is a docs item; it stays on #1057 as "fix on touch". Narrowing
  `_planning_read` stays out for the same reason as before: it would change which refusal a batch
  answers first, a behaviour change.
- **DEC-6 Left in their issues:** #1057 R-17 (no problem named), R-25 (a split of
  `aggregates.py` that the archived design says needs "a change of its own" and that
  `split-the-themes` 4a, `file-routes-per-class` and `fine-grained-access` also edit), R-35 (it
  changes a write path's reads, a design change), R-38c (it needs a decision on a message);
  #949 3a and 7 (generator files, `make generate`; they belong with `generator-layers`, which
  splits those modules), 8 (a trigger: "if a profile shows it"). The 16 cut items join them as
  "fix on touch" (DEC-1).
- **DEC-7 #949 6b changes a message only.** `checked_families` already raises `ValueError` for a
  name outside `FAMILIES`; a bare string now fails naming one character, and will name the
  mistake. Same exception, same refusal, a better text; flagged because it is the one change a
  caller of the service kit can read.
- **DEC-8 The lead edits the issues, never a builder** (as the archived sweep did): close #692;
  tick the rest; #1057, #949, #698 and #1050 stay open with their left-over and cut items named.
  #969 is not closed here (DEC-2).

## Rabbit-holes

- **`aggregates.py` is a shared file.** The refactors edit `Aggregates._transformed` and
  `_replace_triples` while `split-the-themes` (4a), `file-routes-per-class` and
  `delete-with-referenced` also name the file. Two changes that only edit the same file both
  start; the second to land rebases, and its proposal says so. Keep R-20 to the signatures; do
  not move code.
- **R-20 rests on an assumption**: that the session holds `tenant`, `principal` and `guard`, as
  the finding says. The builder checks first; if a parameter is not on the session, that
  parameter stays (no new session field).
- **A guard test must fail for the reason it names.** R-8 orders two closes: it is shown red
  against a planted fault, not only green on today's code. R-22 and R-24 are written against the
  code before the refactor and stay green after it.
- **Dropping the `aggregate_validators` shim** (S11) changes imports of test code only, but the
  module is public inside the package: grep every importer first, tests and docs included.
- **Cut 2026-12-19 (owner):** the rabbit-hole on R-6 (moving a test to another tier, with the
  scenario map and lane lists) falls away; R-6 is cut.

## No-gos

- No behaviour change, except DEC-7's message text. No new refusal, no new route, no change to a
  model, an OpenAPI document or a generated file; so no `make generate` and no edit of a file
  under an `rp-manifest.json` `inputs` list.
- No generator item: #629, #695, #698 item 1, #949 3a and 7 go with `generator-layers`.
- No #1050 (DEC-3), none of #1057's R-17, R-25, R-35, R-38c, and none of #949 8 (DEC-6).
- No #969 (DEC-2): it is a fix of its own.
- No docs, docstring or comment item, and no item that only sharpens an existing test: the 16 cut
  items of [inputs/cut-2026-12-19.md](inputs/cut-2026-12-19.md) stay on their issues as "fix on
  touch". No new test beyond the 6 kept ones, and none to a test that merely moves tier, renames or
  folds a helper.
- No GitHub issue edit by a builder or the planner (DEC-8).
- No test of untouched code and no refactor beyond the 8 items: the reviewer's reuse note on
  `hidden_referrers._is_hidden` (#692) is not an item.

## Open questions (for the owner)

None asked: the owner delegated, then cut the scope on 2026-12-19. Each choice below can be
overruled at the PLAN's sign-off.

- **Q-1: #1050 (DEC-3).** (a) leave it out, a refactor after `split-the-themes` stage 3
  (recommended: this change starts at once, and the factory is written once, in its final
  module); (b) a later stage here that starts after `split-the-themes` is archived (it holds the
  whole change for weeks); (c) do it now in `vocabulary.py` (stage 3 of that change then moves it,
  and it needs `make generate` and a pytest stop).
- **Q-2: #969 first (DEC-2).** **Cut 2026-12-19 (owner):** decided; #969 is a fix of its own,
  outside this change.
- **Q-3: the order of tests and refactors (DEC-4).** (a) tests first, inside the one stage
  (recommended: the refactors are guarded); (b) refactors first (fewer rebases on `aggregates.py`,
  less guarded).
- **Q-4: R-23 (DEC-5).** **Cut 2026-12-19 (owner):** the docs record is cut and stays on #1057;
  narrowing `_planning_read` is not taken (it would be a behaviour change).
- **Q-5: R-25, the split of `aggregates.py` (DEC-6).** (a) leave it for its own change
  (recommended: three open changes edit the file); (b) take it as a later stage (a larger move,
  more rebases).
- **Q-6: the generator-side items 3a and 7 (DEC-6).** (a) leave them for `generator-layers`
  (recommended: it splits those modules, so each is touched once, and they need `make generate`);
  (b) take them here, with a lead-run `make generate` in a worktree.
- **Q-7: #949 6b's message (DEC-7).** (a) take it, a text change only (recommended); (b) leave it
  in the issue to keep "no behaviour change" literal.
- **Q-8: the leftovers' homes (DEC-8).** (a) the issues stay open with the left-over and cut items
  listed (recommended); (b) the lead opens one issue per leftover group and closes the old ones.

## What Changes

- Tests (the 6 kept; the PLAN names the exact files): `tests/unit/tenancy/test_tenant_dump.py`
  (R-8), `tests/unit/api/test_write_round_trips.py` (R-24, and R-22 there or in a sibling file of
  `tests/unit/api/`), `tests/unit/core/test_http.py` (R-38b), a text test of
  `.github/workflows/release.yaml` beside `tests/unit/tooling/test_ci_workflows.py` (R-13), and a
  bad-query case for the comments route (#949 6a, in
  `tests/unit/api/test_thread_routes.py`).
- Refactors (the 8): `rdf_persistence/api/entrypoints/route_doc_constants.py`,
  `reach_queries.py`, `aggregate_openapi.py`, `route_assembly.py`;
  `rdf_persistence/api/services/aggregates.py`;
  `rdf_persistence/persistence/services/session.py`; `rdf_persistence/tenancy/services/tenant_dump.py`
  and `tenant_archive.py`; `rdf_persistence/collaboration/services/aggregate_validators.py` and
  the two tests that import from it.
- Not touched, "fix on touch": the 16 cut items (their files, docs, comments and the scenario
  map stay as they are).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No requirement changes (`.openspec.yaml` holds `skip_specs: true`). The triage found no
item that needs a spec delta.

## Impact

Code: the refactors' modules above, behaviour preserved; the one visible change is DEC-7's error
text for `declined_routes` given a bare string. Tests: the 6 kept ones. No docs change. No public
symbol of `tests/fixtures/public-surface.json` changes (to be confirmed by `make check-all` at the
end of the one stage). No consumer impact. #969 is a separate fix and not part of this impact. The
shared files and their order are in Rabbit-holes.
