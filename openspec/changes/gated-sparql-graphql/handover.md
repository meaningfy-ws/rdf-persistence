# Hand-over: gated-sparql-graphql, after stage 4 (structural SPARQL check)

## Done
Stage 4 (tasks 4.1 and 4.2), PR #1188, which carries this note (merged by the merge command after it).
The acceptance report after stage 3 was merged with PR #1184, and 0.42.0 was released with that
stage's check.
Merged PRs of this EPIC: #1182, #1183, #1186, #1184.

## Decided since the PLAN
The owner held the close and asked for a structural check: the store receives only a query the
toolkit writes, and predicates are allow-listed. In evidence/decisions-log.md (Delivery decisions;
ids not repeated here, the hand-over check wants another id format than the log's table).

## Open
none

## Next
Correct the acceptance report for stage 4 and for the release, in a new PR: the released 0.42.0 can
be read past through rdfs:member and GeoSPARQL predicates, so gated SPARQL stays off until the next
release. Do not add evidence/acceptance.md or archive before that report is merged.

## Prompt
On develop: act as the team lead. Correct the acceptance report of
openspec/changes/gated-sparql-graphql from handover.md.
