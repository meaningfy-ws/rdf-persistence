# Clarity gate

Pass line of this PLAN: 8.7, the owner's words of 2026-12-26, "8.7 plan is okay" (the gate's own bar is
9, R-0005's is 8.8). Runs by the named agent `gate-runner`, an independent reader each time, at most
three. The scenarios get no sign-off (R-0033).

run 1, 2026-12-26, 8.4/10, fail

Run 1 listed 17 gaps, two blocking: the subscription's types were not defined, and the test of task
2.7 named the wrong fields. All 17 were revised in `design.md`, `tasks.md` and the spec delta before
run 2.

Run 2 meets the owner's line of 8.7, not the 9 of `AGENTS.md`, against which its reader wrote "fail".
That reader met the 8.7 line in `decisions-log.md` while reading and said so in the report. It listed
12 gaps. The runs stopped there, as the owner's line says.

Fixed after run 2, and **not scored again**:

- Blocking: MCP's page would have begun to filter by `held_by` (D-5 and task 1.6 now keep MCP as it
  is); a language string could not be asked for as absent (D-4, tasks 1.7 and 1.8).
- Not blocking, all ten: the fields of an interface, the type a mutation returns, the claimed names,
  the signatures of the shared calls, the move in INV-1, the setting's description, when
  `Subscription` exists, the clock of task 3.5, the tutorial's path, three sentences.
- By the lead's decision, no gap of run 2: D-20 re-planned from an exception to parity with REST, with
  task 1.9b and five rows of the parity table (`decisions-log.md` names every part changed).

Accepted at 8.7 on 2026-12-26 by the owner: "8.7 plan is okay". The acceptance rests on run 2, whose
reader had seen the 8.7 line, and on the changes above, which no reader has scored.

run 2, 2026-12-26, 8.7/10, pass
