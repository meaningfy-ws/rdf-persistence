# Profile: the cost of five suspects under load

Taken 2026-12-21 at commit `e3e43e30c` (branch `feat/performance-assessment-1`), by the lead's hands
for tasks 1.7 to 1.10. **Every figure here is a loaded-machine figure.**

## Method

Follows [design.md D-2 and D-3](../design.md#d-2): each perf file ran alone, three times
(`uv run pytest <file> -m perf -s -p no:randomly`), in three rounds (all files, then again, then again, so
the runs of one file are 30 to 60 minutes apart); the stream test S the same way. A *figure* is the
median of the three run medians, its *range* the lowest to the highest run median, its p95 the median of
the three run p95s. Warm-ups and run counts are D-2's.

**These are loaded-machine figures, ranking indicative.** The machine is shared and was never idle: the
load average was 14 to 29 on 20 cores, 24 to 39 test or build processes and 5 to 37 containers of other
sessions ran throughout (*Machine*). The owner decided on 2026-12-21 "measure anyway, figures marked
loaded", so the D-2 discard rule for other sessions' processes is waived: no run was discarded for it.
D-5's range-based judgement (a finding rests on the range ends, never on one run) is the only
protection against load: a slowed run can hide a finding, never make one from a single run. Absolute
times are inflated by load, in-process client and app (RISK-2), and the 512 MB Fuseki heap (Q-7 a).
No figure here is a production latency, and none is a budget (DEC-13).

Not as D-2 says: runs were not "clean" (above); the figures of a 1,000-chapter write rest on one timed
run per file run (D-2). The unit of a run is one file, run by `temp/run_round.sh` (not committed), which
wrote `uptime`-form snapshots (`/proc/loadavg`, `nproc`, `pgrep` count, `docker ps` count) before and after.

## Machine

All rows: commit `e3e43e30c`, 20 cores, Fuseki heap 512 MB, **loaded: yes**. Load is 1/5/15-minute
average; procs = `pgrep -fa 'pytest|vitest|make |docker build'` lines (includes the run's own); cont. =
`docker ps` count.

| Run | Start | Load before | Procs, cont. before | Load after | Procs, cont. after | Seconds |
|---|---|---|---|---|---|---|
| write r1 | 08:24 | 20.80 18.65 17.90 | 31, 5 | 20.55 18.81 18.03 | 39, 5 | 168 |
| listing r1 | 08:26 | 20.55 18.81 18.03 | 39, 5 | 16.85 18.95 18.89 | 30, 5 | 701 |
| referrers r1 | 08:38 | 16.85 18.95 18.89 | 30, 5 | 20.24 19.56 19.25 | 34, 5 | 409 |
| events r1 | 08:45 | 20.24 19.56 19.25 | 34, 5 | 19.52 18.80 19.00 | 31, 5 | 529 |
| stream r1 | 08:54 | 19.52 18.80 19.00 | 31, 5 | 18.99 18.74 18.97 | 31, 5 | 25 |
| write r2 | 08:54 | 19.34 18.81 18.99 | 31, 5 | 18.19 18.56 18.87 | 31, 5 | 149 |
| listing r2 | 08:57 | 18.19 18.56 18.87 | 31, 5 | 21.69 19.46 18.83 | 31, 37 | 707 |
| referrers r2 | 09:09 | 21.69 19.46 18.83 | 31, 37 | 18.32 18.80 18.88 | 27, 5 | 407 |
| events r2 | 09:15 | 18.32 18.80 18.88 | 27, 5 | 22.62 21.70 20.28 | 32, 17 | 627 |
| stream r2 | 09:26 | 22.62 21.70 20.28 | 32, 17 | 22.40 21.72 20.32 | 32, 17 | 21 |
| write r3 | 09:26 | 21.96 21.64 20.30 | 32, 17 | 20.69 21.03 20.27 | 32, 19 | 168 |
| listing r3 | 09:29 | 20.69 21.03 20.27 | 32, 19 | 21.79 18.11 18.26 | 26, 5 | 689 |
| referrers r3 | 09:40 | 21.79 18.11 18.26 | 26, 5 | 29.41 24.22 20.69 | 26, 5 | 447 |
| events r3 | 09:48 | 29.41 24.22 20.69 | 26, 5 | 21.30 23.04 22.18 | 24, 5 | 667 |
| stream r3 | 09:59 | 21.30 23.04 22.18 | 24, 5 | 20.44 22.71 22.09 | 24, 5 | 25 |

Total load seen: 1-minute average 13 to 29.4 (before/after the runs 14.2 to 29.4), checks clean: no
(every row). Raw logs: `temp/runs/` (not committed).

## Figures

Units: ms. Run medians are r1, r2, r3. `g` is growth by D-5 between the size above and this one
(figure ratio over size ratio); `lo/hi` is the lowest run median here over the highest one at the size
above, to be compared with the size ratio (D-5's superlinear rule). All on Fuseki unless the store says
"fake".

### W: `POST` of `book_of(n)`, #1052 (budget: none)

| Chapters | Store | Run medians | Figure | Range | p95 | g | lo/hi vs ratio |
|---|---|---|---|---|---|---|---|
| 1 | fuseki | 174, 184, 302 | 184 | 174–302 | 360 | | |
| 10 | fuseki | 280, 228, 303 | 280 | 228–303 | 323 | 0.15 | 0.8 vs 10 |
| 100 | fuseki | 442, 487, 519 | 487 | 442–519 | 708 | 0.17 | 1.5 vs 10 |
| 1,000 | fuseki | 4,005, 3,442, 3,631 (1 timed run each) | 3,631 | 3,442–4,005 | 3,631 | 0.75 | 6.6 vs 10 |
| 1 | fake | 147, 107, 114 | 114 | 107–147 | 297 | | |
| 10 | fake | 172, 173, 165 | 172 | 165–173 | 476 | 0.15 | 1.1 vs 10 |
| 100 | fake | 1,052, 1,257, 1,126 | 1,126 | 1,052–1,257 | 1,261 | 0.65 | 6.1 vs 10 |
| 1,000 | fake | 107,540, 94,245, 108,518 (1 timed run each) | 107,540 | 94,245–108,518 | 107,540 | 9.55 | 75 vs 10 |

### S: the stream of 1,226, #971 (budget `STREAM_MEDIAN_MS` 1,045)

| Size | Run medians (from the assertion message) | Figure | Range | p95 |
|---|---|---|---|---|
| 1,226 | 1,537, 1,880, 2,073 | 1,880 | 1,537–2,073 | not printed by the test |

### H and X: `held_by` and `not_held_by` pages of 50, #963 (budget `PAGE_MEDIAN_MS` 300)

| Held N | Test | Run medians | Figure | Range | p95 | g | lo/hi vs ratio |
|---|---|---|---|---|---|---|---|
| 1,000 | H | 268, 227, 220 | 227 | 220–268 | 272 | | |
| 10,000 | H | 1,518, 1,663, 2,000 | 1,663 | 1,518–2,000 | 1,938 | 0.73 | 5.7 vs 10 |
| 100,000 | H | not measured: setup failed (see *Notes*) | | | | | |
| 1,000 | X | 265, 256, 191 | 256 | 191–265 | 285 | | |
| 10,000 | X | 5,481, 4,596, 4,052 | 4,596 | 4,052–5,481 | 5,080 | 1.80 | 15.3 vs 10 |
| 100,000 | X | not measured: setup failed (see *Notes*) | | | | | |

### D: `DELETE` of one unreferenced book, #252 b (budget: none)

| N books | Run medians | Figure | Range | p95 | g | lo/hi vs ratio | Time in `kit.collaboration` opening, per run (ms, over 20 runs) |
|---|---|---|---|---|---|---|---|
| 1,000 | 162, 307, 150 | 162 | 150–307 | 204 | | | 5.6, 5.5, 4.7 |
| 10,000 | 220, 310, 153 | 220 | 153–310 | 317 | 0.14 | 0.5 vs 10 | 15.5, 5.6, 4.7 |
| 100,000 | not measured: setup failed | | | | | | |

### R: first page of `…/referrers`, #252 d (budget: none)

| N books | Run medians | Figure | Range | p95 | g | lo/hi vs ratio |
|---|---|---|---|---|---|---|
| 1,000 | 145, 143, 156 | 145 | 143–156 | 179 | | |
| 10,000 | 1,468, 1,349, 1,407 | 1,407 | 1,349–1,468 | 2,140 | 0.97 | 8.7 vs 10 |
| 100,000 | not measured: setup failed | | | | | |

### C: refused cascade, #252 c (budget: none)

| M authors | Run medians | Figure | Range | p95 | g | lo/hi vs ratio |
|---|---|---|---|---|---|---|
| 10 | 287, 257, 374 | 287 | 257–374 | 307 | | |
| 100 | 1,505, 1,535, 2,225 | 1,535 | 1,505–2,225 | 1,962 | 0.54 | 4.0 vs 10 |
| 499 | 10,657, 10,140, 13,159 | 10,657 | 10,140–13,159 | 12,056 | 1.39 | 4.6 vs 4.99 |

### E1, E2, E3: relay backlog, resume, open streams, #125 (budget: none)

| Id | N | Run medians | Figure | Range | p95 | g | lo/hi vs ratio |
|---|---|---|---|---|---|---|---|
| E1 | 10 | 58, 55, 69 | 58 | 55–69 | 388 | | |
| E1 | 100 | 157, 89, 165 | 157 | 89–165 | 485 | 0.27 | 1.3 vs 10 |
| E1 | 1,000 | 1,207, 1,302, 1,373 | 1,302 | 1,207–1,373 | 2,434 | 0.83 | 7.3 vs 10 |
| E2 | 10 | 29, 35, 34 | 34 | 29–35 | 37 | | |
| E2 | 100 | 117, 125, 135 | 125 | 117–135 | 162 | 0.37 | 3.3 vs 10 |
| E2 | 1,000 | 1,472, 1,252, 1,382 | 1,382 | 1,252–1,472 | 1,501 | 1.10 | 9.3 vs 10 |
| E3 | 10 | 166, 232, 175 | 175 | 166–232 | 192 | | |
| E3 | 100 | 706, 781, 716 | 716 | 706–781 | 838 | 0.41 | 3.1 vs 10 |
| E3 | 1,000 | 4,148, 4,060, 4,447 | 4,148 | 4,060–4,447 | 5,195 | 0.58 | 5.2 vs 10 |

## W-phase

One write under `cProfile` after the warm-up, on Fuseki, run 1 (`temp/runs/write-r1.log`): 1.30 s at 100
chapters, 12.96 s at 1,000 (the unprofiled figure at 1,000 is 3.6 s: the profiler inflates Python-side
time; only shares are read). Functions in the top 25 by cumulative time, and their growth:

| Function | 100 chapters | 1,000 chapters | Growth | Share at 1,000 |
|---|---|---|---|---|
| `pyshacl` `validate` / `run` (via `rdf_persistence/schema/services/shacl.py` `_validate_on_a_copy`) | 0.50–0.59 s | 4.53–4.61 s | 8 to 9 times | 35% |
| `rdf_persistence/api/services/document_render.py` `frame` → `persistence/services/jsonld.py` `frame` → `pyld` `frame`, `add_value` | below the top 25 (under 0.24 s) | 3.1–3.2 s | over 13 times | 24% |

No function in the top 25 grows over 10 times at both ends measured; the pyld framing does by its lower
bound. SHACL validation (shape-based property checks) and JSON-LD framing of the response are where the
1,000-chapter write spends its time in Python; the Fuseki requests are not the larger share. The 100
and 1,000 profiles of runs 2 and 3 are in the logs and were not used.

## Notes

- **Loaded machine.** See *Method* and *Machine*: all figures indicative.
- **Not measured at 100,000 (H, X, D, R).** The setup's `import_quads` to Fuseki (`persistence/adapters/fuseki.py:64`,
  through `sparql_protocol.py`) failed in all three runs of listing and of referrers with
  `httpx.WriteTimeout` → `StoreUnavailable: Fuseki is unreachable` while the request body was sent; the
  test Fuseki has a 512 MB heap (Q-7 a) and the machine was loaded. By the error matrix this is a note
  ("not measured at 100,000: setup error, 512 MB heap named"), not a finding: the timed operation did
  not run. Ranking uses the largest size measured, 10,000. The same failure at 1,000 and 10,000 did not occur.
- **Run failures.** `listing` and `referrers` exit 1 in every run, only for the 100,000 ids above; `stream`
  exits 1 in every run because its own budget assertion fails (figures taken from the message, which
  names the median). No Fuseki death, no run over 600 s, none discarded.
- **W on the fake store is a note (DEC-2).** 107,540 ms at 1,000 chapters is superlinear (lo/hi 75 against
  10) on the fake store alone; on Fuseki the same write is 3,631 ms with growth under 1. It is the fake
  store's in-process parsing, as `measurements.md` found. Not ranked.
- **D.** The time inside `kit.collaboration` opening is 4.7 to 15.5 ms of a 150 to 310 ms delete (the
  15.5 is one run's outlier); not a cost. Growth under 1.
- **C.** 10.7 s at 499 authors with no budget; not superlinear by D-5 (4.0 and 4.6 against 10 and 5) and
  its growth by figures (1.39 for 100 to 499) is inside the range overlap. Not a finding by the rule; the
  figure is for the owner (the refusal reads all rows of every root, `code-facts.md`).
- **R, E1, E2** are the nearest to the superlinear line (lo/hi 8.7, 7.3, 9.3 against 10), none over.
- **E4 (h4) probe fails.** Code: `relay.py` `_drain` publishes first (`_publish`), and only after a
  successful publish and `mark_relayed` calls `self._hub.offer(tenant, activity)`; a failed publish
  returns from `_drain` before the offer. Probe (`temp/test_event_probes.py::test_h4_*`, fake store, a
  `DownBus`, one open stream, one commit): no event reached the stream within 3 s
  (`0 of 1 events within 3 s`). With a down bus, open streams get nothing until the bus is back.
- **E5 (h5) probe fails.** Code: `service_startup.py`'s lifespan `finally` cancels the relay task and
  closes the event bus; nothing closes the hub (`event_hub.py`: `CLOSED` is put only by `_close` on a
  full queue), and `event_stream` ends only on `CLOSED`, expiry (`max_lifetime`) or disconnect. Probe
  (`test_h5_*`, fake store, one open stream, the lifespan exited, 3 s later): the stream had not
  ended and the hub still held 1 follower. On shutdown an open stream does not end by itself.
- **S bisect (task 1.9).** D-7: good = `972bf61f6` (the commit that added `STREAM_MEDIAN_MS = 1045`,
  2026-12-02; 1,615 commits before HEAD), bad = `e3e43e30c`. Under load the good commit passed once
  and failed once (1,067 ms), so the bisect is near its noise floor at the good end; the bad end is at
  1,537 to 2,073. `git bisect run` over 11 steps (steps with a failing median were all 1,301 to 1,441 ms,
  the passing ones at or under 1,045 ms; `--no-sync` was added so the worktree's venv stayed as it was)
  found `25291d760` "fix: count roots, not graphs, on a keyset page" (2026-12-07, `sparql_catalogue.py`).
  Its parent `b7d5a11b3` passed (median ≤ 1,045 ms) in 3 of 3 runs; `25291d760` failed with run medians
  1,388, 1,380 and 1,400 ms. Ranges do not overlap: a single commit.

## Ranked findings

Rule: D-5. Budgets: D-4. Time lost at the largest size measured (10,000, or 1,226 for S), with its
range from the lowest and highest run median. Largest size measured is 10,000 for H and X (100,000
failed in setup).

| Rank | Suspect | Size where it hurts | Figure (ms) | g | Time lost (ms) | Why a finding | Likely cause | Moved by `split-the-themes`? |
|---|---|---|---|---|---|---|---|---|
| 1 | #963 X: `not_held_by` page of 50 | 10,000 held of 20,000 | 4,596 (4,052–5,481) | 1.80 | 4,296 (3,752–5,181) | over budget (lowest 4,052 > 300) and superlinear (lo/hi 15.3 > 10) | the excluded plan reads the shelf's whole member list (`listing_membership.py` `held_plan`/`_members`, `Collaboration.members`, returned whole, no cap) and filters against it | no (archived; no task moves `api/entrypoints/listing_membership.py` or `collaboration/services/`) |
| 2 | #963 H: `held_by` page of 50 | 10,000 held | 1,663 (1,518–2,000) | 0.73 | 1,363 (1,218–1,700) | over budget (lowest 1,518 > 300) | the same member list; cost grows with members though not superlinearly | no, as above |
| 3 | #971 S: stream of 1,226 | 1,226 | 1,880 (1,537–2,073) | n/a | 835 (492–1,028) | over budget (lowest 1,537 > 1,045 in 3 of 3 runs) | bisect: `25291d760` count roots, not graphs, on a keyset page (`persistence/services/sparql_catalogue.py`) | no (archived; no task names `sparql_catalogue.py`) |

Unranked (no figure; D-5): **#125 h4** (a down bus keeps commits from open streams) and **#125 h5**
(shutdown does not end open streams); both probes fail, see *Notes*.

Not findings by the rule, with the largest figure and why: W on Fuseki 3,631 ms at 1,000 chapters
(growth 0.75, lo/hi 6.6); D 220 ms at 10,000; R 1,407 ms at 10,000 (lo/hi 8.7); C 10,657 ms at 499
(lo/hi 4.6 against 5); E1 1,302 ms, E2 1,382 ms, E3 4,148 ms at 1,000 (lo/hi 7.3, 9.3, 5.2). Because the
machine was loaded, R and E2 (lo/hi near 10) could be findings on a quiet one; D-5 cannot say.

`split-the-themes` is archived (`openspec/changes/archive/2026-12-21-split-the-themes/tasks.md`); read
for the modules of each finding, none is a module it moves; the relay is touched only by a test patch (TC-2.2c).

## Issue drafts

Not posted. The owner approves each, then the lead opens or posts it and adds the link here. Each
carries the method row: "Loaded-machine figure, median of three runs of `uv run pytest <file> -m perf -s
-p no:randomly`, commit `e3e43e30c`, Fuseki 5.6.0 heap 512 MB, in-process toy service, load average 14 to
29 on 20 cores; ranking indicative; absolute times are not production latencies (RISK-2)."

### #963 (comment): held and excluded listing

> Measured under load (see the method row below). Pages of 50 with `fields=`, a shelf holding N of 2N
> books:
>
> | N held | `held_by` median (range) | `not_held_by` median (range) |
> |---|---|---|
> | 1,000 | 227 ms (220–268) | 256 ms (191–265) |
> | 10,000 | 1,663 ms (1,518–2,000) | 4,596 ms (4,052–5,481) |
> | 100,000 | not measured: the quad import to Fuseki timed out in setup (heap 512 MB) | same |
>
> Both are over `PAGE_MEDIAN_MS` (300 ms) at 10,000, and `not_held_by` grows faster than linearly
> (lowest run at 10,000 over the highest at 1,000 is 15 times for a 10-times size). The members are read
> whole (`held_plan`/`_members`, `Collaboration.members`). Suggest: a bounded plan (a limit or a
> query-side filter) for both. This comment proposes no fix.
> *Method row.*

### #971 (comment): the stream budget

> Measured under load (method row below): the stream test over 1,226 items has run medians 1,537, 1,880
> and 2,073 ms against 1,045 ms. It is over budget in all three runs. The first bad commit by `git bisect`
> (good `972bf61f6`, 2026-12-02) is `25291d760` "fix: count roots, not graphs, on a keyset page"
> (`sparql_catalogue.py`): its parent passed in three runs, it failed with 1,388, 1,380 and 1,400 ms; the
> ranges do not overlap. The machine was loaded, so the absolute numbers are inflated; the good commit
> itself measured 1,067 ms once under the same load. Not re-baselined, no budget changed (DEC-14).
> *Method row.*

### #125 (comment): the open-stream hypotheses

> Measured (loaded machine, method row below) and probed:
> - **h1 relay backlog behind a down bus:** `run_once()` 58 ms at 10, 157 ms at 100, 1,302 ms at 1,000
>   (growth under 1, lo/hi 7.3): not a finding.
> - **h2 resume:** 34 ms at 10, 125 at 100, 1,382 at 1,000 (lo/hi 9.3, near linear): not a finding.
> - **h3 open streams:** a commit reaching N streams takes 175 ms at 10, 716 at 100, 4,148 at 1,000:
>   not superlinear.
> - **h4 fails:** `Relay._drain` offers to the hub only after a successful publish, so with a down bus
>   an open stream gets nothing; a probe on the fake store with one open stream saw no event in 3 s.
> - **h5 fails:** the lifespan cancels the relay and closes the bus but nothing closes the hub, so an
>   open stream does not end on shutdown (probe: still open, one follower, 3 s after the lifespan ended).
> The probes are throwaway (not committed). This comment proposes no fix.
> *Method row.*

### #1052 (comment): write cost

> Measured under load on Fuseki (method row below): a `POST` of a book of n chapters takes 184 ms (1),
> 280 (10), 487 (100) and 3,631 ms (1,000; range 3,442–4,005). Growth by figures is under 1 at every
> step: not a finding on Fuseki. On the fake store the 1,000-chapter write takes 107,540 ms (a fake-only
> figure, a note by DEC-2). One write at 1,000 chapters under `cProfile` spends its Python time mainly in
> `pyshacl` validation (35%, 8 to 9 times its 100-chapter time) and JSON-LD framing of the response (24%,
> over 13 times). Suggest the owner decides whether this closes #1052. *Method row.*

### #252 (comment): delete, referrers, refused cascade

> Measured under load (method row below), at 1,000 and 10,000 books (100,000 not measured: setup import
> timed out, heap 512 MB): a delete of an unreferenced book 162 and 220 ms, of which opening
> `kit.collaboration` is 5 to 15 ms; the first referrers page 145 and 1,407 ms (lowest at 10,000 over
> highest at 1,000 is 8.7 for 10; near the superlinear line, not over); a refused cascade of M = 10, 100,
> 499 authors 287, 1,535 and 10,657 ms. None is a finding by the rule (no budget, not superlinear);
> the referrers page and the cascade are the figures to watch. *Method row.*

No new issue is drafted: every finding belongs to an open issue.

## Owner approval and links

The owner approved all drafts on 2026-12-21 (bot item 152, "Approve all drafts"). Each was posted as a
comment on its open issue (no new issue was drafted):

- #963: https://github.com/meaningfy-ws/rdf-persistence/issues/963#issuecomment-7910482315
- #971: https://github.com/meaningfy-ws/rdf-persistence/issues/971#issuecomment-7910482739
- #125: https://github.com/meaningfy-ws/rdf-persistence/issues/125#issuecomment-7910483185
- #1052: https://github.com/meaningfy-ws/rdf-persistence/issues/1052#issuecomment-7910483535
- #252: https://github.com/meaningfy-ws/rdf-persistence/issues/252#issuecomment-7910483932
