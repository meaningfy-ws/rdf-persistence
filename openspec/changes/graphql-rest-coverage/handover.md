# Hand-over: graphql-rest-coverage, after stage 2

## Done
Stage 2, PR #1345 (merged by the merge command after this note).
Merged PRs of this EPIC before this one: #1301 (plan), #1307 (start), #1323 (stage 1); the task PRs of stage 2, up to #1344, went into the EPIC's branch and are part of #1345.

## Decided since the PLAN
D-19 to D-67 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1324 holds the findings under the floor.

## Open
none

## Next
Stage 3, task 3.1. Read first: tasks.md section 3 and "Parallel order", design.md D-9 and D-13, issue #1324.
The first commit of stage 3 ticks 2.16, corrects the task count of tasks.md line 4 and the changelog line on the four activity fields ("Stage check" in #1324); all had to wait, because after the gates only this note may change.
Before 3.2 and 3.3, one builder does the items "To do first in stage 3 (design review)" of #1324: stage 3 builds on that code and would copy them.
Recommended before the writes of stage 3: the older fault D-65, a role held only as an assignee does not see the comments for that role.
Task 3.10 (D-56, the owner's "Add both") comes after 3.2 and before 3.6. The page task 3.8 takes the ten points of the stage 2 cold read in #1324.
For the builders: collaboration code belongs in `surface_collaboration.py`, since `surface_around.py` is close to the module size limit; a test file never imports a test module, so a task that shares test code also runs `tests/unit/tooling`, one file at a time.
The owner's answer D-58, a too-large update is refused, is built outside this change.

## Prompt
On feature/graphql-rest-coverage: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 3 of openspec/changes/graphql-rest-coverage from handover.md.
