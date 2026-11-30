# Clarity gate of tooling-and-changelog-hygiene

PLAN = `design.md` + `tasks.md`, with the two spec deltas. Gated by the planner (SMALL, inline),
full 13-item checklist. Owner rule R-0005: from 8.8 accepted, no re-run to reach 9; below 8.8, fix
and re-run once.

EPIC readiness (lightweight, before the PLAN): appetite, why, outline, nine DECs each with options
and a recommendation, rabbit-holes and no-gos present; pass.

Attack (planner, inline: SMALL appetite), before run 1. Each counterexample went into the PLAN:

- A PLAN's delta merges into `develop` with its planning PR, before delivery: subtracting a REMOVED
  requirement would turn `develop` red for its rows until delivery (→ #584 item 3a dropped, D-2,
  error row).
- The cut PR merges before the release PR: `VERSION` is still the old version while the topmost
  section is the new one; a foot rule keyed on `VERSION` would fail in that window (→ D-6 keys the
  `[Unreleased]` link on the topmost section, T6 case, error row).
- Parallel epics append a second `### Added` to *Unreleased* (the cause of #602's double heading)
  (→ D-6 checks *Unreleased* too; RISK-1's rebase rule merges under one heading).
- DEC-9's reasons, once checked, fail 19 existing `none` rows (→ DEC-9, task 1.6).
- `git blame` attributes two entries one release late (→ D-6: the notes' commit wins;
  `evidence/changelog-attribution.md`).
- Neither source is complete: the notes miss 7 breaking entries, the file misses whole features
  (→ DEC-1, DEC-8).
- The DEC-7 scenario's "no `detail`" is not asserted by the test (→ T8, a pin with a mutation).
- `check-map` may collect differently on CI (→ error row; the PR's job is the proof).
- argparse's usage error exits 2, as a failed collection does (→ D-3 keeps argparse's convention;
  the message tells them apart; the unknown-option case already shares it).
- cascade-refusals-docs moves the #533 entry inside *Unreleased* (→ RISK-1: applied inside
  `[0.21.0]`).

- run 1 (planner), 2026-12-01, 8.98/10, pass (R-0005: from 8.8 accepted). Rubric: actionability
  9.5 (each task names its files, the red it expects, its success and failure check; mutations for
  the pins T4, T8); specificity 9 (regex, names, line numbers, commit ids, counts; the two rows of
  D-7 re-judged by the named rule, their target not pre-decided); consistency 9 (DECs once in the
  EPIC, D-n once in the PLAN, the ledger points to them); structure 8 (`design.md` about 13.5 KB,
  above the SMALL budget of 8 192 bytes: the 22-row ledger the brief asks for and seven D-n);
  disambiguation 9 (11 error rows, 4 anti-patterns, 1 worked example; the option combinations of
  D-3 exhaustive for the two modes); reference clarity 9 (`design.md#d-n` or the ledger on every
  task; code lines anchored at `f3f2819b3`). Known gap, not re-gated (R-0005): the byte budget.

Owner's decisions recorded 2026-12-01 (`inputs/qa.md`): all as recommended except DEC-2 (local
only); the CI step, T7, its spec requirement and its error row removed, RISK-5 added. Not
re-gated, at the owner's instruction.
