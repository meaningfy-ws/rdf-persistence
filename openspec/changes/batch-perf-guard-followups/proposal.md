<!-- Parent: issue #614, the review findings `batch-class-reads` left under the floor (design D-7,
     archived at openspec/changes/archive/2026-12-01-batch-class-reads/). Code read on develop at
     ffc299666. -->

# EPIC: settle the batch-class-reads perf guard

## Appetite

**TINY.** One test file and this change's records. One stage, one PR. No production code.

## Why

`tests/perf/store/test_batch_class_reads_cost.py` (TC-2 of `batch-class-reads`) guards the extra
class read of a batch of replaces on Fuseki. Its review left three findings (#614):

- **W3** It fails at a ratio of 1.25 on one run, while PD-3 of `batch-class-reads` says a ratio
  between 1.25 and 1.35 is run once more and then goes to the owner. On a busy shared machine
  `make test-perf` goes red where the method says "run again".
- **W2** The ratio at N = 10 (1.60 and 1.75 on two runs, against 1.11 and 1.08 at N = 100) is
  unexplained: the table holds medians only, and no warm-up round is discarded.
- **S3** The table is both printed and written to `temp/batch-class-reads-measurement.txt`.

The perf lane is not in CI (RISK-3 of `batch-class-reads`); a guard that disagrees with its own
decision rule, or a number nobody can read, makes the next reader distrust it.

## Solution outline

- The test asserts the ratio at N = 100 against **1.35**, the bound over which PD-3 builds the
  optimisation; **1.25** stays as the build trigger. A ratio between the two passes with a warning:
  run again, then ask the owner.
- Each N runs one warm-up round, discarded, then the 5 measured rounds; the table shows the 5
  per-round times and the median per N and route, and the ratio per N.
- The table goes to the file only (the print is dropped): `make test-perf` runs without `-s`, so
  the file is where a passing run's numbers land; a failure carries the table in its message.
- One run on Fuseki, its numbers in `evidence/measurement.md`.

## Key decisions

Taken by the lead (R-0007), each recorded in [design.md](design.md) for the owner to validate.

- **DEC-1** Assert at 1.35, warn above 1.25 (design D-1). *Rejected:* keep 1.25 and say in the
  docstring that a failure there means re-run (the lane stays red on noise).
- **DEC-2** One discarded warm-up round per N, 5 measured (design D-2). *Rejected:* a warm-up only
  before N = 1 (the per-N store sizes differ, so every N starts cold).
- **DEC-3** Keep the file, drop the print (design D-3). *Rejected:* drop the file (a passing
  `make test-perf` would then show no numbers).

## Rabbit-holes

- Explaining the N = 10 ratio here. This change makes it readable; if the per-round times show a
  real effect, that is a new issue, not more work in this one.

## No-gos

- Any production code, the `make test-perf` target, or the unit guard TC-1.

---

## What Changes

- `tests/perf/store/test_batch_class_reads_cost.py`: the bound, the warm-up round, the per-round
  table, the output.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none: a test of the perf lane changes; no behaviour does)

## Impact

Tests and this change's evidence only.
