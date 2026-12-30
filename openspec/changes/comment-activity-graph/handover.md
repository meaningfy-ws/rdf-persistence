# Hand-over: comment-activity-graph, after stage 3

## Done
Stage 3, the last build stage, PR #1394 (merged by the merge command after this note).
Merged PRs of this EPIC: #1376 (the plan), #1390, #1392, #1394.

## Decided since the PLAN
D-11 to D-59, evidence/decisions-log.md, Delivery decisions. D-21 replaces D-19; D-35 is the owner's and widens DEC-2.

## Open
none

## Next
Close: the acceptance report, evidence/acceptance-report.md. Read first: design.md (the success measure and the targets), D-39 to D-59 of the decisions log, the body of PR #1394.

For the report:
- Decisions to vet, among them: D-54 (the optional keyword `registry` and `Tenancy.registry_of`), D-50 and D-55 (what a restore of an old dump costs), D-51 (a restore goes by the stamp).
- One question for the owner (D-45): `architecture/modules/architecture/pages/index.adoc`, lines 620 and 622, is a present record and does not name the modules `record_placement` (provenance services) and `outbox_queries` (persistence services). Ask for their reading of the two lines; the lead's recommendation is to add both.
- Left open: #1389.

Wording, for every brief: no file, commit, issue or pull request says that comment activity can be seen today, or how; a finding of that kind goes to the lead only.
No release before the close is merged and the owner says yes.
Before a full gate, check with `ps` that no other one runs on the machine.
After it, each its own step: the acceptance, the docs stage when owed, the archive, the close-out.

## Prompt
On feature/comment-activity-graph, merged up with develop: Start on opus. Act as the team lead. Close openspec/changes/comment-activity-graph from handover.md: write the acceptance report.
