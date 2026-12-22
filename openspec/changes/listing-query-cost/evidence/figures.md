# Figures of listing-query-cost

## Stage 1, before

Commit `63cb4b7fb`, 2026-12-22, a shared 20-core machine under load (not an acceptance figure,
DEC-6). Python 3.13.11 (the worktree's `uv` default). Fuseki in a test container.

`uv run pytest tests/perf/store/test_profile_listing.py -m perf -s -p no:randomly`, three runs, one
after another. A page of 50 summaries, 20 timed requests after 3 warm-ups. The size is the number
of books the shelf holds; the tenant has twice as many.

Load average (1, 5, 15 min) before each run: 22.45, 23.13, 24.81 · 20.76, 27.97, 28.15 ·
29.81, 33.57, 32.35; after the third: 21.28, 22.79, 26.89.

| Filter | Held | Median ms, range of 3 runs | p95 ms, range of 3 runs |
|---|---|---|---|
| `held_by` | 1,000 | 232.9 to 290.2 | 289.2 to 416.8 |
| `held_by` | 10,000 | 1593.3 to 2059.8 | 1823.7 to 2690.6 |
| `not_held_by` | 1,000 | 278.2 to 325.6 | 325.9 to 489.7 |
| `not_held_by` | 10,000 | 4222.4 to 4728.4 | 4843.6 to 6065.3 |
| both | 100,000 | not measured | not measured |

100,000: both cases failed in all three runs while the fixture imported the quads
(`StoreUnavailable`, from `httpx.WriteTimeout`); not a criterion (DEC-5).

### One `held_by` page at 10,000 under `cProfile`

One request after 3 warm-ups; load average before: 23.03, 23.12, 26.95. Wall: 1565.5 ms without
the profiler, 2133.2 ms with it. The profiler slows the Python parts and not the store, so the
Python shares are on the high side.

| Part | Share of the profiled wall | Note |
|---|---|---|
| store (the process waits for Fuseki) | 68.4 % | listing query 1413.3 ms (body 2,401,491 bytes), collection read 60.1 ms, one other query 13.3 ms |
| collection read and decode (Python) | 17.0 % | `gather`: `get_graph` 10.6 % (mostly the Turtle parse), `decoded` 6.4 % |
| `policy.may` | 8.3 % | 10,003 calls |
| query text | 1.1 % | `summary_query`, 24.5 ms, nearly all in `_membership_parts` |
| rest | 5.2 % | by subtraction |
