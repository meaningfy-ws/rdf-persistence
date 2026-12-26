# Hand-over: graphql-read-write, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.12, complete reads, `filter` removed), PR #1286 (merged by the merge command after this note).
Merged PRs of this EPIC: #1268 (shape), #1284 (plan), #1286 (stage 1).

## Decided since the PLAN
D-21 to D-30 (evidence/decisions-log.md, Delivery decisions). D-29 is for stage 2: a page reads its documents and then their heads, a lost-update risk to settle before a write takes that version as a precondition (task 2.4 and 2.8). Follow-up issue #1285 holds the findings under the floor.

## Open
none

## Next
Stage 2, task 2.1. Read first: tasks.md §2, the write decisions of design.md (shared write calls through request size), D-29 of the log, specs/. Files of 2.3/2.4, 2.6 and 2.1 are disjoint: 2.6 (own worktree, runs `make generate`) and the 2.1 to 2.2 chain can run in parallel task worktrees, as the owner asked on 2026-12-26.

## Prompt
On feature/graphql-read-write: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 2 of openspec/changes/graphql-read-write from handover.md.
