# Hand-over: confirm-stored-write, after planning

## Done
The EPIC and its PLAN, draft PR #1337 into `develop`. Gate: run 1 8.5/10, gap check 9.2/10, no gap open (`evidence/clarity-gate.md`). No production code.

## Decided since the PLAN
The owner, 2026-12-29 (`inputs/qa.md`, `evidence/decisions-log.md`): "Build it"; no problem type of its own on REST, GraphQL and MCP (DEC-2); a fault of the update request itself is left out (No-gos); INV-1 and INV-2 stand as worded.

## Open
none

## Next
**Do not start the stage yet.** The order is:
1. Five small fixes, queued by the coordinating session, go first. They are not part of this change and are not listed here: ask the coordinating session for them.
2. The coordinating session releases PR #1337: until then it stays a draft and is not merged.
3. Only then stage 1, task 1.1. Read first: `tasks.md` (the builder's own worktree, the records shared with `graphql-rest-coverage`), `design.md` D-1 to D-5, the error matrix and RISK-4 to RISK-6.
For the lead: the GitNexus index was behind `develop` at planning, so run `impact` on `CommitRequest.send` and `_confirmed` again at stage start. In the planning worktree `make check-docs` failed at its reference step and `make check-map` could not collect, both on missing modules of that worktree's environment; expect them to pass in a synced one.

## Prompt
On feature/confirm-stored-write, once the coordinating session has released it: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 1 of openspec/changes/confirm-stored-write from handover.md.
