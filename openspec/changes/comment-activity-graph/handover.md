# Hand-over: comment-activity-graph, after the docs stage

## Done
The three build stages, the acceptance (evidence/acceptance.md) and the docs stage: the two CHANGELOG entries, the upgrade notes, and the texts on rolling back and on `registry` (evidence/docs-owed.md). An independent read passed after one fix pass (D-64).
The architecture overview does not name the two new modules: that needs a change of kind architecture (D-63), on the lead's tracking item.
Merged PRs of this EPIC: #1376 (the plan), #1390, #1392, #1394, #1395 (the acceptance), #1398 (the docs stage).

## Decided since the PLAN
D-11 to D-64, evidence/decisions-log.md, Delivery decisions. D-21 replaces D-19; D-35 is the owner's and widens DEC-2; D-60 is the owner's answer to D-45, not carried out here (D-63).

## Open
none

## Next
Close, fourth step: the archive, pull request title `docs: archive comment-activity-graph`, with the Purpose of `rp-sparql-surface` from D-9 and the review-cost record; then the close-out. No edit under `architecture/` (D-63).

Wording, for every brief: no file, commit, issue or pull request says that comment activity can be seen today, or how; a finding of that kind goes to the lead only.
No release before the close is merged and the owner says yes.
Before a full gate, check with `ps` that no other one runs on the machine. Set `QUIET_GATE_TIMEOUT=5400`: the gate took 33 minutes here, and the default stops it at 30.

## Prompt
On feature/comment-activity-graph, merged up with develop: Start on opus. Act as the team lead. Close openspec/changes/comment-activity-graph from handover.md, fourth step the archive.
