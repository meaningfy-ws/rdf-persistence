> Derives from: EPIC `faster-tests-and-ci-lanes` (proposal.md), backlog B3 of the toolkit critical
> review. DEC-1 to DEC-11 are the EPIC's ([proposal.md#key-decisions](proposal.md#key-decisions));
> D-1 to D-8 are the PLAN's; the commands and file details are in the tasks that use them
> ([tasks.md](tasks.md)). Answers: [inputs/qa.md](inputs/qa.md). Gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Facts are in [inputs/recheck.md](inputs/recheck.md) (`develop` at `78694b38b`). The PLAN rests on:
the feature job took a median 12.35 min over the last 20 green PRs and the whole CI workflow a median
12.55 min (M1's measure); `.test_durations` holds only unit ids, from 2026-11-22; the router's unit
tests build a service per test, whose schema parse is shared since `e048b27d0`; `develop` has no
required check; B1 MODIFIES the same `rp-developer-checks` requirement, so B1 archives first (this
delta copies B1's text). **Non-goals:** the EPIC's no-gos.

## Decisions

### D-1

Measures (DEC-1, DEC-7). Run A and run B are test-suite-care's; the lead runs them alone, twice
(run B once), as task 1.1 and 2.3 give them.

- **Go rule.** From run A before (the lower run): `S` = summed set-up of
  `tests/unit/api/conftest.py::service`; `T` = the unit lane's summed set-up plus call;
  `B_before` = tests that take `service`; `B_after` = distinct (module, worker) pairs among them (a
  module fixture is built once per worker its tests reach). `E = S × (1 − B_after / B_before)`.
  Stage 2 runs when `E ≥ 0.10 × T`; else it is struck, numbers cited.
- **M1, CI wall per PR** (last job's end minus first job's start, task 1.9). Baseline: median
  12.55 min. Target: median of the first 10 green code-PR runs ≤ 7.0 min, from the feature job's
  median 12.35 min less 0.5 min job set-up = 11.85 min of tests; ÷ 3 shards = 3.95; × 1.3 for
  uneven shards = 5.1; + 0.5 shard set-up = 5.6; + 1.0 for the combine job = 6.6, rounded up to 7.0.
- **M2, shard spread**: max ÷ min of the nightly unit shards' pytest times, read on the second
  nightly of task 1.9 (the first splits on the locally recorded file). Baseline 1.76; target ≤ 1.3.
- **One miss rule** for M1 and M2: a miss goes to the owner as an open issue with the per-shard
  times; nothing else is changed to meet a target.
- **M3, stage 2**: the `service` fixture's summed set-up falls by `E` ± 30 %. Run A walls and the
  nightly unit shard-minutes (baseline 69.5 job-min) are reported only.
- **M4, the guarantee**: `make check-map` green (a vanished test leaves a stale row); stage 2's unit
  test ids in run A equal before and after; `overlap.py --compare` lists no test using `service`;
  two seeded runs green; floors unchanged, coverage within 0.1 point; the feature shards' test
  count equals the lane's (task 1.3).

### D-2

Durations (DEC-4). pytest-split reads `.test_durations` to split; `--store-durations
--clean-durations` writes back only the run's own tests, also when tests fail.

- `STORE_DURATIONS=<name>` on `test-unit-ci`, `test-feature-ci` and `test-generator` records and
  copies the file to `temp/durations/<name>.json` whatever pytest's result, then exits with
  pytest's code. Unset, the lanes are unchanged.
- `durations-combine` merges `temp/durations/*.json` **onto** the current `.test_durations`, later
  files winning: a shard that wrote nothing keeps its tests' earlier values. It fails when the
  folder is empty.
- The nightly records every shard, uploads with `if: always()`, and a `durations` job
  (`!cancelled()`) restores the cache, merges and saves under a run-id key. Every sharded job
  restores the newest cached file before `make`; a miss keeps the committed file.
- `make test-durations` (the local refresh) empties `temp/durations/` first and records the three
  lanes; stage 1 commits its result as the fallback.
- The schedule runs `main`'s `nightly.yaml` until the next release; until then the lead runs it by
  hand on `develop` (task 1.9), whose cache PRs into `develop` read.

### D-3

Feature shards (DEC-3): `FEATURE_SPLITS = 3`; `test-feature-ci` is `test-feature`'s selection in
shards with `--cov-fail-under=0`; `coverage-combine-feature` checks 50 % once, on the union; the same
jobs run nightly. `make test-feature` is unchanged.

### D-4

Spine-only PRs (DEC-5): `ci.yaml` ignores `openspec/**` and `**/*.md`; a PR with any other file runs
every job. `docs.yaml` runs on `openspec/**` and calls `make check-spec`. One PR job does read
Markdown: `check-docs` reads `CHANGELOG.md`. A PR that changes only a root Markdown file ran no
check before this change either (D-12, W6).

### D-5

The shared service (DEC-6), stage 2 only.

- `service` becomes module-scoped on the module loop; it records `settings` and the route count,
  enters the lifespan, and at teardown fails if either changed, naming `fresh_service`. `client`
  and `scene` stay per test on the module loop; each test gets its own tenant (`tests/scene.py:49-64`).
  `fresh_service`, `fresh_client`, `fresh_scene` are today's fixtures renamed.
- **The rule.** A test moves to a fresh fixture (parameter renamed only) when it:
  1. changes the service: settings, routes, `kit` attributes, app state, lifespan, event bus, signer;
  2. arms a fault or hold on a fake (`rdf_persistence/testkit/fakes.py:208`);
  3. reads beyond its tenant: `GET /libraries`, the system or application database,
     `store.list_datasets()`, `graph_stored`, every event or span, call counts on a fake;
  4. depends on what the store held before it (order, count, id across tenants).
  Everything else stays shared.
- Unchanged: `reviewed`, `flat_reviewed`, direct `ToyService(`/`served(` calls,
  `test_listing_routes_read.py`'s class fixtures.

### D-6

The loop (DEC-6). (i) The conftest hook (`tests/conftest.py:133`) adds
`pytest.mark.asyncio(loop_scope="module")` to items under `tests/unit/api/` that take `service`,
`client` or `scene`; other async fixtures they take get `loop_scope="module"`. The hook is chosen
over a module `pytestmark` or class decorators (the precedent, `test_listing_routes_read.py:30`)
because it edits no test file; `pytest.ini:46-48` asks that tier markers come from that hook, and a
loop mark is not one of them. Task 2.1 decides whether (i) works. (ii) Fallback: both
`asyncio_default_*_loop_scope = module` in `pytest.ini`, a delivery decision the owner approves.
Neither: stage 2 struck.

### D-7

For B4 and B5: `ToyService` stays the one wiring home, so B5's access move changes one place; a test
that swaps wiring takes `fresh_service`; D-5's rule goes into `develop/testing.adoc` and the
teardown catches rule 1; B4's session tests are untouched; D-1's measures let both measure their own
effect.

### D-8

Redis pinned by digest (8.4 or later), with a test that every compose image is pinned. Docs:
`develop/testing.adoc` and `develop/index.adoc` (task 1.8, 2.4).

## Algorithm / approach

**Go rule** (invented numbers): `S` 410 s, `B` 1,050 → 600, `T` 1,500 s: `E` = 176 s, 11.7 % of `T`,
stage 2 runs; M3 passes on a fall of 123 to 229 s. `S` 190 s: `E` 81 s, 5.4 %, struck.

**D-5's rule**: the 54-case `test_a_listed_action_is_allowed_and_an_unlisted_one_is_refused`
writes only in its tenant (`:50-66`): shared. A test asserting `GET /libraries` `total`:
`fresh_client` (3). One calling `graph_stored`: `fresh_scene` (3). One arming a fault on
`service.store`: `fresh_service` (2).

**Durations merge**: cached `{"a": 1, "c": 5}`; shards wrote `{"a": 2}` and `{"b": 3}`; one shard
timed out: result `{"a": 2, "b": 3, "c": 5}`.

**Tests moved, and where they run.** None removed or renamed; stage 2's moved tests run in
`make test-unit`, `make check-all` and the nightly unit shards; the feature tests in 3 CI jobs and
nightly, and in `make test-feature` locally.

**Manual check** (`tests/manual/faster_tests_and_ci_lanes.feature`, task 1.8):

```gherkin
@manual
Feature: The PR gate and the nightly shards after faster tests and CI lanes

  Scenario: the PR gate's wall time
    Given the first 10 green CI runs of pull requests that change code after stage 1 merged
    When the lead measures each run's wall time with the command of the plan
    Then the median is 7.0 minutes or less

  Scenario: balanced nightly unit shards
    Given the second nightly run of task 1.9
    When the lead reads the pytest time of each unit shard
    Then the slowest shard takes at most 1.3 times the fastest
```

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Drop a test whose lines another covers | Class 1 only (DEC-2) | Shared lines are not proof |
| Share what a test writes to or arms | A fresh fixture (D-5) | State and faults leak |
| Overwrite cached durations with one run's | Merge onto them (D-2) | A red nightly would cache a partial file |
| Commit durations from CI | The Actions cache | No commit without the owner |
| Make a path-filtered job required | Nothing required | A skipped job never reports |
| Time from run B | Run A | Coverage slows about 2.3 × |

## Error matrix

| Failure | Detected by | Handling |
|---|---|---|
| No cached durations | restore miss | the committed file splits |
| A shard's tests fail | pytest exit code | durations still copied and uploaded; the job stays red |
| A shard stops before writing | no artifact | its tests keep their cached values |
| Every shard wrote nothing | `durations-combine` | fails; nothing saved; previous cache stays |
| A feature test lost by the split | shard count ≠ collected count (1.3) | stage does not merge |
| Combined feature coverage < 50 % | `coverage-combine-feature` | `feature` job red |
| A spine-only PR breaks the spine | `docs.yaml` `check-spec` | fails on the PR |
| A shared-service test changes it | teardown assertion | moves to `fresh_service` |
| A shared-service test reads another tenant | the seeded runs | moves by rule 3 or 4 |
| A test passes on another's work, no line changed | not detectable | residual risk, stated in the PR |
| Hook mark ignored, or a loop error | task 2.1; "different loop" errors | D-6 (ii) with the owner, or struck |
| Go rule fails | `evidence/baseline.md` | stage 2 struck |
| M1 or M2 missed | `evidence/ci-times.md` | the one miss rule (D-1) |
| B1 not merged at 1.4 | no `generator.yaml` | the generator part waits |
| A test vanished | `make check-map` | stage does not merge |

## Risks / Trade-offs

Asked: what outside could change, who is hurt, what we do, what we accept (R-0002).

| Id | Risk | Likelihood / impact | Response |
|---|---|---|---|
| RISK-1 | The shared parse already took R-1's saving | medium / low | the go rule decides; stage 1 pays alone |
| RISK-2 | A shared-service test passes on another's work | low / medium | tenant per test, teardown, seeded runs; residual accepted |
| RISK-3 | 20 concurrent jobs (a code PR holds 9 plus B1's 4) | medium / low | accepted; spine-only PRs hold none |
| RISK-4 | GitHub changes free minutes or cache rules | low / medium | one variable; committed fallback |
| RISK-5 | B4 or B5 loses the shared scope | medium / low | the rule in `testing.adoc`; D-7 |
| RISK-6 | Slower runners make M1 miss | medium / low | the one miss rule |

## Delivery decisions

D-6 (ii), if needed, is recorded here with the owner's answer.

### D-9

A shard that dies before pytest writes its durations copies nothing (developer, 2026-12-05,
Q-B3-4). With `STORE_DURATIONS` set, the lane touches `temp/durations/.<name>.start` before pytest
and copies `.test_durations` only when it is newer than that marker. Without it, a crashed shard
would copy the whole restored file, and its old values could overwrite fresher ones merged before
it. Task 1.2 carries it; the open issue it came from is closed.

### D-11

The review set (P-0005, `develop/agents.adoc#challenge`, which overrides `epic-delivery`'s grouping
here). Each stage gets one pass of lenses L2 and L3 together. After the last stage, the full review
runs once: L1, L2 and L3 each alone, then L4 and L5 together. A checker runs per stage. If stage 2
is struck, stage 1 is the last stage, and its PR gets both.

### D-12

Stage 1's L2+L3 pass (2026-12-05) found 12 findings, none of them Critical. The lead accepts four
into the fix pass, because each guards logic that can break without anything going red, and tests
for such logic are never cut:

- **W1.** The recording recipe and the merge are proven only by substring checks. Fix: run the
  `durations-combine` lines and the `RECORD_START`/`RECORD_COPY` text in `tmp_path`, on TCs 1.2-c
  to 1.2-f.
- **W2.** `test-feature-ci`'s split flags and its floors, `coverage-combine-feature`'s 50 %, and
  `least_duration` on `test-generator-ci` have no test. Neither does the coverage file name the
  workflows upload.
- **W5.** Two comments contradict the code: `Makefile:89` and the header of `nightly.yaml`.
- **W7.** A failed `make test-durations` leaves the committed `.test_durations` holding one lane's
  ids. Fix: the target restores the file it started from and exits non-zero.

Under the floor (not fixed in this change):

- **W3:** the nightly's feature-shard upload and download are not asserted (a typo turns the
  nightly red, so it is visible).
- **W4:** that recording leaves the selection and the floor unchanged.
- **W6:** D-4's claim, reworded below. A CHANGELOG-only PR ran no check before this change either.
- **W8:** `testing.adoc` does not say the generator shards now split by duration.
- **S1 to S4:** duplication across the three workflow-test modules, the repeated restore step, the
  repeated feature selection, and a literal `3` in a job-name check.

### D-13

The full review (2026-12-05) ran once, after stage 1, because stage 2 was struck (D-11). L1 found 3
Suggestions, L2 found 3, L3 found 2, and L4 with L5 found 1 Warning and 11 Suggestions. None was
Critical, so there is no second fix pass. L2 confirmed that the fix commit closed W1, W2, W5 and W7.

The lead fixed two as light chores: the stale `make help` text of `test-feature` (L2-S1), and the
docs sentence on unreported ids, which held for the nightly but not for the local refresh (L4-S6).

Under the floor (not fixed in this change):

- **L4-W1.** The floor job is skipped, not failed, when a shard fails. A required check on it alone
  would pass. `develop` requires no check today, and the failing shard is red.
- **L1-S1.** `STORE_DURATIONS` reaches the shell unquoted. CI passes only fixed words.
- **L1-S2, L4-S2.** Save the cache only from `develop` or the schedule. The cache holds balance
  data, never code.
- **L2-S2, L4-S3.** Add `github.run_attempt` to the cache key, so a re-run saves its durations.
- **L2-S3.** The nightly cache keeps the ids of vanished tests. pytest-split ignores them, and a
  committed local refresh clears them.
- **L3-S1.** Extend the thin-workflow check to `generator.yaml` and `docs.yaml`.
- **L3-S2.** Guard for `jq` in `durations-combine`.
- **L4-S1.** Pin third-party actions by SHA.
- **L4-S4, L4-S5.** The marker's edge cases. An interrupted refresh is restored by hand, as
  `testing.adoc` now says.
- **L4-S7.** Files left in `temp/`.
- **L4-S11.** The Redis pin has no update path; it needs re-reading by hand.
- **L5 S8 to S10.** A composite restore action, a reusable feature-shard workflow, and shared
  feature flags.
- **L1-S3.** Spine-only PRs skip `check-version` and `check-map`. This is D-4's accepted trade-off.

### D-10

Re-check at stage start (task 0.2, `develop` at `9e2de5aa6`, 2026-12-05). B1 is merged
(`generator.yaml`, `GENERATOR_SPLITS = 3`, `test-generator-ci` split by count, the timeout rule of
`tests/unit/tooling/test_timeouts.py`), and this delta already copies B1's text of the CI
requirement, so no rebase edit was needed. Drift folded in: the `test_lanes.py` checks the tasks
cite moved to `:131` (every lane's recipe) and `:229` (the `not slow` check). The schedule saves its
durations cache under `main`; pull requests into `develop` read caches of their base and of the
default branch, so D-2 holds. Shards split on durations recorded locally, while GitHub's runner ran
the generator tests about 4 times slower (B1 D-15): the ratio between tests, not their size, sets
the split.

## Open Questions

None: [inputs/qa.md](inputs/qa.md). Q-14 and Q-17 were B1's; Q-18 is B14's.
