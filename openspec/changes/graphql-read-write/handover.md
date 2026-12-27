# Hand-over: graphql-read-write, after the docs stage

## Done
The docs stage (its PR merged by the merge command after this note): `evidence/docs-owed.md`, three index pages and one slide. The acceptance is `evidence/acceptance.md`, taken by the lead on the owner's standing words. All 43 tasks are ticked.
Merged PRs of this EPIC before this one: #1268 (shape), #1284 (plan), #1286 (stage 1), #1287 (stage 2), #1288 (stage 3), #1289 (stage 4), #1290 (acceptance).

## Decided since the PLAN
D-75 (evidence/decisions-log.md, Delivery decisions): what the docs stage owed and which checks it ran. Follow-up issue #1285 holds the findings under the floor.

## Open
none

## Next
The archive, in a session of its own: load `spec-stewardship`, run `make check-map CHANGE=graphql-read-write`, archive the change, then `make records-flip CHANGE=graphql-read-write`, which makes the ADR-0020 and DR-9 rows present. That session merges the archive PR and then runs the close-out. No release is part of it.
The items of report section 7 stay with the owner and nothing is changed for them: the twelve `api` modules and the printed schema missing from the architecture pages, the resource limits, MCP's ignored `held_by` and `not_held_by`.

## Prompt
On feature/graphql-read-write, made again from develop: start on opus (guardrails §5). Act as the roadmap lead. Run the archive of openspec/changes/graphql-read-write from handover.md, then the close-out.
