# Hand-over: graphql-rest-coverage, after stage 1

## Done
Stage 1, PR #1323 (merged by the merge command after this note).
Merged PRs of this EPIC before this one: #1301 (plan), #1307 (start); the task PRs #1308 to #1322 went into the EPIC's branch and are part of #1323.

## Decided since the PLAN
D-19 to D-44 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1324 holds the findings under the floor.

## Open
none

## Next
Stage 2, task 2.1. Read first: tasks.md section 2 and "Parallel order", design.md D-7 to D-12, issue #1324.
The first commit of stage 2 ticks 1.16 and adds the decision line that links #1324; both had to wait, because after the gates only this note may change.
Before wave 1, one builder does the five items "To do first in stage 2" of #1324: stage 2 builds on the declined families and would copy them. The page task 2.15 takes the cold read's points.
For the builders: a parity service finds a tenant's database with `database_of`, never by part of its name; `parity_world.py` and `parity_aggregates.py` are over 300 lines, so new rows get a module of their own; the task gate does not run `make check-semgrep` or `make check-integrity`, nor the tests in `tests/unit/tooling`, so a task that adds a module, an exception or a test helper runs them too.
The container lane and the full gate take turns in one folder; run them from two worktrees of the same commit.
With the owner, none blocks stage 2: the last three items of #1324, and the architecture index, which lacks the GraphQL modules (D-40).

## Prompt
On feature/graphql-rest-coverage: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 2 of openspec/changes/graphql-rest-coverage from handover.md.
