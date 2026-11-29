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
| H1 | `test_a_follower_kept_subscribed_does_not_take_a_new_streams_event` | **failed with the one-follower wait (3 of 3 runs), passes with the exact wait** | A second follower kept subscribed, `bob` opened, then `listening(hub, tenant)` (the TC-36 wait) and `a1` offered: `bob` gets 0 of 1 events (the wait passed on the stayer, `a1` went to the stayer only). With `following(hub, tenant, 2)` (exactly two) the test passes. **H1 confirmed**: the one-follower wait passes on a follower that is not `bob`. |
| H2 | none (not deterministic: a starved loop) | evidence only | Step 2: 200 runs, 0 failures. |
| H3 | `test_a_resume_after_the_first_commit_returns_the_later_ones_in_order` | passed | After four relayed commits, `relayed_since(a1, week, now)` returns exactly the three missed activities, in the order the listener heard them (the relay's order). The same-instant ordering by IRI did not break it here. |
| H4 | `test_a_stream_whose_queue_filled_is_ended_and_a_resume_returns_each_missed_activity_once` | passed | A listener on a queue of two, three offers in a row: the stream ends with no event (the full queue is dropped, D-14); a resume from `a1` returns each of the three missed activities once, in order. |

H1 is confirmed by its probe (G1 of the full review); H2 to H4 are not. Fix, step 4, in the TC-36
test only: before a stream opens, wait until `followers == 0`, after it opens until `== 1`
(`following`, exact, not `>= n`); the probe waits for exactly two. No product code changed.

## Outcome

- **TC-36 itself not reproduced in 200 runs; H1 confirmed by its probe** (which failed 3 of 3
  before the fix). Fixed in the test (`following` exact waits); product code unchanged (the
  RISK-7 stop rule was not reached). The loop figures below were measured before this fix; the
  lead's re-run loop after it is the acceptance of the fix.
- **Acceptance loop** (step 5, with no failure measured: N = 50): code `bf13a59a` (the 3b tests in
  place), same worktree, command and load as step 2. **50 runs, 0 failures, 385 s**, 12:14:13 to
  12:20:38. The `make test-unit` load (9690 passed, 1 xfailed, 419 s) ran 12:13:40 to 12:20:38,
  so it covered every run.
- **Acceptance loop after the H1 fix** (G1, the full review): code `37d481fa` plus the fix, same
  worktree, command and load. **50 runs, 0 failures, 832 s**, 12:37:46 to 12:51:38. The
  `make test-unit` load (9689 passed, 1 xfailed, 327 s) waited in the queue behind stage 2's own
  `make check-all` unit lane until about 12:46 and then ran to 12:51:38, so every run had a
  test lane beside it, as in step 2.
- Before: 0 failures in 200 runs, and the H1 probe red 3 of 3. After: 0 failures in 50 runs, the
  probe green. The three probes are kept, and TC-36's per-stream messages make any recurrence
  name its stream and trace. #271 is closed with this evidence (D-8).
