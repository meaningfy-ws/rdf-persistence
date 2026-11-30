# Clarity gate of replace-keeps-its-class

PLAN = `design.md` + `tasks.md`, with the spec delta `specs/rp-service-api/spec.md`.

- run 1 (planner, inline: TINY appetite; full 13-item checklist), 2026-11-30, 8.98/10, pass under
  R-0005 (≥ 8.8 accepted; not re-run to reach 9)
  Rubric: actionability 9.5 (D-2 gives the method body; D-1 the rule and its refusal; D-3 the
  class and slot; every task names files, tests, acceptance and the confirm-or-refute branch);
  specificity 9 (every refusal names its status and message; T1 rows state today's result);
  consistency 9 (DEC-1 to DEC-4 written once in `design.md#decisions` with options, as the owner's
  brief asks; the EPIC lists them by id); structure 8 (tables for anti-patterns, errors, tests;
  `design.md` is about 13 KB, three times the TINY budget of 4 096 bytes, carried by four DECs with
  their options and a 14-row error matrix); disambiguation 9 (the body's `type` cases are
  exclusive and complete: none, the stored class, an ancestor or sibling, a descendant, unrelated;
  routes with and without descendants); reference clarity 9 (line-anchored facts at `6d5187e5`;
  every task cites `design.md#d-n`).
  Minimums for TINY met: 4 anti-pattern rows (2), 14 error rows (2), 1 worked example (1).
  Attack (planner, inline): a class changed between the pre-read and the replace (→ error row,
  `Conflict`); a batch `PUT` of a missing aggregate (→ error row, the operation's index); a
  JSON-LD body without `@type` (→ error row); stage 2 merging with other names (→ RISK-1, task
  1.0); the toy class tripping a generator check or a count (→ RISK-2, fallback DEC-4 c); T1 with
  no way to store a subclass at the parent's IRI (→ T1 names `mint_aggregate`, `expand`,
  `add_graph`); a test that passes today (→ the confirm-or-refute branch of task 1.1).
  Known gaps, not re-gated (R-0005): the byte budget; every DEC and RISK is `proposed`, the owner
  confirms them in tasks.md 0.1 and 0.2.

Accepted gaps (`DEC-` ids): none. Scenario sign-off: pending (tasks.md 0.2).
