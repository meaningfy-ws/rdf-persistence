# Hand-over: comment-activity-graph, after the acceptance report

## Done
The three build stages. The acceptance report (evidence/acceptance-report.md) and the demo (evidence/acceptance-demo.md), in the open close PR: ten of eleven criteria pass, criterion 2 is partly shown.
The architecture overview names the two new modules (D-60).
Merged PRs of this EPIC: #1376 (the plan), #1390, #1392, #1394.

## Decided since the PLAN
D-11 to D-61, evidence/decisions-log.md, Delivery decisions. D-21 replaces D-19; D-35 is the owner's and widens DEC-2; D-60 is the owner's answer to D-45.

## Open
The owner's acceptance: `accept comment-activity-graph` or `reject comment-activity-graph: <what is wrong>`. The standing acceptance does not cover it, because gated SPARQL on Oxigraph is only partly shown (D-61). Recommendation: accept, and repeat that one step of the demo when second-store goes on.

## Next
Close, second step: the acceptance. On `accept`, write evidence/acceptance.md with the owner's words, set Open to none and merge the close PR after the local gate. On `reject`, log it and plan a fix stage.
After it, each its own step:
- The docs stage: evidence/docs-owed.md. It checks the whole page `architecture/modules/architecture/pages/index.adoc` against the code and then moves its date (D-60).
- The archive, pull request title `docs: archive comment-activity-graph`, with the Purpose of `rp-sparql-surface` from D-9 and the review-cost record; then the close-out.

Wording, for every brief: no file, commit, issue or pull request says that comment activity can be seen today, or how; a finding of that kind goes to the lead only.
No release before the close is merged and the owner says yes.
Before a full gate, check with `ps` that no other one runs on the machine.

## Prompt
On feature/comment-activity-graph, merged up with develop: Start on opus. Act as the team lead. Close openspec/changes/comment-activity-graph from handover.md, second step the acceptance, with the owner's answer.
