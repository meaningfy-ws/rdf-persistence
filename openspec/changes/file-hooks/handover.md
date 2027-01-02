# Hand-over: file-hooks, after stages 1 and 2

## Done
Stages 1 and 2, all tasks of `tasks.md` sections 1 and 2, in one pull request, PR #1420 (merged by the merge command after this note).
Merged PRs of this EPIC: #1372 (the plan), #1420.

## Decided since the PLAN
Every line under Delivery decisions of evidence/decisions-log.md. The log writes the stage inside the id cell ("(stage 1)"), which the hand-over check does not read, so this note names no id; the close puts the stage in a cell of its own.

## Open
none

## Next
The whole close in one pull request with one full gate, in this order: the acceptance report; `evidence/acceptance.md` under the owner's standing acceptance, if every criterion passes; the archive and the close-out. If one criterion does not pass, nothing is accepted and the owner is asked.
Read first: `proposal.md` (the criteria), `features/file-hooks.feature`, the gates at the end of `tasks.md`, and in the decisions log the lines on the two reviews and the two stage checks (the points left under the floor). No release is part of the close, and no follow-up issue is opened unasked.

## Prompt
On a new branch from `develop`: Start on the model of role lead (Opus). Act as the team lead. Close the EPIC file-hooks from openspec/changes/file-hooks/handover.md: acceptance report, acceptance, archive and close-out in one pull request with one full gate.
