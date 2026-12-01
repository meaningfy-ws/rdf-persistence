# Measurement: the class reads of a batch of replaces

Task 1.2 (TC-2, design PD-2), decided by DEC-2 in task 1.3 (design D-2).

## How it was run

- Test: `tests/perf/store/test_batch_class_reads_cost.py`, on Fuseki (the session's container from
  the testkit plugin), the toy service with its defaults.
- Command: the `make test-perf` invocation restricted to this file,
  `uv run pytest tests/perf/store/test_batch_class_reads_cost.py -m "perf and not quarantine" -s`,
  run once, 2026-12-01, on the shared development machine, branch `feat/batch-class-reads` at
  `6737be0c1` plus the test.
- Per N: N magazines and N books created by `POST`, then 5 rounds of one batch of N `PUT`s per
  route, the routes alternating and swapping first place each round, each round under the versions
  the previous one answered. Only the `POST /rp-transactions` call is timed.
- Bodies: a magazine holds `label` and `description`; a book adds `authors` and `genre` (RISK-2:
  similar size, the book slightly larger).

## Results (median of 5 rounds, seconds)

|   N | magazines (family) | books (no descendant) | ratio |
|----:|-------------------:|----------------------:|------:|
|   1 |             0.2361 |                0.2808 |  0.84 |
|  10 |             0.9721 |                0.6072 |  1.60 |
| 100 |             6.7466 |                6.0691 |  1.11 |

Second run, after the rebase onto `develop` with `toy-service-without-workarounds` merged
(2026-12-01, a busier machine: every batch slower; the test now carries its own 600 s timeout, D-8):

|   N | magazines (family) | books (no descendant) | ratio |
|----:|-------------------:|----------------------:|------:|
|   1 |             0.3658 |                0.3738 |  0.98 |
|  10 |             1.7110 |                0.9761 |  1.75 |
| 100 |            11.8500 |               10.9363 |  1.08 |

Read with TC-1's counts beside it: a batch of N replaces sends 2N `READ_GRAPH` on `magazines` and
N on `books` (design D-1).

## Decision

DEC-2 compares the medians at N = 100: **1.11, under 1.25** (1.08 on the second run), so DEC-1 (a) holds: no production code
changes, tasks 2.1 to 2.3 are struck, the TC-1 guard and this test stay, and #594 closes.

N = 1 and 10 are recorded only (PD-2). The ratio at N = 10 is high on both runs (1.60, 1.75), so
it is not a one-off; it is unexplained. Moving a median of 5 takes at least three slow rounds, and
the run discards no warm-up round, so the first sizes run on a colder store than N = 100. A batch
of about ten replaces may pay relatively more for its class reads than a batch of a hundred; the
follow-up issue (design D-7) asks for the per-round times that would tell. At N = 100 the N extra reads add about 11 % to a batch that already
sends N reads, N writes and the validation of N bodies.

The ratio is biased low (RISK-2): a book body carries two more slots than a magazine body, so the
books batch, the denominator, validates and writes more. The size of that effect was not measured;
the 0.14 margin to 1.25 is what it would have to exceed to change the decision.
