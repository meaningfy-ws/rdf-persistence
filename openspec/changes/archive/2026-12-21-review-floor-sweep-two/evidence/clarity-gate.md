# Clarity gate of review-floor-sweep-two

The PLAN pair (`design.md` + `tasks.md`), scored with the full checklist and the 6-criterion rubric
of `clarity-gate`, appetite SMALL. Run 1 by a fresh read-only reader who did not write the PLAN.

## Runs

run 1, 2026-12-19, 8.9/10, accepted (fresh reader; rule R-0005: 8.8 or above is good enough, the
gaps are folded in and the gate is not run again)

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| A | two INV-1 cells carried a reason | bare `none` |
| B | task 1.7 cited no decision; D-11 did not cover R-26 and R-38a | D-13 added and cited; D-11 names both edits |
| C | D-1 let 1.9 and 1.10 run in parallel on one file | 1.7, 1.8, 1.9 in parallel, 1.10 after 1.9 |
| D | dropping `principal` from `_transformed` left it unused in `_plan` | `_plan` drops it; its caller `write_all` changes (D-11, task 1.11) |
| N-2 | D-7 ended on a hedge | "the builder stops and reports" |

## Open at the gate

- The invariants INV-1 to INV-3 are the planner's proposals; the owner has not confirmed them.
- The scenario sign-off is skipped (rule R-0033).
- The open questions of `design.md` go to the owner.
