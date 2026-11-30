# Clarity gate of delivery-tooling-fixes

PLAN = `design.md` + `tasks.md`, with the spec delta `specs/rp-developer-checks/spec.md`.

- run 1 (planner, full 13-item checklist), 2026-11-30, 9.0/10, pass
  Rubric: actionability 9.5 (D-1 and D-2 give the flags, messages and exit codes; D-4 the
  rule; every task names files, tests and acceptance); specificity 9 (exit 5 for stale rows, 2
  for a failed collection, the 4 and 13 rows named in `inputs/qa.md`, 100 columns for C1);
  consistency 9 (each DEC once in `design.md`, the EPIC lists it in one line); structure 8.5
  (tables for anti-patterns, errors, tests; `design.md` is about 12 KB, above the SMALL budget);
  disambiguation 9 (stale vs failed collection vs malformed map are exclusive exits; changed,
  untracked and unchanged files are the three scopes of D-2; checked vs skipped links); reference
  clarity 9 (line-anchored code facts at `6d5187e5`; each task links its `design.md#d-n` or
  `#dec-n`).
  Minimums for SMALL met: 4 anti-pattern rows (3), 9 error rows (3), 2 worked examples (1).
  Attack (planner, inline: SMALL appetite): the existing `main()` tests would read the
  checkout's git state once D-2 scopes by changed files (→ the autouse fixture of D-2, an error
  row, task 1.1 acceptance); a worktree without the extras reads as a stale map (→ RISK-2, exit 2,
  T2); a renamed file's rows before `refresh-map` (→ error row: stale by design); a regex
  character in the IRI of a refusal (→ anti-pattern, error row); a pytest-bdd id with no `def`
  (→ collection, not a static check); a removed row whose scenario is left bare (→ RISK-4).
  Known gaps, folded in, not re-gated (R-0005): the byte budget (cutting would drop the DEC
  options the owner must read); every DEC is `proposed` until the owner confirms (tasks.md, Open
  issues).

- run 2 (planner, full 13-item checklist, after the owner's decisions and the re-shape to MEDIUM,
  two stages), 2026-11-30, 8.9/10, pass (accepted from 8.8 by R-0005, not re-run)
  Rubric: actionability 9 (D-1 names the four lists and exit codes, D-5 the fixer's rule, D-6 the
  state object and its signatures; every task has files, a test-first step and acceptance);
  specificity 9 (27 of 30, 30 drawn ids with a seed, four `none` reasons, chunk folders; the
  unmapped count is approximate until the lead's collection at stage 2 start); consistency 8.5
  (each DEC once in `design.md`, one line in the EPIC; owner's choice and the planner's
  recommendation both recorded where they differ); structure 8.5 (tables; `design.md` 15 KB, over
  the MEDIUM budget of 12 KB); disambiguation 9 (stale, unmapped, unknown name, inconsistent and
  failed collection are exclusive outcomes; the four levels and the four `none` reasons are
  exhaustive; fixer: fixed / left); reference clarity 9 (line-anchored facts at `6d5187e5`; each
  task links its `design.md#d-n` or `#dec-n`).
  Minimums for MEDIUM met: 7 anti-pattern rows (4), 10 error rows (4), 3 worked examples (2).
  Attack (planner, inline): Makefile edited by two wave-A tasks (→ the fixer's target moved to
  1.6); rows of an open change's new requirements flagged as unknown names (→ D-1 reads open
  deltas too); a mapper agreeing with itself (→ a second, blind mapper, D-3); a forced mapping
  (→ DEC-9, anti-pattern); the refactor changing the aggregate path (→ T10 before, the mapper
  tests unchanged, RISK-3); a fixer guessing among targets (→ D-5 rewrites a unique target only).
  Known gaps, folded in, not re-gated (R-0005): the byte budget; DEC-8 and DEC-9 are proposed,
  the owner confirms them before stage 2.

Accepted gaps (`DEC-` ids): none. Scenario sign-off: owed by the owner, with DEC-8 and DEC-9.
