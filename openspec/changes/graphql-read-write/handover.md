# Hand-over: graphql-read-write, after stage 2

## Done
Stage 2 (tasks 2.1 to 2.14, GraphQL creates, updates, deletes and moves), PR #1287 (merged by the merge command after this note).
Merged PRs of this EPIC: #1268 (shape), #1284 (plan), #1286 (stage 1), #1287 (stage 2).

## Decided since the PLAN
D-31 to D-52 (evidence/decisions-log.md, Delivery decisions). For stage 3: writes and deletes are off by default (`allow_writes`, `allow_deletes`), and a GraphQL request keeps one access record (D-40), where task 3.3 reads access again for each message. Follow-up issue #1285 holds the findings under the floor.

## Open
none

## Next
Stage 3, task 3.1. Read first: tasks.md §3, the subscription decisions of design.md (its types through the one wiring of the event stream), RISK-5 and RISK-6, specs/. Tasks 3.1 and 3.2 have disjoint files and can run in parallel task worktrees. Run `make check-all` and `make test-containers` one after the other, with `QUIET_GATE_TIMEOUT=4800`: beside each other on a loaded machine, the first passed the default 30 minutes and the second lost its identity containers.

## Prompt
On feature/graphql-read-write: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 3 of openspec/changes/graphql-read-write from handover.md.
