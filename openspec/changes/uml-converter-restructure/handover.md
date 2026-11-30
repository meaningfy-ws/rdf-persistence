# Hand-over: uml-converter-restructure, after stage 2

## Done
Stage 1, PR #580 (merged). Stage 2 (tasks 2.0–2.5), PR #585 (merged after this note).

## Decided since the PLAN
D-1 to D-10 (design.md, Delivery decisions).

## Open
GitNexus rates stage 1 CRITICAL by symbol count only (D-6), and stage 2's `detect_changes` was
skipped because the re-index failed on a held graph DB. Both go to the owner in the final report.
Stage 3's close carries three docstring chores (D-10).

## Next
Stage 3, task 3.1 (the S7 guard, `xfail(strict=True)`), then 3.2, then 3.3 with the full review
(L1, L2 and L3 single, L4+L5 one; P-0005). Read first: tasks.md §3, design.md PD-9, D-10.

## Prompt
Act as the team lead. Deliver stage 3 of openspec/changes/uml-converter-restructure from
handover.md, on `feat/uml-converter-restructure-stage-3` off the merged `develop`.
