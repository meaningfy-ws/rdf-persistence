# Clarity gate of member-reads-for-jobs

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/member_reads_for_jobs.feature`.

- run 1 (planner, full 13-item checklist), 2026-11-29, 9.0/10, pass
  Rubric: actionability 9.5 (D-1 gives the method body; D-3 its four steps; every task names its
  files, tests and acceptance); specificity 9 (every refusal names its exception; the hidden-count
  rule and the Prohibition's graph-IRI target are explicit); consistency 9 (DEC in the EPIC, D in
  the PLAN, each said once; the EPIC points to the error matrix, risks and tests); structure 8.5
  (tables for anti-patterns, errors, tests; `design.md` is 12 090 bytes, above the SMALL budget of
  8 192); disambiguation 9 (refusals of `require_principal` are mutually exclusive: no record /
  not active / nothing visible → `NotFound`, Prohibition / action missing → `Forbidden`, not an IRI
  → `SparqlError`; `prohibit`'s target cases: tenant, aggregate, outside); reference clarity 9
  (line-anchored code facts at `9eed2ea1`, `design.md#d-n` on every task).
  Minimums for SMALL met: 5 anti-pattern rows (3), 15 error rows (3), 2 worked examples (1).
  Attack (planner, inline: SMALL appetite): a principal that is no IRI (→ error row, T1); a grant
  validator refusing `prohibit` (→ error row); the issue's `hidden_count` acceptance contradicting
  `rp-reference-collections` (→ DEC-4, RISK-4, an open-issue todo); an application IRI passed as
  tenant (→ error row, T1); a set-aside tenant (→ error row).
  Known gaps, folded in, not re-gated (R-0005): the byte budget (cutting further would drop the
  error matrix or the tests the gate needs); at the run, every DEC and RISK was `proposed`; the
  owner accepted DEC-1 to DEC-6 on 2026-11-29 (not re-gated).

Accepted gaps (`DEC-` ids): none. Scenario sign-off: done by the owner on 2026-11-30 (the scenarios and the spec deltas).
