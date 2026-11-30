# Hand-over: delivery-tooling-fixes, after stage 1

## Done
Stage 1, PR #578 (merged by the watch-and-merge command after this note).

## Decided since the PLAN
D-7, D-8, D-9, D-10, D-11 (design.md, Delivery decisions).

## Open
- Ten review findings of stage 1 under the floor (D-11): 5 and 6 (rows of the delta scenarios
  and of the equal-literals test) are re-judged by stage 2's mapping; the rest go to the
  follow-up issue at the end of the epic.
- The map holds confidence `low` on 28 earlier rows; `check-map` accepts it (D-11). Stage 2's
  mappers write only `high`, `medium` or `none`.
- Other epics deliver in parallel and add tests: rebase before the mapping chunks and again before
  task 2.5, and map what arrived.

## Next
Stage 2, task 2.1. Read first: tasks.md §2, design.md D-2, D-3, DEC-8, DEC-9, D-11.

## Prompt
Act as the team lead. Deliver stage 2 of openspec/changes/delivery-tooling-fixes from
handover.md, in a worktree on feat/delivery-tooling-fixes-stage-2 off origin/develop.
