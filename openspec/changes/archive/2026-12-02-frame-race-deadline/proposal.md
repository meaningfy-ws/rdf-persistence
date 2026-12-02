<!-- Parents: issue #703; the race test of #640 (`test_threads_framing_at_once_do_not_break_pyld_s_caches`,
     `tests/pyld_race.py`). Found while cutting 0.25.0 (#677): the nightly failed on it three times. -->

# EPIC: the frame race counts one deadline, not one per thread

## Appetite

**TINY.** The race helper `tests/pyld_race.py` and the one test that uses it. Test tooling only; no
library change.

## Why

`test_threads_framing_at_once_do_not_break_pyld_s_caches` failed on three nightlies with
`TimeoutError('Thread-N (run) did not end within 60 s')` and passes locally in 2 s. The evidence
(#703): the stuck thread's stack waits at `with _PYLD:` in `jsonld.from_rdf`, while the other seven
threads ended, so no thread held the lock forever; the junit times of the test on CI are 47.6 s
(passed), 66.5 s and 82.9 s (failed). Every pyld call runs under one lock (#640), so the race's
400 calls run one at a time, about 20 times slower on a shared runner under coverage than locally.
`race` gives each join 60 s counted from the end of the previous join, so a thread the lock served
last times out once the race takes more than about a minute: a speed, not a hang. Shrinking the work
is no fix: without the lock, 50 calls per thread showed the race in three runs of five and 10 calls
in one of five.

## Solution outline

`race` counts the whole race against one deadline, `RACE_TIMEOUT` (240 s), and a thread still
running at it is reported with every thread's stack, so a real hang names its lock holder. The test
that uses it gets its own pytest timeout above the deadline (the suite's is 120 s).

## Key decisions

- **DEC-1:** fix the helper's deadline, keep the work. Rejected: fewer calls (weaker detection, as
  measured above); marking the test `slow` (it would leave CI, where the race is likeliest);
  retries (a flaky test stays flaky).

## Rabbit-holes

None.

## No-gos

- Any change to `rdf_persistence/persistence/services/jsonld.py` or its lock.
- Retries or a `flaky` marker.

---

## What Changes

- `tests/pyld_race.py`: `RACE_TIMEOUT`, one deadline for the race, the threads' stacks on timeout.
- `tests/unit/api/test_documents_threads.py`: its own pytest timeout.
- `tests/unit/tooling/test_pyld_race.py` (new).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-developer-checks`: "The checks give the same answer on every run" gains the scenario "the
  frame race on a slow runner".

## Impact

- Tests: the race helper and two test files. Code, docs: none.
