# Clarity gate: testkit-store-hook

- run 1, 2026-11-28, 9/10, pass (planner's self-score in subagent mode; the lead re-runs it after
  the developer answers Q-1 and Q-2). Known gaps: DEC-1 and DEC-7 are provisional; the toy
  service's read-then-replace path for task 1.3 is named, not yet tried; the `.feature` scenario
  text lives in the spec delta until task 1.3 writes it into `tests/feature/testkit_faults.feature`.
- 2026-11-28: the developer answered Q-1 to Q-3 (`inputs/qa.md`); DEC-1 and DEC-7 are no longer
  provisional, DEC-8 updated. Not re-scored here: a fresh reviewer gates next.
- Scenario sign-off: the developer signed off the scenarios of `specs/rp-testkit/spec.md` on
  2026-11-28.
- run 1, 2026-11-28, 8.3/10, fail (fresh reviewer). Gaps: (1) PD-3 set the flag in the caller's
  context, so a callback fired inside `MessageBus.handle` inherited the bus's `_run`/`_depth` and
  joined the caller's run (its observers' sends queued after the write under test); (2) task 1.2
  read before arming, which fires the hook on `transition`'s own read, against the spec scenario
  and the worked example; (3) task 1.3 mixed a session read with the HTTP toy service, named no
  spec scenario, and claimed every scenario of the file runs twenty times (only the fault one
  does); (4) an IRI `term` refuses (`SparqlError`) and a callback under an open `hold` were
  missing from the error matrix; (5) tasks lacked `design.md#` anchors. All fixed in the PLAN
  (PD-3 now runs the callback as a task in a fresh context; tasks 1.1 to 1.4 revised).
- run 2, 2026-11-28, 9.1/10, pass (fresh reviewer). Run 1's gaps checked closed; DEC-3's text
  matches `Session.get_graph` (`session.py` lines 160, 676, 785), and `loaded_graph`'s read of a
  loaded graph cannot collide with it. Left: none blocking.
