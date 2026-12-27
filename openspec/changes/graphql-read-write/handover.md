# Hand-over: graphql-read-write, after stage 4

## Done
Stage 4, the last build stage (tasks 4.1 to 4.3: the command `rp-graphql-schema`, the client how-to, the whole parity table), PR #1289 (merged by the merge command after this note). The acceptance report of task 4.4 is written: `evidence/acceptance-report.md`, every criterion passes; its two full test runs are in the body of PR #1289.
Merged PRs of this EPIC: #1268 (shape), #1284 (plan), #1286 (stage 1), #1287 (stage 2), #1288 (stage 3), #1289 (stage 4).

## Decided since the PLAN
D-64 to D-73 (evidence/decisions-log.md, Delivery decisions). D-69: with writes on, only a mutation may send large `variables`. Follow-up issue #1285 holds the findings under the floor.

## Open
none

## Next
The close, task 4.4; no build stage is left. It needs the owner's own `accept graphql-read-write` or `reject graphql-read-write: <what is wrong>` on `evidence/acceptance-report.md`: the decisions log has no standing acceptance in the owner's words. On `accept`: `evidence/acceptance.md`, tick 4.4, the docs stage (`evidence/docs-owed.md`; the twelve `api` modules and the printed schema missing from the architecture pages, report section 7, go to the owner), the archive with `make records-flip CHANGE=graphql-read-write`, the close-out. No release is part of it.

## Prompt
On feature/graphql-read-write, made again from develop: start on opus (guardrails §5). Act as the roadmap lead. Run the close of openspec/changes/graphql-read-write from handover.md, once the owner has answered its acceptance report.
