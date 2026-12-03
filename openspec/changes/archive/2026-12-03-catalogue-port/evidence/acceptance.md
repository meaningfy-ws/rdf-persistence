# Acceptance: catalogue-port (tasks 6.1, 6.2)

## 6.1 The measurement (DEC-9, D-22, D-24)

Not made on the first consumer's demo: on 2026-12-03 its stack ran rdf-persistence 0.22.0, before
this change, and belongs to another repository's worktree. The developer settled it on 2026-12-03:
the change is archived on the perf guard's numbers, and the demo measurement is owed (follow-up
7.12) until the consumer runs a release with stage 4.

The perf guard (`tests/perf/store/test_catalogue_budgets.py`, task 5.5), through the in-process
app on Fuseki 5.6.0, on the 1,226-aggregate fixture of stage 0, on a shared machine. Medians are
asserted, p95 recorded (Q-21). Two builder runs and the lead's `make test-perf` (14 passed) on PR
#731:

| Read | DEC-9 target (p95) | Asserted median | Median | p95 | Verdict |
|---|---|---|---|---|---|
| Summary page of 100 (1,226 books) | ≤ 300 ms | ≤ 300 ms | 73 to 78 ms | 100 to 158 ms | met |
| Stream of all 1,226 books, request to last line | ≤ 1 s | ≤ 1,045 ms (spike median 871 ms × 1.2) | 746 to 762 ms | 1,135 to 1,299 ms | missed at p95 (DEC-10: EPIC B, task 7.3) |
| Lookup `text=dun`, four classes | none | ≤ 225 ms (150 ms × 1.5) | 112 to 150 ms | 154 to 162 ms | regression guard |

The spike (stage 0, `spike-timing.md`) measured the page's (c)+(d) at 156 ms p95 and the full walk
(g) at 1,030 ms p95 (median 871 ms).

## 6.2 Sign-off

The developer signed off the delivered scenarios and these numbers on 2026-12-03, with the
manual demo measurement owed (7.12), the scenario "the IRI in full or compact" reworded to what is
tested (D-50), and D-42 kept.
