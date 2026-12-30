# Hand-over: confirm-stored-write, after planning

## Done
The EPIC and its PLAN, PR #1337 into `develop`. Gate: run 1 8.5/10, gap check 9.2/10, no gap open (`evidence/clarity-gate.md`). No production code.
The PLAN was read again at `develop` 8d6b51b0a on 2026-12-30: every file, test, helper, line and count the tasks name is as planned (`NAMES` is 181, so the stage sets 182), and a throwaway test reproduced the fault there (a plain `StoreUnavailable` for a stored write, the hook not called). The five small fixes that went first are merged (PRs #1375, #1379, #1380, #1381, #1382), and `graphql-rest-coverage` is merged and archived.

## Decided since the PLAN
The owner, 2026-12-29 (`inputs/qa.md`, `evidence/decisions-log.md`): "Build it"; no problem type of its own on REST, GraphQL and MCP (DEC-2); a fault of the update request itself is left out (No-gos); INV-1 and INV-2 stand as worded. The reading of 2026-12-30 touched no decision.

## Open
none

## Next
Stage 1, task 1.1. The merge of PR #1337 by the coordinating session releases the stage; nothing else is waited for.
Read first: `tasks.md` (the precondition, the builder's own worktree, the shared records, this machine's gates), `design.md` D-1 to D-5, the error matrix and RISK-4 to RISK-6.
For the lead:
- Gates of this machine: one full gate of this repository at a time; `TMPDIR` under `/home/lps/.cache/agent-tmp`; at least 8 GB of memory free before `make check-all`.
- An independent review before the merge.
- No `make test-containers` unless an adapter changes; the PLAN changes none.
- No release.
- The GitNexus index was behind `develop` at planning and at the reading of 2026-12-30, so run `impact` on `CommitRequest.send` and `_confirmed` again at stage start; by text each has one caller.
- Task 1.1 edits an input of the generated manifests: its builder works in a worktree of its own and runs `make generate` there (RISK-4).

## Prompt
On feature/confirm-stored-write: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 1 of openspec/changes/confirm-stored-write from handover.md.
