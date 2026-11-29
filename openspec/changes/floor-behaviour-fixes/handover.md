# Hand-over: floor-behaviour-fixes, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.7), PR #511 (merged by the watch-and-merge command after this note).

## Decided since the PLAN
D-1 to D-5; the stage-1 review's F1 and F6 accepted, F2 to F5 and F7 to F11 under the floor
(design.md, Delivery decisions).

## Open
- `detect_changes` against develop rated the stage CRITICAL: 21 flows start at `install_service`
  or `install_openapi`, whose change is docstrings and the PD-7/PD-8 helpers; every symbol's own
  impact was LOW and both `make check-all` runs were green. Brought to the developer.
- The stage merges after `generic-api-collection-routes` (session 1), which shares
  `api/entrypoints/openapi.py`.

## Next
Stage 2, already built in `.worktrees/floor-behaviour-fixes-s2` on
`feat/floor-behaviour-fixes-stage-2` by the same epic session: tasks 2.1 to 2.7 committed but for
2.6's acceptance (the N = 50 loop), then 2.8. Read first: tasks.md §2, design.md D-6, PD-12 to
PD-18, evidence/tc36-debugging.md.

## Prompt
Act as the team lead. Deliver stage 2 of openspec/changes/floor-behaviour-fixes from handover.md:
rebase `feat/floor-behaviour-fixes-stage-2` on develop after PR #511 merges, finish task 2.6's
acceptance, then task 2.8.
