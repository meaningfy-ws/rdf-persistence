# Measurement: the guard after #614

Task 1.2 (TC-1, design D-1 to D-3).

## How it was run

- `uv run pytest tests/perf/store/test_batch_class_reads_cost.py -m "perf and not quarantine" -rw`
  (the flags of `make test-perf`, restricted to the file), once, 2026-12-01, on the shared
  development machine, branch `test/batch-perf-guard-followups` at `1a7a886ea`, Fuseki from the
  testkit plugin.
- One warm-up round per N discarded, then 5 measured rounds per route. Only the batch request is
  timed.
- Result: **1 passed in 125.94 s**, no warning (ratio at N = 100 under 1.25).

## Results (seconds)

| N | route | r1 | r2 | r3 | r4 | r5 | median | ratio |
|--:|---|--:|--:|--:|--:|--:|--:|--:|
| 1 | magazines | 0.2702 | 0.2185 | 0.2933 | 0.2467 | 0.2389 | 0.2467 | 0.85 |
| 1 | books | 0.3148 | 0.2098 | 0.2893 | 0.4997 | 0.2555 | 0.2893 | |
| 10 | magazines | 0.5860 | 0.8828 | 0.9203 | 0.6027 | 0.5574 | 0.6027 | 1.13 |
| 10 | books | 0.7928 | 0.5328 | 0.5356 | 0.7743 | 0.5078 | 0.5356 | |
| 100 | magazines | 5.7841 | 6.0420 | 5.8025 | 5.6671 | 5.9201 | 5.8025 | 1.15 |
| 100 | books | 5.0438 | 5.2650 | 5.0568 | 5.5021 | 4.9946 | 5.0568 | |

Measured rounds 1, 3 and 5 run books first; 2 and 4 run magazines first (design, *Under the
floor*, W1).

## Reading

- **N = 100: 1.15**, under the trigger 1.25 (1.11 and 1.08 on the two runs of `batch-class-reads`).
  PD-3's decision is unchanged.
- **N = 10: 1.13**, against 1.60 and 1.75 before, which had no warm-up round. At N = 10 each
  route has two slow rounds of about 0.8 to 0.9 s and three of about 0.5 to 0.6 s, so a median
  of 5 sits on the edge between the two groups. The slow rounds fall on both routes and in both
  positions; they look like noise from the shared store or machine, not a cost of the class read.
  One run does not prove that. The earlier 1.60 and 1.75 fit "the first sizes ran colder" better
  than "a batch of ten pays relatively more", but no run here repeats them.
- N = 1 is noise, as before (0.85).
