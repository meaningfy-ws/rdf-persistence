# Design: batch-perf-guard-followups

> Derives from: EPIC `batch-perf-guard-followups` (`proposal.md`, issue #614). DEC-1 to DEC-3 are
> cited, not restated. PD-3 is that of the archived `batch-class-reads` design.

## Context

`tests/perf/store/test_batch_class_reads_cost.py` on `develop` at `ffc299666`: `RATIO_BUDGET =
1.25`, asserted at N = 100; `ROUNDS = 5`, the routes alternating, the first round timed; the table
holds medians only, is printed and written to `temp/batch-class-reads-measurement.txt`;
`@pytest.mark.timeout(600)`, 217 s on the last run. `make test-perf` runs `pytest tests/perf -m
"perf and not quarantine"`, without `-s`.

## Decisions

### D-1

`BUILD_TRIGGER = 1.25`, `RATIO_BOUND = 1.35`. The test asserts `ratio <= RATIO_BOUND`; above the
bound PD-3 builds (b). Between the two it passes and calls `warnings.warn`, which `make test-perf`
shows in its summary: run again, then ask the owner (PD-3). DEC-1.

### D-2

`WARM_UP = 1`: each N runs `WARM_UP + ROUNDS` rounds, keeping the alternation over all of them,
and drops the first round's times. The table has one row per N and route: the 5 times, the median,
and the ratio per N. The 600 s timeout stays: one more round per N adds about a fifth. DEC-2.

### D-3

The file stays, the `print` goes, so the table is written once. Why the file: `make test-perf`
captures stdout, so a passing run's numbers would otherwise be lost. DEC-3.

## Tests

| ID | Case | Pass | Fail | Where |
|---|---|---|---|---|
| TC-1 | Fuseki, N = 1, 10, 100, one run | ratio at 100 ≤ 1.35; table holds 5 times per cell | ratio > 1.35, or a missing cell | the file above, `make test-perf` restricted to it |

No red first: the change edits a guard and its output, and only a Fuseki run measures it (P-0049:
one run). Lint and types by `make check-all`.

## Risks

- **RISK-1 The warning is missed** (it passes the test). Likelihood medium, impact low: the ratio is
  in the file and the warning in the pytest summary. Accept.

## Delivery decisions

- **D-4** The builder's `make lint` created a bare `.venv` in the new worktree (no extras), so
  the first perf run stopped on the missing `testcontainers`; the lead ran `make install` and ran
  it again.
- **D-5** Review (one L2+L3 pass, no Critical). Lead-fixed as light chores, message text only (the
  measurement is unchanged): S1 ("at each N"; the failure names `batch-class-reads` PD-3, not a
  bare "(b)"), S2 (the warning points to the measurement file).

### Under the floor

- W1: with one warm-up round, the 5 measured rounds put books first 3 times and magazines 2 (before
  this change it was the other way round, 3 to 2). Five rounds never balance; an even `ROUNDS`
  would. Kept: at N = 100 the margin to 1.35 dwarfs a position effect, and the per-round table now
  shows it if it is there.
- S3: `rows` as a dict keyed by N would drop the `next(...)` lookup. Kept: cosmetic.
