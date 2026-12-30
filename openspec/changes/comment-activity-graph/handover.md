# Hand-over: comment-activity-graph, after the acceptance

## Done
The three build stages. The acceptance report (evidence/acceptance-report.md) and the demo (evidence/acceptance-demo.md): ten of eleven criteria pass, criterion 2 is partly shown. The owner accepted (evidence/acceptance.md).
The architecture overview does not name the two new modules: that needs a change of kind architecture (D-63), on the lead's tracking item.
Merged PRs of this EPIC: #1376 (the plan), #1390, #1392, #1394, #1395 (the acceptance).

## Decided since the PLAN
D-11 to D-63, evidence/decisions-log.md, Delivery decisions. D-21 replaces D-19; D-35 is the owner's and widens DEC-2; D-60 is the owner's answer to D-45, not carried out here (D-63).

## Open
none

## Next
Close, third step: the docs stage, evidence/docs-owed.md. The CHANGELOG entries must be in before the next release. No edit under `architecture/` (D-63).
After it, each its own step:
- The archive, pull request title `docs: archive comment-activity-graph`, with the Purpose of `rp-sparql-surface` from D-9 and the review-cost record; then the close-out.

Wording, for every brief: no file, commit, issue or pull request says that comment activity can be seen today, or how; a finding of that kind goes to the lead only.
No release before the close is merged and the owner says yes.
Before a full gate, check with `ps` that no other one runs on the machine.

## Prompt
On feature/comment-activity-graph, merged up with develop: Start on opus. Act as the team lead. Close openspec/changes/comment-activity-graph from handover.md, third step the docs stage.
