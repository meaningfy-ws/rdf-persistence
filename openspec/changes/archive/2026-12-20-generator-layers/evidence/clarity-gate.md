# Clarity gate of generator-layers

The PLAN pair (`design.md` + `tasks.md`), scored with the full checklist and the 6-criterion rubric
of `clarity-gate`, appetite MEDIUM. Run 1 by a fresh read-only reader who did not write the PLAN;
run 2 inline by the lead, on run 1's gaps only (the reader's contract allows it one scoring).

## Runs

run 1, 2026-12-19, 8.6/10, fail (fresh reader; items 1, 5, 10; seven gaps)
run 2, 2026-12-19, 9.0/10, pass (lead, run 1's gaps only, by spot-check of the revised text)

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| G1 | INV-1's write paths: a reason in the cell, six kinds not addressed | all six kinds per row; `make generate` is the internal path, checked by the DEC-8 diff |
| G2 | names with no home (`TYPING`, `_import_type_checking`, `_named_after_slot`, `JsonSchema`) | placed; every top-level name of the eight modules compared with the map (D-2) |
| G3 | C1's glob misses the depth-1 packages `steps/`, `lock/`, `components/` | `_uncovered` takes the list of files; C3 passes an `rglob` less the left-out set (D-4, task 1.1) |
| G4 | the change list was computed before the `old is None` guard; the test-first assertion was green | the guards move into `lock_problems` in today's order; the red assertion is `_reset_record` returning the lines (D-10, task 1.7) |
| G5 | D-5 cited task 1.4 for 1.2 | corrected |
| G6 | Q-2 and DEC-12 rested on a false premise | corrected in the EPIC and logged (`decisions-log.md`); Q-2 stays open for the owner |
| G7 | a part named `render` shadows the function `render` | the import rule and every call site in D-1; an error-matrix row |

## Open at the gate

- Run 2 is the lead's spot-check, not a second independent reading. The part sizes are estimates;
  `pydantic_split/generator.py` (about 285 lines) is the part most likely to pass 300 (RISK-4).
- The spec scenario "a split is regenerated" has no test that marks it (RISK-6, DEC-8); the owner
  rewords it or accepts the stage-close diff.
- DEC-13 to DEC-17 are the planner's choices, open to the owner's overrule; DEC-17 re-shapes DEC-9.
- The invariants INV-1 to INV-4 are the planner's proposals; the owner has not confirmed them.
- The scenario sign-off is skipped (rule R-0033).
