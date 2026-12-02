# Design: frame-race-deadline

> Derives from: EPIC `frame-race-deadline` (proposal.md, DEC-1). Issue #703.

## Context

`tests/pyld_race.py` `race(work, threads=8, calls=50)` started the threads at a barrier and joined
each with `timeout=60`, a budget counted from the end of the previous join. pytest's suite timeout
is 120 s (`pytest.ini`, `timeout_method = signal`).

## Decisions

- **PD-1 One deadline.** `race(..., timeout=RACE_TIMEOUT)`: `deadline = monotonic() + timeout`;
  each join waits `max(0, deadline - monotonic())`; a thread alive after it is a `TimeoutError`
  naming every thread's stack (`_stacks`). `RACE_TIMEOUT = 240`, about three times the slowest CI
  run seen (82.9 s).
- **PD-2 The test's timeout.** `@pytest.mark.timeout(RACE_TIMEOUT + 60)` on
  `test_threads_framing_at_once_do_not_break_pyld_s_caches`, so the race reports before pytest
  stops it.

## Test plan

| TC | Scenario | Proof | Tier |
|---|---|---|---|
| TC-1 | a thread alive at the deadline | `test_a_thread_still_running_at_the_deadline_is_reported_with_where_it_waits`: threads blocked on an event, `timeout=0`: one `TimeoutError` each, with the stacks (no wait: the event is set after) | unit (`tests/unit/tooling/`) |
| TC-2 | a race that ends | `test_a_race_that_ends_within_the_deadline_reports_nothing` | unit |
| TC-3 | the frame race on a slow runner | the nightly on the branch passes the frame race (a CI run, reported in the PR) | CI |

## Delivery decisions

- **D-1 Evidence** (lead, 2026-12-02): the investigation runs and their numbers are in #703 and
  proposal.md *Why*; the stack and timing instrumentation became `_stacks` and the junit times.
- **D-2 Review** (one pass L2+L3, TINY; no Critical). Lead-fixed: W1 TC-1 asserts one stack per
  worker (`--- race-` twice), not a substring; W2 TC-1 joins the workers it released; S3 the timeout
  message reads "still running … after the race started". Under the floor: S3's single dump per
  race (one stuck thread is the case seen); S4 TC-2 kept (the helper's one no-failure check, red
  first).

## Risks

- **RISK-1 A real hang is reported later.** 240 s instead of 60 s. Accepted: the nightly is not
  time-critical, and the report now names the lock holder.
