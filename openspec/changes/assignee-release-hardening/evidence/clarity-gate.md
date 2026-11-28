# Clarity gate of assignee-release-hardening

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/assignee_release_hardening.feature`.

- run 0 (planner self-check), 2026-11-28, 8.9/10. Not a gate run; a fresh reviewer gates next.
  Rubric: actionability 9 (every D-n names files, calls and order); specificity 9 (the caught
  exceptions, the span name and status, the start-up condition are explicit); consistency 9 (DEC
  in the EPIC, D in the PLAN, each said once); structure 9 (tables for D-4, D-9, the error
  matrix, the tests); disambiguation 8.5 (tenant states, paths and refusals are enumerated; the
  exact test-file name for T14 is left to the builder as "the listing test file holding
  `BadQuery` cases"); reference clarity 9 (line-anchored code facts, `design.md#d-n` per task).
  Known gaps: `design.md` is above the MEDIUM byte budget (12 288); the scenario "a role dropped by
  a migration" is proven by two unit tests jointly, not one end-to-end start-up.

Accepted gaps (`DEC-` ids): none.
