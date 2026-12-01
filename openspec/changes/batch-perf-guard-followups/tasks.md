> Derives from: EPIC `batch-perf-guard-followups` (proposal.md), issue #614. Decisions: DEC-1 to DEC-3 (proposal.md), D-1 to D-3 (design.md).

One stage, one PR, branch `test/batch-perf-guard-followups` off `develop`. Builders never commit;
no file here is an input of an `rp-manifest.json`, so no `make generate`.

## 1. The stage

- [x] 1.1 **perf: the guard** — [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3).
  File: `tests/perf/store/test_batch_class_reads_cost.py`. Success: asserts at 1.35, warns between
  1.25 and 1.35; one warm-up round discarded per N; the table holds 5 per-round times, the median
  and the ratio; written to the file, not printed; `make lint` green.
- [x] 1.2 **evidence: one run** (passed in 126 s; ratio 1.15 at N = 100, 1.13 at N = 10) (lead) — the file restricted to `make test-perf`'s flags, in the
  background; numbers in `evidence/measurement.md`. Success: TC-1 passes, the table is recorded.
- [x] 1.3 **review and gates** (review: no Critical; `make check-all` green) (lead) — one L2+L3 pass (TINY); `make check-all`; PR into
  `develop`, `Closes #614` stated by hand after merge.

## Open issues

- [ ] **#614**: close by hand after the merge, naming the PR. Why: the owner closes issues
  explicitly.
