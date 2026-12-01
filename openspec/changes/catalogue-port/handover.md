# Hand-over: catalogue-port, after stage 0

## Done
Stage 0 (the timing spike, tasks 1.1 to 1.4), PR #675 (merged by the watch-and-merge command after
this note).

## Decided since the PLAN
D-22, D-23, D-24, D-25, D-26 (design.md, Delivery decisions).

## Open
- (g) misses DEC-9 by 3 % (D-22): EPIC B `search-index` gets drafted as an issue for the developer
  after stage 4 (task 7.3).
- Task 0.3: no release from `develop` until stage 4 merges; the lead tells the developer when
  stage 1 merges.
- Overlaps: `write-rule-hidden-matches` (access-control.adoc table, rebase and keep both),
  `review-floor-sweep` stage 3 (toy schema, stage 2 task 3.2), `tenant-prefix-registry` (its
  DEC-11).

## Next
Stage 1, task 2.1 (then 2.2, 2.3, 2.7, 2.4, 2.8, 2.5, 2.6). Branch `feat/catalogue-port-1` from
`develop`. Read first: tasks.md §2, design.md D-1 to D-4, D-9, D-15, D-18, D-19, D-21,
inputs/amendment-493.md, specs/rp-catalogue and specs/rp-service-api.

## Prompt
Act as the team lead. Deliver stage 1 of openspec/changes/catalogue-port from handover.md, in the
worktree .worktrees/catalogue-port on a new branch feat/catalogue-port-1 from origin/develop.
