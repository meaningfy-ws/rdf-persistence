# Measurements: task 1.1 (DEC-4, D-6)

Lead, 2026-12-05, on `feat/robustness-at-run-time-1` after task 1.6, on the shared machine. That
commit (`b22273f77`) was since rebased; what changed after it (the NDJSON escape, the review fixes
R-3 and R-5, the module split of DD-7) touches neither the write path nor the two locks measured.

**How.** `make test-perf` ran three times: 18 passed each time (337 s, 326 s, 319 s), so every
budget of `tests/perf/test_write_costs.py` holds. `make test-perf` captures the tests' printed
rows, so the rows below come from three more runs of the same file with its output shown
(`uv run pytest tests/perf/test_write_costs.py -m perf -s`, all green). Each figure is the median
of the three runs, taken per column. One `POST` of 1,000 chapters runs once per run (DD-4); the
other sizes run five times after a warm-up. The toy service runs on the fake store.

## SHACL share of a write (TC-1.1a)

| Size (chapters) | median_validate_s | median_request_s | share |
|---|---|---|---|
| 1 | 0.0114 | 0.1103 | 0.108 |
| 10 | 0.0210 | 0.1588 | 0.141 |
| 100 | 0.1205 | 1.3850 | 0.087 |
| 1,000 | 0.8597 | 117.2681 | 0.007 |

No size was refused under the default limits.

## Lock waits, 8 concurrent writers of 100 chapters (TC-1.1b)

| Lock | wait_s | wall_s | share | max_loop_wait_s |
|---|---|---|---|---|
| `SPARQL_PARSER_LOCK` | 0.0001 | 8.6999 | 0.000 | 0.0000 |
| `_PYLD` | 1.1387 | 8.6999 | 0.013 | 0.0000 |

The fake store parses each request under the parser lock too, so these are upper bounds of what a
real store gives (D-6).

## Verdict per rule

| Rule (DEC-4) | Figure | Verdict |
|---|---|---|
| SHACL share at 100 chapters ≤ 0.5 | 0.087 | within; not within 20 % of the rule (RISK-5) |
| Per lock, share ≤ 0.1 | 0.000 and 0.013 | within; not within 20 % |
| Per lock, largest loop wait ≤ 50 ms | 0 ms and 0 ms | within |

No follow-up change is due under DEC-4. SHACL per write and the two process-wide locks stay as
they are.

## Seen beside the rules

- A write of 1,000 chapters takes 112 to 144 s against 1.0 to 1.4 s at 100: the cost grows far
  faster than the size, and SHACL is under 1 % of it. A todo in `tasks.md` (Open issues) asks to
  measure it against Fuseki first, since the fake store's own parsing may be the cause.
- Eight concurrent writers take about as long as eight serial ones (8.4 to 10.9 s wall against
  about 1.0 to 1.4 s each): the work is CPU-bound in one process, which the lock figures confirm
  is not the locks' doing.
