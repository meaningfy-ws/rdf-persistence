<!-- Parents: backlog EPIC B3 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog, wave 2, approved by the owner 2026-12-04); reductions R-1,
     R-2, S2, S3 of analysis/p7-maintainability-tests.md; capability rp-developer-checks. Seeds:
     inputs/seed.md, inputs/recheck.md. Builds on safe-defaults-and-green-nightly (B1). -->

# EPIC: Faster tests and CI lanes

**Golden-thread parents:** backlog EPIC **B3** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
wave 2), answering F-P7-001, -006, -008, -011, F-P0-009, -011, -012, -017, F-P2-003, -017, -019
(acted on), and F-P7-002, -003, -004, -007, -009, -021, F-P0-008, F-P2-008, F-P1A-026 (recorded,
no change here, [inputs/recheck.md](inputs/recheck.md)); P7 reductions R-1 and S3 and run options
S2; capability `rp-developer-checks`.

**Need served (D-12):** every later EPIC of the backlog (B4 to B16) runs these tests many times
per stage, and so does MWBv2's own work on the toolkit. No MWBv2 code changes; its test suite may
copy the shared-service pattern.

**The answers:** the seven questions of [inputs/qa.md](inputs/qa.md) were settled on 2026-12-04 by
the lead, on the developer's instruction "go ahead, finish", each as recommended; the developer may
overrule any of them. Each decision below cites its question.

## Appetite

**MEDIUM.** One capability, faster test lanes, with its tests and docs: a measured baseline, the
durations kept fresh, the PR feature lane in shards, and one shared fixture in the router's unit
tests. The CI workflows, the `Makefile` and one test folder are touched; no test is removed and no
production code changes.

## Why

The PR gate waits on one job: over the last 20 green PRs the feature job took a median 12.35 min
(9.6 to 17.1) and the whole CI workflow, first job's start to last job's end, a median 12.55 min;
the gate was decided at about 3. The nightly shards are balanced on durations last
recorded on 2026-11-22, and only for the unit tier. The review found that set-up, not repetition,
is the cost: the router's unit tests build a whole service per test. Every EPIC after this one runs
these lanes several times per stage, so they should get faster first.

## Solution outline

1. **Measure before changing** (DEC-1). One baseline, taken the same way before and after:
   test-suite-care's run A (time per phase and per fixture) for the unit and feature lanes, and
   fresh durations for the unit, feature and generator lanes. The baseline decides whether stage 2
   runs.
2. **Durations stay fresh by themselves** (DEC-4). The nightly records the durations of every
   shard it runs and caches the merged file. The PR and nightly shards restore the latest cached
   file before they split, and fall back to the committed file.
3. **The PR feature lane runs in 3 shards** (DEC-3), balanced on those durations, with one combined
   50 % coverage floor, as the unit shards do nightly. The nightly runs the same shards, which
   gives `develop` a daily feature run and the feature durations.
4. **Spine-only PRs skip the code jobs** (DEC-5). A PR that changes only `openspec/`, `docs/` or
   Markdown files runs the spine and docs checks, not the 10 to 17 minute feature lane.
5. **The router's unit tests share one service per module** (DEC-6), each test in its own tenant,
   if the baseline shows the set-up is worth it (DEC-1). A test that changes the service or reads
   beyond its tenant keeps a fresh one.
6. **One pin**: the Redis test image by digest (DEC-9).

**Success** (measured as [design.md#d-1](design.md#d-1) says): the CI workflow's wall time
(first job's start to last job's end) on a PR down from a median of 12.55 min to 7.0 min or less;
the nightly unit shards within 1.3 × of each other (1.76 × today); if stage 2 runs, the service
set-up of `tests/unit/api` down by the saving the baseline predicts, within 30 %. **The
guarantee:** no test removed and none renamed, every scenario-map row kept, coverage floors
unchanged.

## Key decisions

- **DEC-1** (Q-10 (a)): measure first, then act. Stage 1 records the baseline. Stage 2 (the
  shared service) runs only if the saving it predicts from run A, the service builds it removes
  after the per-worker rebuilds that remain, is 10 % or more of the unit lane's summed time
  ([design.md#d-1](design.md#d-1)); otherwise it is struck, with the measurement cited. Reason: the shared schema parse (`e048b27d0`, after every recorded figure)
  may already have taken most of the saving that R-1 promised. Rejected: R-1 at once on the
  0.53 s figure of 2026-11-09 (it predates the shared parse).
- **DEC-2** (Q-10 (a), Q-11 and Q-12 (a)): this change makes only class 1 changes (test-suite-care):
  scopes, lanes, durations. No test is merged or dropped. R-2 is dropped, since its probes write
  (`test_allowed_actions_adversarial.py:50-66`) and R-1 removes its 54 builds anyway. R-3 and R-4
  (feature/unit and container/unit twins) wait for a scenario map exact enough to name survivors
  (F-P7-013, B2). R-5 and R-7 become open issues (seconds saved). Rejected: approving all
  reductions as one EPIC (the class 3 drops need survivors at `high`, which 63 % of the map rows
  cannot give).
- **DEC-3** (Q-13 (a)): the PR feature lane runs in 3 shards with one combined 50 %
  floor, also nightly. Reason: the repository is public, so the shards cost no runner minutes; the
  limit is 20 concurrent jobs. Rejected: one feature job (the gate stays at 10 to 17 min); 4 or more
  shards (each adds about 1 to 2 min of set-up for less gain, and more concurrent jobs).
- **DEC-4** (Q-B3-1 (a)): durations are recorded by the nightly shards and kept in the
  Actions cache, restored by every sharded job; the committed `.test_durations` is refreshed once
  here and stays the fallback. Rejected: refresh by hand (how it went stale, F-P7-008); a bot
  commit (nothing is committed without the owner).
- **DEC-5** (Q-B3-2 (a)): `ci.yaml` ignores `openspec/**` and `**/*.md`; `docs.yaml`
  gains `openspec/**` and runs `make check-spec`. Rejected: running the code jobs on every
  planning PR (10 to 17 min each for no code).
- **DEC-6** (Q-B3-3 (a)): in `tests/unit/api/`, `service`, `client` and `scene` become a
  module-scoped service with a function-scoped client and tenant; a test that matches the rule of
  [design.md#d-5](design.md#d-5) moves to `fresh_service`, `fresh_client` or `fresh_scene`.
  Rejected: opt-in per file (100 files edited for the common case); one service per worker (one
  failing test can spoil a whole worker's run).
- **DEC-7**: the guarantee is checked, not assumed: `make check-map` green (it fails on a vanished
  test's row), the same unit test ids in run A before and after stage 2, the coverage floors
  unchanged, and test-suite-care's fixture check (run B before and after, the suite twice in two
  shuffled orders).
- **DEC-8**: boundary with B1. B1 owns `generator.yaml`, `test-generator-ci`, `GENERATOR_SPLITS`,
  the timeouts and the timed run. This change only adds the duration balancing to B1's generator
  shards and the duration recording to the nightly generator job. If B1 has not merged when stage
  1 starts, task 1.4 waits for it.
- **DEC-9**: the Redis test image is pinned by digest, as Garage and Postgres are (F-P2-017).
- **DEC-10** (Q-15 (a)): no seed in a stage; S4 (a change-based second run) is not built.
  P-0022 and P-0049 stand.
- **DEC-11**: F-P2-010 and Q-18 (the test-control tooling in the wheel) belong to B14, whose row
  carries F-P7-018 and Q-18.

## Rabbit-holes

- **Sharing the service in the feature tier.** Feature tests build their service inside each
  file's world object (17 files call `ToyService()` there). Sharing them means editing each file;
  the 3 shards are the feature lever here. If run A shows a large feature set-up share, it becomes
  an open issue, not scope.
- **The 246 direct `ToyService(` and `served(` calls in unit test bodies.** Most build a variant
  wiring. They stay; only the three conftest fixtures change.
- **The loop scope.** Widening an async fixture needs its tests on the same event loop. The
  mechanism is settled by a test written first ([design.md#d-6](design.md#d-6)); a global switch
  of every test's loop is the fallback, recorded as a delivery decision.
- **Chasing per-test CI speed** (F-P7-011, 6 to 10 times slower than local). Runner hardware is not
  ours; shards and set-up are.
- **Marking slow tests from parallel timings** (F-P7-009). Never from this data; re-read after
  stage 2.
- **Concurrent jobs.** Two PRs that both run the generator and feature shards at once pass 20
  jobs; the later jobs queue. Accepted (RISK-3).

## No-gos

- No test removed, merged, renamed or moved between tiers (class 2 and 3 of test-suite-care).
- No production code change in `rdf_persistence/` or `rdf_persistence_generation/`.
- No change to what any lane selects, its markers, its coverage floor or its timeouts.
- No change to B1's generator workflow beyond the durations (DEC-8).
- No seed in a stage, no change to P-0022 or P-0049 (DEC-10).
- No change to the test-control tooling or its packaging (DEC-11).
- No required check that a path filter can skip.
- No consumer terms in tests, tooling or pages.

---

## What Changes

- `.github/workflows/ci.yaml`: the feature job becomes 3 shards and a combine job; `openspec/**`
  and `**/*.md` join `paths-ignore`.
- `.github/workflows/docs.yaml`: runs on `openspec/**` too, with `make check-spec`.
- `.github/workflows/nightly.yaml`: the unit shards and the generator job record durations; new
  feature shards; a job merges the durations and saves them to the cache; every shard restores them.
- `.github/workflows/generator.yaml` (B1's): its shards restore the durations and split by them.
- `Makefile`: `FEATURE_SPLITS`, `test-feature-ci`, `coverage-combine-feature`,
  `durations-combine`; `STORE_DURATIONS` adds the recording flags to `test-unit-ci`,
  `test-feature-ci` and `test-generator`; `test-durations` records all three lanes.
- `.test_durations`: refreshed for the unit, feature and generator lanes.
- `tests/unit/api/conftest.py`: the shared service and its fresh counterparts (stage 2, DEC-1);
  `tests/conftest.py`: the loop mark for the tests that use the shared service (stage 2).
- `rdf_persistence/testkit/containers/compose.yaml`: Redis pinned by digest.
- `tests/audit/report-<date>.md`: the audit report of this change, before and after.
- Docs: `develop/testing.adoc` (the lanes, the shards, which service fixture a test takes),
  `develop/index.adoc` (the durations table).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: the PR gate runs the feature lane in shards and skips spine-only PRs;
  shards are balanced on durations the nightly keeps fresh; the router's unit tests share a
  service per module, each test in its own tenant.

## Impact

- CI: `ci.yaml`, `docs.yaml`, `nightly.yaml`, `generator.yaml` (B1), `Makefile`,
  `.test_durations`.
- Tests: `tests/unit/api/conftest.py`, `tests/conftest.py`, the test files of `tests/unit/api/` that
  move to a fresh fixture (a parameter renamed, the test unchanged), new tooling tests in
  `tests/unit/tooling/`.
- Testkit: `rdf_persistence/testkit/containers/compose.yaml` (a digest, no code).
- **B4 and B5** (next in the backlog) change many tests: they get one wiring home (`ToyService`),
  fresh fixtures for a test that changes the wiring, a written rule for which fixture a new test
  takes, and a baseline to measure their own effect on test time ([design.md#d-7](design.md#d-7)).
- **MWBv2:** none.
