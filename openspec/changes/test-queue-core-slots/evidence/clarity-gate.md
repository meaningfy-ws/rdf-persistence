# Clarity gate: test-queue-core-slots

- EPIC readiness check (lightweight), 2026-11-29, planner: pass (appetite MEDIUM, no-gos, DEC-1
  to DEC-9, OPEN-1 to OPEN-5 each with a default).
- Self-attack, 2026-11-29, planner (no fresh reviewer: the planner ran as a subagent). Four
  counterexamples, all folded in: (1) the spec let an elastic run start whenever it held "every
  slot no other run holds", which is always true, so it never waited; now "4 slots and their
  memory, or no other run holds a slot", as PD-4; (2) a folder waiter read an empty record while
  the folder holder waited for slots; PD-2 now writes the folder and gate records at once; (3) the
  `TEST_QUEUE_MB` usage line said "positive" for a value that may be 0; (4) the brief's two-way
  claims checked against the code (`inputs/qa.md`): slots alone would let two runs of one worktree
  overlap (DEC-5 added), `flock` promises no FIFO (DEC-2, RISK-2).
- run 1, 2026-11-29, 9.1/10, pass (planner's own score, not yet a fresh reviewer's).
  Actionability 9.5, specificity 9.5, consistency 9, structure 9, disambiguation 8.5, reference
  clarity 9. Minimums for MEDIUM met: 6 anti-pattern rows, 9 error-matrix rows, 3 worked examples.

Gaps that keep the score from higher, for the fresh reviewer the lead dispatches before delivery
(P-0006):

1. TC-10 is a manual check not written as a `@manual` Gherkin feature (checklist item 10).
2. RISK-3 (memory overestimated in the seconds before a lane's workers allocate) is accepted, not
   measured; a reviewer may want a number.
3. The PLAN was not attacked by a second agent; the planner's own score is the house's "planner's
   score", not "gated" (`openspec/changes/README.md`).
4. OPEN-1 to OPEN-5 await the developer; a different answer to OPEN-1 or OPEN-4 changes PD-4,
   PD-8 and the spec's 15-worker scenario.

Scenario sign-off: pending (the developer).
