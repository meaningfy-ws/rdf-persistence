# Hand-over: assurance-retrofit, after stage 3

## Done
Stage 3, PR #1230 (merged by the merge command after this note): tasks 3.1 and 3.2, the INV-4 postcondition on `tenant_restore._moved` and the failed-restore test.
Gates: PASS make check-all @0727992 (develop merged in).
Merged PRs of this EPIC: #1224, #1227, #1230.

## Decided since the PLAN
D-7 and D-8 in evidence/decisions-log.md, Delivery decisions: the deep review and its findings (no Critical; one important and three minors rejected under the floor, open for any later stage that touches `test_inv_4_restore.py`).

## Open
none

## Next
Stage 4, task 4.1. Read first: tasks.md §4, design.md "Port rows" and "Suite coverage", specs/. The stage runs `make test-containers`.

## Prompt
On feat/assurance-retrofit-4: Start on sonnet (guardrails §5). Act as the team lead. Deliver stage 4 of openspec/changes/assurance-retrofit from handover.md.
