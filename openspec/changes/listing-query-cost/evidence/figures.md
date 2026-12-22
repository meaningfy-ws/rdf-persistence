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

## Stage 1, after

Commit `621165576`, 2026-12-22, the same machine and command, three runs one after another. Not an
acceptance figure (DEC-6).

Load average (1, 5, 15 min) before each run: 4.89, 3.03, 2.49 · 26.70, 20.40, 12.96 · 21.15, 23.04,
19.08; after the third: 31.88, 25.45, 21.74.

| Filter | Held | Median ms, before | Median ms, after | p95 ms, after | 300 ms at 10,000 |
|---|---|---|---|---|---|
| `held_by` | 1,000 | 232.9 to 290.2 | 116.7 to 161.4 | 128.1 to 174.3 | |
| `held_by` | 10,000 | 1593.3 to 2059.8 | 847.6 to 1205.7 | 981.2 to 1403.0 | **not met** |
| `not_held_by` | 1,000 | 278.2 to 325.6 | 135.7 to 180.7 | 229.0 to 288.8 | |
| `not_held_by` | 10,000 | 4222.4 to 4728.4 | 930.5 to 1155.1 | 962.9 to 1392.1 | **not met** |
| `held_by`, `deep` | 10,000 | none | 1801.2 to 1954.6 | 1927.5 to 2117.1 | no budget yet (stage 4 before) |
| `held_by`, ruled | 10,000 | none | 10061.8 to 11219.9 | 11413.8 to 12015.2 | no budget yet (stage 4 before) |
| both | 100,000 | not measured | not measured | not measured | not a criterion |

* From 1,000 to 10,000 the median grows 6.2 to 7.7 times for 10 times the size: not superlinear.
* Run 1 started on a near-idle machine and is over 300 ms too (853.8 and 1155.1 ms).
* 100,000: both cases failed in all three runs at the fixture's import (`StoreUnavailable`), as
  before.

The error-matrix row "over 300 ms after stage 1" applies: the shares below go to the owner; no
budget is raised.

### One page at 10,000 under `cProfile`, after

One request after 3 warm-ups; load average before: 26.78, 24.85, 21.66.

| | `held_by` | `not_held_by` |
|---|---|---|
| Wall without the profiler | 986.9 ms | 883.6 ms |
| Wall with the profiler | 1128.3 ms | 947.6 ms |
| Listing query (body) | 1011.2 ms (2,323 bytes) | 849.7 ms (2,399 bytes) |
| Two other store requests | 33.7 ms | 22.7 ms |
| Process waits for the store | 91.7 % | 91.4 % |
| `held_plan`, of it `member_source` | 0.6 %, 0.5 % | 0.4 %, 0.4 % |
| `policy.may` | 3 calls (before: 10,003) | 3 calls |

The time left is Fuseki answering the joined listing query.
