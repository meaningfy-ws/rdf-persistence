# Design: a performance assessment under load

> Derives from: EPIC `performance-assessment` (proposal.md), DEC-1 to DEC-14; issues #1052, #971,
> #963, #252, #125. No capability changes (`skip_specs: true`). SMALL, one stage, starts after none.

## Context

Five issues each hold one suspected cost; this change measures them on Fuseki, ranks them and
drafts one issue text per finding. It edits no production code. The code paths of each suspect
are in `inputs/code-facts.md`.

### Anchors (read on `docs/derive-plans`, 2026-12-19)

| Anchor | What it gives this change |
|---|---|
| `tests/perf/store/test_catalogue_budgets.py` | `timed` (median, p95, printed), `serve` (tenant through the API, catalogue imported as quads), the `toy` fixture form (unique prefix, `relay_interval_seconds=3600`, databases dropped), `STREAM_MEDIAN_MS` 1,045, `PAGE_MEDIAN_MS` 300; #971's test |
| `tests/perf/test_write_costs.py` | `book_of(n)`, sizes 1, 10, 100, 1,000, the 1-chapter warm-up, 5 runs (1,000: once), `timeout(600)`, `validate_spy` (a timing wrapper set by `monkeypatch`) |
| `tests/perf/store/catalogue_fixture.py` | `entries(classes, tenant, scale)` with a count per class, `dataset(...)` (an rdflib `Dataset`) |
| `tests/perf/store/conftest.py`, `tests/conftest.py` | `store`: a client of the session's Fuseki; files under `perf/store/` get the `perf` and `store` markers |
| `rdf_persistence/testkit/containers/compose.yaml` | Fuseki 5.6.0, TDB2 databases, `JAVA_OPTIONS: "-Xmx512m -Xms256m"`, no CPU limit |
| `tests/toy_service.py` `ToyService(store, event_bus=, toolkit=)` | the toy app on any store; `kit.relay` (`run_once`, `paused`), `kit.hub` (`followers`) |
| `rdf_persistence/testkit/streams.py` `open_event_stream` | reads an event stream in-process, returns after `events` events or `timeout` |
| `tests/unit/events/test_relay_adversarial.py` `DownBus` | a bus over `InMemoryEventBus` whose publish raises |
| `tests/integration/store/test_listing_queries_fuseki.py` | #963's baseline (TC-13): 1,000 IRIs, pages of 50, Fuseki, per-page time printed |
| `archive/2026-12-09-robustness-at-run-time/evidence/measurements.md` | #1052's baseline, on the fake store |
| Makefile `test-perf` | runs all of `tests/perf` and captures printed rows, so the profile runs each file alone with `-s` |

## Goals and non-goals

Goals: one figure per suspect and size, taken by D-2 and D-3; the finding rule and ranking of D-5;
`evidence/profile.md` (D-6); issue drafts the owner approves. Non-goals: the proposal's no-gos;
any fix; any new budget (DEC-13); a re-baseline of #971 (DEC-14); cold-start figures (RISK-5).

## Decisions

<a id="d-1"></a>**D-1: four new perf files, printing.** `tests/perf/store/test_profile_write.py`,
`test_profile_listing.py`, `test_profile_referrers.py`, `test_profile_events.py` (all new). Each
test measures one suspect, is parametrised by size with ids `n<size>` (the write adds `fuseki-` or
`fake-`), is marked `slow` and `timeout(600)`, and carries
`pytest.mark.spec(none="performance-assessment D-1")` (the form of `test_write_costs.py`). Each
prints one line per figure:
`<suspect> store=<fuseki|fake> size=<n> runs=<k> median_ms=<m> p95_ms=<p>`. It asserts only that
its operation answered right (status, item count); never a time (DEC-13). It imports `timed` and
`serve` from `test_catalogue_budgets` and `book_of` from `test_write_costs`; those files stay
unchanged. Large data is imported as quads (the `serve` form), never written through the API.
Red-first applies to the correctness assertion: the builder sees it fail on an unfilled tenant,
then pass at the smallest size.

<a id="d-2"></a>**D-2: the measurement rule** (DEC-3, DEC-12).

| Operation | Warm-ups, timed runs | Form taken from |
|---|---|---|
| Pages, referrers page, delete | 3, 20 | `test_catalogue_budgets.py` page and lookup |
| Stream of 1,226, cascade refusal, relay round, resume, fan-out | 1, 5 | the stream test |
| Write of 1, 10, 100 chapters | one 1-chapter write, 5 | `test_write_costs.py` |
| Write of 1,000 chapters | the same warm-up, 1 | `test_write_costs.py` (DD-4) |

A *run* is one `uv run pytest <file> -m perf -s -p no:randomly` in an idle window (DEC-12). Each
file runs three times. A *figure* is the median of the three run medians; its *range* is the
lowest to the highest run median; its p95 is the median of the three run p95s. Before and after
each run the lead records the commit, `nproc`, `/proc/loadavg`, `pgrep -fa 'pytest|vitest|make |docker build'` and
`docker ps --format '{{.Names}}'`; another session's process or container in either check
discards the run. Within a file the tests run in file order (`-p no:randomly`), the same in each
run.

<a id="d-3"></a>**D-3: what is measured.** All on Fuseki through the toy service in-process
(`ToyService(store)`), except where the Store column says otherwise.

| Id | Suspect | Operation timed | Setup | Sizes | Store |
|---|---|---|---|---|---|
| W | #1052 | `POST {tenant}/books` of `book_of(n)` | empty tenant | 1, 10, 100, 1,000 chapters | Fuseki and fake (DEC-2: #1052 asks) |
| W-phase | #1052 | one write under `cProfile` (stdlib), top 25 by cumulative time printed | as W | 100, 1,000 | Fuseki |
| S | #971 | the existing stream test, unchanged | its own | 1,226 | Fuseki |
| H, X | #963 | `GET {tenant}/books?held_by=<shelf>&fields=&limit=50` (H), `not_held_by` (X) | 2N books, a shelf holding N of them | N = 1,000, 10,000, 100,000 | Fuseki |
| D | #252 b | `DELETE` of one unreferenced book, a new book each run; also the time inside `kit.collaboration`, by a timing wrapper set on the kit instance (`validate_spy` form) | N books | 1,000, 10,000, 100,000 (DEC-11) | Fuseki |
| C | #252 c | `DELETE` of a shelf with `cascade=members`, refused by `InUse`; nothing is deleted, so each run repeats on the same data | a shelf of M authors, each referred to by one book | 10, 100, 499 (DEC-11) | Fuseki |
| R | #252 d | the first page of `…/referrers` of one author | N books written by it | 1,000, 10,000, 100,000 (DEC-11) | Fuseki |
| E1 | #125 h1 | `kit.relay.run_once()` | N commits made under `kit.relay.paused()`, a bus whose publish always raises (`DownBus` form), so all stay pending | 10, 100, 1,000 (DEC-11) | Fuseki |
| E2 | #125 h2 | a stream with `Last-Event-ID` of the first of N relayed activities, until N−1 events arrive (`open_event_stream`, `timeout=600`) | N commits, no bus, one `run_once()` | 10, 100, 1,000 (DEC-11) | Fuseki |
| E3 | #125 h3 | from a `POST` of `book_of(1)` to the event reaching the last of N open streams | N streams on one tenant; the `POST` once `kit.hub.followers(tenant)` is N and 1 s (`access_ttl_seconds`) after the last opened, so each stream re-reads its access | 10, 100, 1,000 (DEC-11) | Fuseki |
| E4, E5 | #125 h4, h5 | read in code, then one probe each (DEC-7): with a down bus, does a commit reach an open stream? On the app's shutdown, does an open stream end? | a throwaway `temp/test_event_probes.py`, not committed | one | fake |

Every test sets `relay_interval_seconds=3600`, so no timed round runs on the timer; a commit still
wakes the relay (RISK-7). E1's warm-up is one `run_once()` after the pause ends, which also waits
out the round the pause's wakes start. E3's streams use `timeout=600`, so none returns empty first.

<a id="d-4"></a>**D-4: which budget applies to which figure.**

| Budget | Applies to | Because |
|---|---|---|
| `STREAM_MEDIAN_MS` 1,045 | S | its own test |
| `PAGE_MEDIAN_MS` 300, a summary page of 100 | H, X (pages of 50 summaries) | a page of 50 holds fewer items, so one over 300 ms is past the budget a page of 100 is held to |
| none | W, D, C, R, E1 to E3 | the growth rule of D-5 only |

The SHACL and lock rules of `test_write_costs.py` are not measured again (no-go).

<a id="d-5"></a>**D-5: finding rule and ranking** (DEC-4; Q-6 took option a).

| A row is | When |
|---|---|
| a finding, failed | at some size the timed operation errors, is refused when the setup meant it to pass, or passes 600 s |
| a finding, over budget | the lowest of its three run medians is over its D-4 budget |
| a finding, superlinear | for two neighbouring sizes a < b, the lowest run median at b divided by the highest at a is over b/a |
| a note | over budget in one or two runs only; a figure on the fake store alone (DEC-2); a size whose setup failed; E4 or E5 when the probe holds |

*Growth* g between a and b = (figure at b / figure at a) / (b / a); over 1 is superlinear.
*Time lost* at the largest size L measured: the figure minus the budget where one applies, else
the figure at L minus the figure at the size before it times its size ratio (the time above
linear growth). Rank: failed findings first, then by time lost, largest first; two findings
whose time-lost ranges overlap are ordered by their largest g; if those overlap too they share a
rank. E4 or E5 when its probe fails is listed below the ranked rows, unranked (no figure).

Worked example, on real figures (measurements.md, fake store): at 100 chapters 1,385 ms, at 1,000
117,268 ms; g = (117,268 / 1,385) / 10 = 8.5; time lost = 117,268 − 13,850 = 103,418 ms. On the
fake store alone it would be a note (DEC-2); taken on Fuseki it is a finding of rank by that time.
Second example, #971's issue runs: 1,346 and 1,224 ms against 1,045; if a third idle run is also
over, the stream is a finding with time lost = figure − 1,045.

<a id="d-6"></a>**D-6: `evidence/profile.md`** holds, in order: *Method* (points to D-2, D-3; the
commit), *Machine* (one row per idle window: date, commit, cores, load before and after, checks
clean, Fuseki heap 512 MB), *Figures* (one table per D-3 id: size, store, three run medians,
figure, range, p95), *W-phase* (the functions whose cumulative time grows over 10 times between
100 and 1,000 chapters: they hold the growth), *Notes*, *Ranked findings* (rank, suspect, size
where it hurts, figure, g, time lost, likely cause, whether `split-the-themes`' tasks.md moves the
module), *Issue drafts* (per finding: a comment for its open issue, or a new issue's title and
body, each with the figure and the method row).

<a id="d-7"></a>**D-7: #971's bisect**, only if S is a finding. In the lead's own worktree:
good = the oldest commit of `git log -S "STREAM_MEDIAN_MS = 1045" --format=%H --
tests/perf/store/test_catalogue_budgets.py`, bad = the measured commit; `git bisect run sh -c
'uv run pytest "tests/perf/store/test_catalogue_budgets.py::test_the_stream_of_all_1226_has_a_median_within_the_budget"
-m perf -p no:randomly; c=$?; [ $c -le 1 ] && exit $c || exit 125'` (a step that cannot run is
skipped). The first bad commit and its parent then run three times each; their run medians go to
#971's draft. Ranges that overlap are reported as "no single commit".

## Anti-patterns

| Do not | Do instead | Because |
|---|---|---|
| Time a run under `cProfile` or report its times as figures | Profile in W-phase only; figures come from unprofiled runs | The profiler slows Python code, not Fuseki, and so moves the shares it reports |
| Run the profile through `make test-perf` | One file per run, `-s`, three runs (D-2) | `test-perf` captures the printed rows and runs every perf test together |
| Rank a figure taken on the fake store alone | Take it on Fuseki; the fake only explains a gap (DEC-2) | The fake parses every request in-process |
| Edit a budget constant or `test_catalogue_budgets.py` | Leave both; #971 gets the figure (DEC-14) | No budget is raised here (no-go) |
| Write the large sizes through the API | Import quads in the `serve` form | 100,000 `POST`s would take hours and time the write, not the read |
| Run the large sizes as a builder | Run only the smallest node ids (tasks.md) | The machine is shared; only the lead's idle runs count |
| Fix a cost seen while measuring | Write it into its issue draft (DEC-5) | Fixes are outside this change |

## Invariants

None: this change writes no production data and edits no production code; its runs write only to
the Fuseki databases they create and drop. The one fact it must keep, the budget constants, is a
file property checked by task 1.11's diff.

## Error matrix

| Failure | Detected by | Handling |
|---|---|---|
| Another session runs during a run | the D-2 checks before and after | the run is discarded and repeated in a later window |
| A job starts and ends inside a run | not by the checks; only by a wider range | accepted: D-5 judges on the range ends, so a slowed run can hide a finding, never make one from a single run |
| A size's setup fails (quad import, Fuseki heap) | an error before the timed part | a note "not measured at <size>: <error>"; ranking uses the largest size measured |
| The timed operation fails or passes 600 s | the test fails in its timed part | a failed finding at that size, with the error and the 512 MB heap named |
| Fuseki dies mid-file (out of memory) | connection errors in the following tests | the run is discarded and repeated once; failing again, as the row above at the size it died |
| Three run medians spread wide | ranges in D-5 | the rule uses the range ends; overlapping findings share a rank |
| S is within budget idle | all three run medians ≤ 1,045 ms | a note; #971's draft says its acceptance is met; closing it is the owner's |
| The toy service lacks a setup D-3 needs (a refusing class, a route) | the builder cannot build it from the cited tests | the task stops and goes back to the planner |
| A bisect step cannot run (old dependencies) | exit code over 1 | skipped (125); a skipped range is reported as a range |
| E4 or E5 probe hangs | `open_event_stream`'s 3 s timeout | recorded as the probe failing |

## Risks

- **RISK-1, no idle window** (likely, high). The shared machine rarely holds still, and every
  figure needs one (DEC-12). The lead asks the coordinating session for windows, as for the
  reindex slot, one file per window; a stall goes to the owner.
- **RISK-2, in-process figures** (certain, low). Client and app share one process and event
  loop, Fuseki shares the host; no network is timed. Accepted: every suspect pays the same, so
  the ranking holds; absolute times are not production latencies, and the drafts say so.
- **RISK-3, the test heap** (possible, medium). Fuseki runs with 512 MB in the test compose file;
  100,000 members may fail where a larger heap would not. The row names the heap; the compose file
  is testkit code and is not changed (Q-7).
- **RISK-4, run time** (likely, medium). Three runs of four files with 100,000-member data, 1,000
  chapters on two stores and 1,000 streams. Assumed: several hours in all; one file per window.
- **RISK-5, warm only** (certain, low). Warm-ups exclude TDB2's cold reads; a cold-start cost is
  not in the profile. Each run starts its own Fuseki, so a file's first size meets the coldest
  JVM; that inflates the smaller size of a pair and so can hide a superlinear growth, never invent
  one. Accepted (the proposal asks for load, not start-up).
- **RISK-6, kept runs lengthen `make test-perf`** (certain, medium). DEC-13 keeps them; the owner
  may overrule it and drop the files after the figures are taken.
- **RISK-7, the relay a commit wakes** (certain, low). In W, D and E3 each commit wakes a relay
  round in the same event loop, which may overlap the next timed request. Accepted: in one process
  that round is part of a write's cost, and `measurements.md` included it too.

## Open questions

- **Q-7: the Fuseki heap.** (a) Measure at the test compose's 512 MB and name it; (b) raise it for
  the profile. Recommended (a): no testkit change, and a failure at 512 MB is itself a figure.

## Test strategy

Succeeds: every D-3 row has a figure or a note at each size, three clean runs each, the ranked
list and drafts in `evidence/profile.md`, no budget constant changed. Fails: a figure from a
discarded or profiled run; a fake-only finding; any production file in the diff. No test is moved
or rewritten; the new files run only in `make test-perf` and by hand (D-2).
