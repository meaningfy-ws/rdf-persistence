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

## Stage 1, after the rewrite

Commit `1657494f8` (D-10), 2026-12-22, the same machine and command, three runs one after another,
the 100,000 cases left out (`-k "not n100000"`). Not an acceptance figure (DEC-6).

Load average (1, 5, 15 min) before each run: 27.59, 28.51, 32.77 · 17.20, 23.99, 29.78 ·
24.81, 26.00, 29.09; after the third: 22.61, 27.78, 29.40.

| Filter | Held | Median ms, stage 1 after | Median ms, after the rewrite | p95 ms | 300 ms at 10,000 |
|---|---|---|---|---|---|
| `held_by` | 1,000 | 116.7 to 161.4 | 56.5 to 74.2 | 68.0 to 103.3 | |
| `held_by` | 10,000 | 847.6 to 1205.7 | 126.4 to 141.8 | 132.4 to 157.8 | met |
| `not_held_by` | 1,000 | 135.7 to 180.7 | 68.2 to 84.9 | 75.9 to 95.1 | |
| `not_held_by` | 10,000 | 930.5 to 1155.1 | 320.7 to 437.9 | 345.8 to 728.4 | **not met** |
| `held_by`, `deep` | 10,000 | 1801.2 to 1954.6 | 946.4 to 1014.0 | 1119.8 to 1404.2 | no budget yet |
| `held_by`, ruled | 10,000 | 10061.8 to 11219.9 | 3814.7 to 4831.9 | 4732.6 to 6041.9 | no budget yet |

With the summary join alone reordered (not committed alone), three runs, load 17.83 to 32.55:
`held_by` 353.9 to 438.5 ms, `not_held_by` 433.1 to 558.7 ms at 10,000.

`test_catalogue_budgets.py` and `test_store_budgets.py` pass on the same commit.

### The parts of the query at 10,000, each sent alone to Fuseki

Medians of 5 requests after 1 warm-up, a kept Fuseki with the profile's data, load 17 to 53, so
compare within a row only.

| Part | Before | After |
|---|---|---|
| whole query, `held_by` | 950 to 1251 ms | 148 ms |
| whole query, `not_held_by` | 1032 to 1172 ms | 301 to 317 ms |
| whole query, no filter | 808 ms | 123 ms |
| count and page, no summary join | 418 ms | |
| summary join of the page roots | about 800 ms | (kind second: 167 ms with the page) |
| count, `held_by` / `not_held_by` | 189 / 223 ms | 57 / 206 ms |
| page, `held_by` / `not_held_by` | 164 / 236 ms | 67 / 265 ms |
| count and page with no membership | 104 to 142 ms | |

The membership alone is cheap (the collection's `has_part` answers in 20 ms). Pinning its graph
without `VALUES`, or dropping the own-graph filter, changed the count by under 40 ms. Left in an
excluded page: `FILTER NOT EXISTS`, about 100 to 150 ms in each of the count and the page.

## Stage 1, final

Commit `66146a6d2`, 2026-12-23, the same machine and command, three runs one after another. Not an
acceptance figure (DEC-6).

Load average (1, 5, 15 min) before each run: 3.24, 1.49, 1.19 · 16.77, 21.89, 15.02 · 45.76, 38.37,
28.21; after the third: 41.38, 34.85, 31.92.

| Filter | Held | Median ms, 3 runs | p95 ms, 3 runs | 300 ms at 10,000 |
|---|---|---|---|---|
| `held_by` | 1,000 | 59.9 to 116.4 | 66.8 to 186.3 | |
| `held_by` | 10,000 | 147.3 to 206.5 | 154.6 to 338.9 | met in all three |
| `not_held_by` | 1,000 | 62.6 to 98.1 | 68.6 to 116.0 | |
| `not_held_by` | 10,000 | 262.2 to 325.9 | 280.3 to 440.5 | **not met**: 325.9 in run 1; 262.2 and 272.8 in runs 2 and 3 |
| `held_by`, `deep` | 10,000 | 832.3 to 885.4 | 901.9 to 967.1 | no budget yet |
| `held_by`, ruled | 10,000 | 3608.0 to 5428.2 | 5542.0 to 6622.8 | no budget yet |
| both | 100,000 | not measured (`StoreUnavailable` at import) | not measured | not a criterion |

Not superlinear from 1,000 to 10,000 in any run. The excluded page goes to the owner (D-10, OQ-3).

## Stage 2, before

Commit `92a191876`, 2026-12-23, the same machine as stage 1. Fuseki in a test container. Not an
acceptance figure (DEC-6).

`uv run pytest tests/perf/store/test_profile_referrers.py -m perf -s -p no:randomly -k
"referrers_page or refused_cascade"`, three runs, one after another. The referrers page is the first
50 of the referrers of one author (20 requests after 3 warm-ups); the cascade is a refused delete of
a shelf of authors (5 after 1).

Load average (1, 5, 15 min) before each run: 24.84, 31.89, 28.86 · 21.12, 26.86, 27.69 · 14.22,
19.60, 24.46.

| Case | Size | Median ms, range of 3 runs | p95 ms, range of 3 runs |
|---|---|---|---|
| referrers page | 1,000 | 146.3 to 161.5 | 163.7 to 358.9 |
| referrers page | 10,000 | 1289.7 to 1532.4 | 1634.2 to 2398.0 |
| refused cascade | 10 | 234.0 to 375.5 | 243.3 to 416.9 |
| refused cascade | 100 | 1212.3 to 1688.1 | 1286.2 to 1924.2 |
| refused cascade | 499 | 8897.0 to 9536.7 | 9339.4 to 10305.0 |
| referrers page | 100,000 | not measured (the case failed in all three runs) | not a criterion |

### One request under `cProfile`

One request after 3 (2 and 1 timed) warm-ups; load average before: 12.02, 15.43, 21.54.

**Referrers page at 10,000.** Wall 2059 ms without the profiler, 2956 ms with it.

| Part | Share of the profiled wall | Note |
|---|---|---|
| item building (`located`, `referrer_item`) | 62.7 % | 10,000 calls of each, for a page of 50 |
| naming and sorting | 16.7 % | `named` 16.3 %, the sort inside `listed` under 1 % |
| store read and row decode | about 15 % | `referrer_rows` 444 ms of wall |
| judgement | 4.6 % | `policy.may`, 10,000 calls |

Item building is the largest share of the page, so task 2.3 is built (D-5).

**Refused cascade at 499.** Wall 7980 ms without the profiler, 10,087 ms with it. The diagnosis
(`_still_referenced`) reads the referrers 499 times. The process waits for the store 65.4 % of the
wall; the diagnosis's own Python is 14.1 %, `InUse` and naming under 1 %. This wall is the whole
request, the cascade's reads and the refused commit included.

## Stage 2, after

Commit `84db33e30`, 2026-12-23, the same machine. Not an acceptance figure (DEC-6). The load was two
to three times that of the before runs, so before (`92a191876`, a second checkout) and after were
measured again, alternating, in one session. Load average (1 min) before each run of a pair: 18.23
and 26.03 · 20.38 and 39.16 · 39.70 and 25.89.

| Case | Size | Median ms before, 3 runs | Median ms after, 3 runs | p95 ms after |
|---|---|---|---|---|
| referrers page | 10,000 | 1218.2 to 1518.3 | 552.6 to 952.5 | 1001.1 to 2310.5 |
| refused cascade | 499 | 9569.1 to 15033.4 | 7976.3 to 9490.8 | 8746.2 to 10539.2 |

* The cascade's after range lies below its before range, by little at the edge (9490.8 against
  9569.1). `CASCADE_MEDIAN_MS` is the middle after median, 8656 ms, times 1.2: 10,400 ms.
* The referrers page is **not** at or under 300 ms: OQ-3 (D-14).

An earlier set of three after runs, not paired, at load 39 to 47: page at 1,000, 112.7 to 137.2 ms;
at 10,000, 758.6 to 877.2 ms; cascade at 10, 296.1 to 377.8; at 100, 1288.6 to 1582.8; at 499,
8827.6 to 9729.3 ms.

### The diagnosis alone

One refused delete of a shelf of 499 authors, the old loop and the new two reads timed inside the
same request, six times (load 27): the old loop 2189 to 3202 ms, the new diagnosis 252 to 287 ms.
The rest of the request is the cascade's own reads and the refused commit, which this stage does not
change.

## Stage 3, before

Commit `a423ef88d`, 2026-12-23, the same machine as stage 1, **loaded** (load average about 16 to
18). Fuseki in a test container. Not an acceptance figure (DEC-6).

`impact` (GitNexus, index 606 commits behind): `SparqlCatalogue._summaries` LOW, one direct caller
(`page`); `_keyset_query` not in the index, by reading the file two callers (`summary_query`,
`body_query`).

`uv run pytest tests/perf/store/test_catalogue_budgets.py -m perf -s -p no:randomly -k <test>`, one
test at a time, three runs. Page: 100 summaries, 20 requests after 3 warm-ups. Stream: all 1,226, 5
after 1. `uptime` load (1, 5, 15 min) before and after each run.

| Test | Run | Median ms | p95 ms | Load before | Load after |
|---|---|---|---|---|---|
| page | 1 | 74.1 | 88.0 | 16.87, 16.07, 16.13 | 17.04, 16.15, 16.16 |
| stream | 1 | 706.3 | 743.2 | 17.04, 16.15, 16.16 | 18.48, 16.53, 16.28 |
| page | 2 | 81.0 | 121.2 | 18.48, 16.53, 16.28 | 18.41, 16.58, 16.30 |
| stream | 2 | 753.8 | 1123.7 | 18.41, 16.58, 16.30 | 18.09, 16.62, 16.32 |
| page | 3 | 77.9 | 116.9 | 18.09, 16.62, 16.32 | 18.24, 16.70, 16.35 |
| stream | 3 | 790.5 | 1109.3 | 18.24, 16.70, 16.35 | 17.82, 16.69, 16.35 |

Both are within budget (300 ms and 1,045 ms).

### The parts of one summary request, each sent alone to Fuseki

The fourth of the stream's seven summary requests (page size 200, past a position), 3 runs each after
1 warm-up, timed at `store.query` (so with the client's result decoding), by a temporary test that
is not committed. Load average before the parts: 16.72, 16.56, 16.33 (one reading, all four ran
within a second).

| Part | Median ms | Runs ms | Rows | Of the whole |
|---|---|---|---|---|
| count | 11.7 | 11.4, 12.0, 11.7 | 1 | 27 % |
| `BEFORE` | 12.2 | 12.2, 13.1, 10.7 | 1 | 28 % |
| page sub-select | 24.4 | 25.7, 24.4, 24.1 | 201 | 56 % |
| whole request | 43.7 | 45.1, 40.7, 43.7 | 605 | 100 % |

Largest share: the page sub-select (56 %); the summary-join share (whole less the three parts) is
-4.6 ms, that is none measurable: the parts sent alone add up to more than the whole.

## Demo: before and after per path (task 3.4)

After: commit `87340a973` (stages 1 to 3), 2026-12-23, the same machine. Fuseki in a test container.
**The machine was loaded, not idle** (1-minute load average 3.6 to 23 on 20 cores), so these are not
the acceptance figures of DEC-6, and no budget is raised. Before: each stage's own baseline above,
taken in another session under another load. Three runs of each file, one file at a time:
`uv run pytest tests/perf/store/<file> -m perf -s -p no:randomly`.

| Path | Size | Before, median ms (commit) | After, median ms, 3 runs | Target | Reads |
|---|---|---|---|---|---|
| `held_by` page of 50 | 10,000 held | 1593.3 to 2059.8 (`63cb4b7fb`) | 117.3 to 165.2 | ≤ 300, not superlinear from 1,000 (54.2 to 87.4) | met |
| `not_held_by` page of 50 | 10,000 held | 4222.4 to 4728.4 (`63cb4b7fb`) | 279.3 to 352.5 | ≤ 300, not superlinear from 1,000 (73.0 to 88.4) | **not met** in 2 of 3 runs (352.5, 279.3, 311.7); exception D-11, OQ-3 |
| first referrers page | 10,000 books | 1289.7 to 1532.4 (`92a191876`) | 508.8 to 681.3 | ≤ 300 | **not met**; exception D-14, OQ-3 |
| refused cascade | 499 authors | 8897.0 to 9536.7 (`92a191876`) | 6020.1 to 7396.1 | after wholly below before; budget 10,400 | met |
| stream of all summaries | 1,226 | 706.3 to 790.5 (`a423ef88d`); EPIC start 1880 | 522.9 to 699.6 | ≤ 1,045, or a recorded re-baseline (DEC-4) | met, no re-baseline |
| `held_by`, `deep` page of 50 (task 4.9, `16e751e2d`) | 10,000 held | 722.7 to 730.6 (`f6a84eba3`) | 368.6 to 395.4 | ≤ 300, not superlinear from 1,000 (118.5 to 129.4) | **not met**; exception D-22, OQ-3 |
| `held_by`, ruled page of 50 (task 4.9, `16e751e2d`) | 10,000 held | 3346.6 to 3419.9 (`f6a84eba3`) | 279.4 to 351.2 | ≤ 300, not superlinear from 1,000 (60.3 to 65.7) | **not met** in 1 of 3 runs; exception D-22, OQ-3 |

Load average (1, 5, 15 min) before and after each run:

| File | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| `test_profile_listing.py` | 16.97, 16.80, 16.45 · 18.15, 17.49, 16.92 | 8.78, 15.40, 16.57 · 22.99, 20.67, 18.13 | 21.41, 19.69, 18.54 · 17.22, 19.24, 19.73 |
| `test_profile_referrers.py` | 18.15, 17.49, 16.92 · 14.61, 17.55, 17.30 | 22.99, 20.67, 18.13 · 17.43, 19.04, 18.26 | 17.22, 19.24, 19.73 · 3.58, 7.31, 13.80 |
| `test_catalogue_budgets.py` | 14.61, 17.55, 17.30 · 8.78, 15.40, 16.57 | 17.43, 19.04, 18.26 · 21.41, 19.69, 18.54 | 3.58, 7.31, 13.80 · 3.65, 6.77, 13.28 |

* `test_catalogue_budgets.py`: 5 passed in all three runs. Page of 100 summaries: 56.1 to 74.6 ms.
* Also reported, no budget: `held_by` `deep` 907.4 to 965.3 ms and ruled 4330.6 to 4528.9 ms at
  10,000 (stage 4, not built); refused cascade at 10, 166.3 to 213.5 ms, at 100, 819.2 to 965.0 ms.
* 100,000, not a criterion (DEC-5): the listing pages and the delete failed in all three runs with
  `StoreUnavailable`; the referrers page did too in runs 1 and 2 and read 5649.6 ms in run 3.
* The other failures of the two profile files are the budget assertions of the two rows that read
  not met.

## Stage 4, before (task 4.1)

Commit `f6a84eba3`, 2026-12-23, the same machine as stage 1 (20 cores), no other work of this stage
running. Fuseki in a test container. Not an acceptance figure (DEC-6).

`uv run pytest tests/perf/store/test_profile_listing.py -m perf -s -p no:randomly -k
deep_or_ruled`, three runs, one after another: a `held_by` page of 50 at 10,000 held, 20 requests
after 3 warm-ups.

| Shape | Run 1 median / p95 ms | Run 2 | Run 3 |
|---|---|---|---|
| `deep` | 722.7 / 757.5 | 724.7 / 755.3 | 730.6 / 763.4 |
| ruled | 3346.6 / 3625.1 | 3419.9 / 3720.7 | 3347.7 / 3489.1 |

Load average (1, 5, 15 min) before each run: 2.86, 5.93, 10.18 · 2.26, 4.53, 9.06 · 2.69, 3.87,
8.18; after the third: 1.99, 3.26, 7.35.

### Store requests of one `deep` read, per collection entered

One `held_by=…&deep=true` request at 10,000, HTTP requests counted inside `gather` by a temporary
test that is not committed.

| Shape | Collections entered | Requests | Against D-2's count of today |
|---|---|---|---|
| nesting shelf with 10 plain sub-shelves | 11 | 11 graph reads, 1 `heads`: 2 for the nesting shelf, 1 for each sub-shelf | matches |
| ruled shelf | 1 | 2 for the graph read, 51 for `find` | the pages of `find` match; the graph read takes one request more than D-2 says |

A collection of collections was not counted: from the code, one graph read and no `heads`.

## Stage 4, one collection of 1,000 sub-shelves (task 4.8, RISK-7)

Commit `e8cdcc1db` plus the tests of task 4.8, 2026-12-23, the same machine; another tester worked in
the worktree. Reported only, no budget (DEC-5).

`uv run pytest tests/perf/store/test_profile_listing.py -m perf -s -p no:randomly -k
thousand_sub_shelves`: one `held_by=…&deep=true` page of 50 at 10,000 held, 10 books in each
sub-shelf.

| Run | Answer | Time s | Requests | Longest query bytes | All query bytes | Load average before (1, 5, 15 min) |
|---|---|---|---|---|---|---|
| 1 | 503 | 35.115 | 1008 | 752,369 | 1,138,817 | 4.15, 3.02, 3.80 |
| 2 | 503 | 35.124 | 1008 | 752,369 | 1,138,817 | 4.06, 3.22, 3.81 |

**The page is not answered at this size.** In run 2 the 752,369 byte request gave no answer within
the store client's 30 s read timeout (`ReadTimeout`, then `StoreUnavailable`); the rest of the
request took about 5 s. So the time is that of the refusal, not of a page.

The same run on `f6a84eba3` (before stage 4, the member-list form) answers 200: 16.792 s, 1,004
requests, longest query 2,401,491 bytes, all queries 2,703,912 bytes; load average before 3.64,
3.40, 3.80. Stage 4 as built at `e8cdcc1db` makes an answered request fail.

Fixed by D-20 and D-21: at `16e751e2d` the run answers 200 in 5.050, 5.551 and 6.702 s (1,008
requests, longest query 750,385 bytes; the three runs below).

## Stage 4, after (task 4.9)

Commit `16e751e2d`, 2026-12-23, the same machine, no other work of this stage running, three runs one
after another: `uv run pytest tests/perf/store/test_profile_listing.py -m perf -s -p no:randomly -k
'not n100000'`. **Not an idle machine**: other work raised the load during run 3, so these are not the
acceptance figures of DEC-6, and no budget is raised.

Load average (1, 5, 15 min) before each run: 2.44, 2.45, 2.54 · 3.22, 2.74, 2.63 · 4.11, 3.41, 2.92;
after the third: 12.84, 6.34, 4.04.

| Filter | Held | Run 1 median / p95 ms | Run 2 | Run 3 |
|---|---|---|---|---|
| `held_by`, `deep` | 1,000 | 118.5 / 131.5 | 129.4 / 140.8 | 125.1 / 135.1 |
| `held_by`, `deep` | 10,000 | 368.6 / 381.8 | 395.4 / 435.7 | 386.3 / 404.6 |
| `held_by`, ruled | 1,000 | 60.3 / 65.1 | 63.9 / 69.5 | 65.7 / 69.0 |
| `held_by`, ruled | 10,000 | 279.4 / 293.7 | 291.1 / 302.9 | 351.2 / 375.5 |
| `held_by` | 10,000 | 120.2 / 124.6 | 124.0 / 133.7 | 110.3 / 116.1 |
| `not_held_by` | 10,000 | 250.9 / 259.3 | 254.4 / 265.9 | 258.9 / 270.3 |

* The `deep` page is over 300 ms in all three runs, the ruled page in run 3. Neither is superlinear
  from 1,000 (about 3 and 5 times for 10 times the size).
* 100,000 was not run here (not a criterion, DEC-5).

The error-matrix row "A ruled or `deep` page is over 300 ms" applies. Shares of one page at 10,000,
store requests timed by a temporary test, load average 15.3 to 17.6:

| | `deep` | ruled |
|---|---|---|
| Wall | 459.4 ms | 402.6 ms |
| Requests | 14 | 3 |
| Store, all requests | 426.1 ms (93 %) | 371.9 ms (92 %) |
| Listing query | 342.7 ms (9,865 bytes) | 348.1 ms (2,559 bytes) |
| Python, by subtraction | 33.3 ms | 30.7 ms |

The time left is Fuseki answering the joined listing query.
