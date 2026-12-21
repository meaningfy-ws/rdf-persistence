> Derives from: EPIC `performance-assessment` (proposal.md), DEC-1 to DEC-14; issues #1052, #971, #963, #252, #125. Decisions: D-1 to D-7 ([design.md#decisions](design.md#decisions)). Owner question: Q-7 ([design.md#open-questions](design.md#open-questions)).

Appetite SMALL: one stage, review set and checker per `epic-delivery` for SMALL.

Every builder task: the correctness assertion first (status, item count), seen red before its setup
is complete, then green at the smallest size only; narrow checks `uv run pytest <node ids named in
the task> -s` and `make lint`; task gate `make lint check-quality`, once, in the background
(P-0049). Builders never commit, never run by hand `make test-fast`, `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop a process
by its PID only, never `pkill -f` or any kill by pattern. No task edits a file listed under
`inputs` of an `rp-manifest.json`. Builders never run a size above the smallest (for the phase profile of task 1.1 the smallest is `[n100]`), never
`make test-perf` (D-1, D-2). Commit body `Refs: performance-assessment <task> <D-n>`.

**Tests moved or rewritten.** None. The four new files run in `make test-perf` and by hand (D-2).
**Keep in every task:** no file under `rdf_persistence/` or `rdf_persistence_generation/` changes;
`test_catalogue_budgets.py`, `test_write_costs.py` and `catalogue_fixture.py` are unchanged.

## 1. Stage 1: the profile and the ranked list

**Stage start (lead).** Branch `feat/performance-assessment` from `develop`. Re-read each anchor
of the anchors table ([design.md#context](design.md#context)) on that commit;
an anchor whose claim no longer holds goes back to the planner. No production symbol is edited,
so no GitNexus `impact` is run.

- [x] 1.1 **Write path, #1052** (builder) · D-1 · D-3 rows W, W-phase · DEC-2 · small 90
  - Files: new `tests/perf/store/test_profile_write.py`.
  - Steps: `test_a_book_write[<store>-n<size>]` over Fuseki (unique prefix, databases dropped) and
    the fake store, sizes 1, 10, 100, 1,000, runs per D-2, asserts 201;
    `test_where_a_book_write_spends_its_time[n100|n1000]` on Fuseki, one write under `cProfile`
    after the warm-up, the top 25 by cumulative time printed (`pstats`).
  - Done when: `[fuseki-n1]`, `[fake-n1]` and `[n100]` are green and print D-1's line; `make lint check-quality`.

- [x] 1.2 **Held and excluded listing, #963** (builder) · D-1 · D-3 rows H, X · D-4 · DEC-6 · small 80
  - Files: new `tests/perf/store/test_profile_listing.py`.
  - Steps: a tenant through the API, 2N books imported as quads (`entries` with a count, `dataset`),
    one shelf holding the first N added to the same dataset (the builder reads `Shelf`'s
    `has_part` in the toy schema and the `held_by` form in `tests/unit/api/test_listing_membership.py`);
    `test_a_held_page[n<N>]` and `test_an_excluded_page[n<N>]`, asserting 50 items and total N.
  - Done when: both `[n1000]` green and printing; `make lint check-quality`.

- [x] 1.3 **Delete and referrers page, #252 b and d** (builder) · D-1 · D-3 rows D, R · DEC-8 · DEC-11 · small 90
  - Files: new `tests/perf/store/test_profile_referrers.py`.
  - Steps: `test_a_delete[n<N>]`: N books imported, the first 23 of them (none on a shelf, none referenced) deleted one each (3 warm-ups, 20 runs),
    the time inside `kit.collaboration` summed by a wrapper set with `monkeypatch` on the kit
    instance and printed as `collaboration_ms`; asserts each answer is a success.
    `test_a_referrers_page[n<N>]`: one author, N books with `written_by` it, the first page of the
    author's `…/referrers` route (`aggregate_routes.py`); asserts the page is full.
  - Done when: both `[n1000]` green and printing; `make lint check-quality`.

- [x] 1.4 **Refused cascade, #252 c** (builder; after 1.3) · D-1 · D-3 row C · DEC-8 · DEC-11 · small 50
  - Files: `tests/perf/store/test_profile_referrers.py`.
  - Steps: `test_a_refused_cascade[n<M>]`, M = 10, 100, 499: a shelf of M authors, each referred to
    by one book, set up as the refused cascades of `tests/integration/store/test_collaboration.py`
    and `reference_collections.py`'s `delete_cascade` docstring describe; `DELETE` with
    `cascade=members`; asserts the `InUse` refusal and that the shelf is still stored.
  - Done when: `[n10]` green and printing; `make lint check-quality`.

- [x] 1.5 **Relay backlog and resume, #125 h1 and h2** (builder) · D-1 · D-3 rows E1, E2 · DEC-7 · DEC-11 · small 90
  - Files: new `tests/perf/store/test_profile_events.py`.
  - Steps: `test_a_relay_round_behind_a_down_bus[n<N>]`: a local bus in the `DownBus` form, N
    commits of `book_of(1)` under `kit.relay.paused()`, then one `run_once()` as the warm-up and
    `run_once()` timed (D-3); asserts the N stay pending (`pending_activities()` of the session or outbox returns N). `test_a_resume[n<N>]`: no bus, N commits, one `run_once()`, a stream with
    `Last-Event-ID` of the first (as `tests/unit/api/test_events_route.py` resumes); asserts N−1
    events.
  - Done when: both `[n10]` green and printing; `make lint check-quality`.

- [x] 1.6 **Open streams, #125 h3** (builder; after 1.5) · D-1 · D-3 row E3 · DEC-7 · DEC-11 · small 50
  - Files: `tests/perf/store/test_profile_events.py`.
  - Steps: `test_a_commit_reaches_n_open_streams[n<N>]`: N `open_event_stream` tasks with
    `events=1` and `timeout=600`, wait until `kit.hub.followers(tenant)` is N, wait 1 s more, then one `POST`; time
    until every task returns; asserts each holds the event.
  - Done when: `[n10]` green and printing; `make lint check-quality`.

- [x] 1.7 **Probes h4 and h5** (lead) · D-3 rows E4, E5 · DEC-7
  - Steps: read `relay.py` `_drain` (offer after publish) and the hub's shutdown path; write
    `temp/test_event_probes.py` (not committed), run it once with `uv run pytest temp/test_event_probes.py -s`.
  - Done when: `evidence/profile.md` *Notes* holds each probe's outcome (holds or fails) and the code read.

- [x] 1.8 **Idle runs (loaded-machine figures by owner decision 2026-12-21)** (lead; after 1.1 to 1.6) · D-2 · D-6 · DEC-3 · DEC-12
  - Steps: per window, one file three times by D-2, and the stream test S three times
    (`uv run pytest "tests/perf/store/test_catalogue_budgets.py::test_the_stream_of_all_1226_has_a_median_within_the_budget" -m perf -s -p no:randomly`);
    a discarded run is repeated (error matrix).
  - Done when: `evidence/profile.md` holds *Method*, *Machine*, *Figures* and *W-phase*, every D-3
    row with three clean runs or a note per size.

- [x] 1.9 **#971 bisect** (lead; only if S is a finding by D-5) · D-7 · DEC-14
  - Done when: the first bad commit and its parent's run medians, or "no single commit", are in
    #971's draft in `evidence/profile.md`.

- [ ] 1.10 **Ranked list and issue drafts** (lead) · D-5 · D-6 · DEC-4 · DEC-5
  - Steps: apply D-5 to the figures; check `openspec/changes/split-the-themes/tasks.md` for each
    finding's module; write the drafts. The owner approves, then the lead opens each new issue and
    posts each comment, and adds the links to `evidence/profile.md`.
  - Done when: *Ranked findings* and *Issue drafts* complete; the owner's approval and the issue links recorded.

- [ ] 1.11 **Close** (lead) · DEC-13 · DEC-14
  - Steps: `git diff develop --stat` lists only the four new files and this change's folder;
    `git diff develop -- tests/perf/store/test_catalogue_budgets.py tests/perf/test_write_costs.py`
    is empty; `make lint check-quality`, `make check-all`; `openspec validate performance-assessment --strict`;
    review set and checker; PR into `develop`.
  - Done when: the PR is open with every check green.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.5 (parallel) · [x] 1.4 · [x] 1.6 · [x] 1.7 · [x] 1.8 · [x] 1.9 · [ ] 1.10 (drafts written; owner approval pending) · [ ] 1.11

## Verification

`openspec validate performance-assessment --strict`; the clarity gate on this PLAN; at delivery,
`evidence/profile.md` complete by D-6 and task 1.11's diff checks.
