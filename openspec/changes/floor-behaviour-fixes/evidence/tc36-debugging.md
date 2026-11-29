# TC-36 (#271): the investigation

By `superpowers:systematic-debugging`, as `design.md` "#271, the investigation (task 2.6)" plans
it. Lead: the epic session of 2026-11-29.

## Step 1: each stream named

Commit `fefa52c9`: the resume test
(`test_a_reader_whose_queue_filled_resumes_and_gets_every_missed_activity_once`) fails per stream
(`listener`, `bob`, `again`) with what it got against what it expected, and a trace of
`hub.followers(tenant)` and `hub.backlog(tenant)` at ten steps. The test builds its own service
with a queue of two (D-6), so it writes no private hub state.

## Step 2: the bounded loop

- Code: `fefa52c9`, in a worktree of its own (`.worktrees/floor-behaviour-fixes-tc36`, detached),
  so no builder's edit in progress could reach it.
- Command, per run: `uv run pytest tests/unit/api/test_events_route.py -n 8 -p no:cacheprovider`
  (xdist on, `pytest-randomly` on: random order each run). The loop script stops at 200 runs,
  7200 s or 3 failing runs.
- Load: `make test-unit` in the same worktree, restarted whenever it ended. Its first run waited in
  the shared test queue behind stage 1's `make check-all` until 11:14:51, so runs 1 to about 35
  had that `check-all` and other sessions' lanes as their load (load average 33 to 37 on the
  machine). Then `make test-unit` ran twice back to back, 11:14:51 to 11:23:21 and 11:23:21 to
  11:53:00, both exit 0.
- Result: **200 runs, 0 failures, 2871 s** (about 11:05 to 11:53). Rate: 0 of 200.

Not reproduced by the cap. Step 3b follows.

## Step 3b: one deterministic test per testable hypothesis

Tests in `tests/unit/api/test_events_route.py`, beside TC-36. Each forces its state, no sleep. Run:
`uv run pytest tests/unit/api/test_events_route.py -rA --tb=short`: 24 passed in 34 s (one run, each
new test passed at its first run; none failed first). No product code was changed.

| Hypothesis | Test | Result | What it shows |
|---|---|---|---|
| H1 | `test_a_follower_kept_subscribed_does_not_take_a_new_streams_event` | passed | With a second follower kept subscribed, waiting for two followers (`listening(..., 2)`) before offering `a1` gives `bob` the `a1`. The wait for one follower is the weak one (it passes on the stayer); a wait for the right count is sound. It does not show the old wait failing: that needs a stream leaving, which is not forced here. |
| H2 | none (not deterministic: a starved loop) | evidence only | Step 2: 200 runs, 0 failures. |
| H3 | `test_a_resume_after_the_first_commit_returns_the_later_ones_in_order` | passed | After four relayed commits, `relayed_since(a1, week, now)` returns exactly the three missed activities, in the order the listener heard them (the relay's order). The same-instant ordering by IRI did not break it here. |
| H4 | `test_a_stream_whose_queue_filled_is_ended_and_a_resume_returns_each_missed_activity_once` | passed | A listener on a queue of two, three offers in a row: the stream ends with no event (the full queue is dropped, D-14); a resume from `a1` returns each of the three missed activities once, in order. |

No hypothesis is confirmed: #271 stays "not reproduced", with these probes as the evidence.

## Outcome

(filled in at acceptance)
