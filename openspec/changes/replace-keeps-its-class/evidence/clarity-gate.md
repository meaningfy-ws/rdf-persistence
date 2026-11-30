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

- run 2 (planner, inline; full 13-item checklist, the one re-run R-0005 allows), 2026-11-30,
  8.85/10, pass under R-0005 (≥ 8.8 accepted). Scope: the PLAN as re-shaped after the owner's
  DEC-1 (TINY → SMALL, two stages), not only run 1's gaps.
  Rubric: actionability 9 (D-1 to D-8 each name the symbol and its change: D-3 the slot and the
  query, D-4 the `_settled` rule, D-5 the method body, D-2 where the root comes from; every task
  names files, tests, acceptance); specificity 9 (every refusal names its status; every T row
  states today's result); consistency 9 (DEC-1 to DEC-6 written once in `design.md#decisions`,
  listed by id in the EPIC); structure 8 (tables for anti-patterns, errors, tests; `design.md` is
  about 16 KB, twice the SMALL budget of 8 192 bytes, carried by six DECs with their options and a
  15-row error matrix); disambiguation 9 (`served_class` = the route, `stored_class` = the
  rendering; create accepts the family, replace only the stored class; routes with and without
  descendants); reference clarity 9 (line-anchored facts at `6d5187e5`; every task cites
  `design.md#d-n`).
  Minimums for SMALL met: 5 anti-pattern rows (3), 15 error rows (3), 1 worked example (1).
  Attack (planner, inline): stage 1's PR would carry the red create and replace rows (→ strict
  `xfail` until stage 2, task 1.1); T8 testing a method stage 1 has not written (→ moved to 2.2);
  the listing query on real stores (→ RISK-3, T5, `make test-containers`); a created subclass
  under a `{type}` IRI template (→ DEC-6); a JSON-LD create framed by the route class (→ D-4, T9);
  `served_class` raising for a non-served subclass member (→ D-1, T3, RISK-4).
  Known gaps, not re-gated (R-0005): the byte budget; DEC-5, DEC-6 and every RISK are `proposed`
  (tasks.md 0.1b, 0.2).

Accepted gaps (`DEC-` ids): none. Decided by the owner, 2026-11-30: DEC-1 (changed), DEC-2,
DEC-3, DEC-4. Scenario sign-off: pending (tasks.md 0.2).
