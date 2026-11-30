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

- run 3 (planner, inline; full 13-item checklist), 2026-11-30, 8.93/10, pass under R-0005
  (≥ 8.8 accepted). Run at the coordinator's word after the owner's second re-shape (DEC-5 changed:
  SMALL → MEDIUM, a third stage): the scope changed materially, so the PLAN was scored whole.
  Rubric: actionability 9 (D-7 the slot rule and filter semantics, D-8 the `anyOf` composition and
  where it applies, D-9 the generator class, template line and clash rule; every task names files,
  tests, acceptance and its generated inputs); specificity 9 (every query parameter's behaviour on
  a slot only some members carry is stated; T rows state today's result); consistency 9 (DEC-1 to
  DEC-10 once, as one table in `design.md#decisions`; the EPIC lists them by id); structure 8.5
  (tables for decisions, anti-patterns, errors, tests; `design.md` is about 18.6 KB against the
  MEDIUM budget of 12 288 bytes); disambiguation 9 (equality, contains, absent and sort on a slot
  a class lacks are exclusive and complete; slots agree or not; routes and modules with or without
  descendants; create accepts the family, replace only the stored class); reference clarity 9
  (line-anchored facts at `6d5187e5`; every task cites `design.md#d-n`).
  Minimums for MEDIUM met: 7 anti-pattern rows (4), 16 error rows (4), 2 worked examples (2).
  Attack (planner, inline): "OpenAPI alternatives need a generator change" (→ P-7: the document is
  composed at run time; the generator change is the TypeScript only); `oneOf` refusing valid bodies
  (→ DEC-8); two descendants inducing one slot differently (→ DEC-7, T10's test-local view); a
  consumer's own `<X>Family` (→ D-9 refusal, RISK-6); the contract test on `anyOf` (→ RISK-5, task
  3.3); generator edits in a shared worktree (→ tasks.md *Generated inputs*, task 3.4).
  Known gaps, not re-gated (R-0005): the byte budget; DEC-7 to DEC-10 and every RISK are
  `proposed` (tasks.md 0.1c, 0.2).

Accepted gaps: the `design.md` byte budget (about 18.6 KB against 12 288), accepted by the owner
on 2026-11-30; no re-run. Decided by the owner, 2026-11-30: DEC-1 (changed), DEC-2 to DEC-4, DEC-5
(changed), DEC-6, and DEC-7 to DEC-10 as recommended. Scenario and risk sign-off: pending (tasks.md
0.2).
