# CI times: faster-tests-and-ci-lanes (task 1.9)

Measured by the lead after PR #803 merged into `develop` (2026-12-05 07:05Z, merge commit
`84d390ba2`). The targets and the one miss rule are [D-1](../design.md#d-1)'s.

## The two hand-run nightlies

`gh workflow run nightly.yaml --ref develop`, the second after the first ended. Both green.

| Run | Commit | Durations | Result |
|---|---|---|---|
| 47492998924 | `e366f68cd` | none restored (`Cache not found`); split on the committed `.test_durations`; saved `test-durations-47492998924` | green |
| 47494756762 | `9ab466576` | restored `test-durations-47492998924`, the first run's | green |

Each shard's pytest time is the `in <n>s` of pytest's summary line in the job log; the job time is
the job's end minus its start.

| Shard | Run 1 pytest (s) | Run 1 job (min) | Run 2 pytest (s) | Run 2 job (min) |
|---|---|---|---|---|
| Unit 1/8 | 447.40 | 8.12 | 675.23 | 11.78 |
| Unit 2/8 | 649.43 | 11.35 | 515.74 | 9.13 |
| Unit 3/8 | 684.58 | 11.92 | 425.79 | 7.50 |
| Unit 4/8 | 636.81 | 11.15 | 452.45 | 8.08 |
| Unit 5/8 | 643.99 | 11.25 | 661.21 | 11.55 |
| Unit 6/8 | 669.84 | 11.73 | 585.79 | 10.30 |
| Unit 7/8 | 459.74 | 8.10 | 519.32 | 9.10 |
| Unit 8/8 | 410.53 | 7.23 | 519.52 | 9.17 |
| Feature 1/3 | 420.41 | 7.60 | 255.58 | 4.72 |
| Feature 2/3 | 269.43 | 4.98 | 387.53 | 7.05 |
| Feature 3/3 | 316.71 | 5.75 | 328.64 | 6.07 |

Unit shards in all: run 1 80.85 job-minutes, run 2 76.61 (baseline 69.5, reported only).

## M2, shard spread: missed

On run 2: 675.23 s ÷ 425.79 s = **1.59**. Target 1.3 or less; baseline 1.76 (nightly 47249061271).
Run 1, which split on the locally recorded file, gave 684.58 ÷ 410.53 = 1.67.

The order of the shards changed between the runs (unit 3/8 went from the slowest to the fastest),
so the split moved with the durations, yet the spread stayed above the target. The cause is not
measured here. Under D-1 the miss goes to the owner as an open issue (`tasks.md` § Open issues),
and nothing else changes to meet the target.

## M1, the PR gate's wall time

The first 10 green `ci.yaml` runs of pull requests that change code, created after the merge; the
release PR's runs (`action_required`) are not counted. Each run's wall time is the last successful
job's end minus the first one's start (the command of `tasks.md` 1.9).

| # | PR | Run | Wall (min) |
|---|---|---|---|
| 1 | #811 (`docs/docs-first-hour-4`; it changes `tests/`) | 47493452915 | 6.12 |

For comparison only, not counted: PR #803's own last run, 47490910722, before the merge: 7.22.

Median: to be measured once 10 runs exist (the owner chose to wait, 2026-12-05).

## The manual feature

`tests/manual/faster_tests_and_ci_lanes.feature`:

| Scenario | Result | Date | Runs |
|---|---|---|---|
| the PR gate's wall time | to be measured | – | – |
| balanced nightly unit shards | **fail** (1.59 > 1.3) | 2026-12-05 | 47492998924, 47494756762 |
