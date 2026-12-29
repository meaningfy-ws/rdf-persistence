# Hand-over: graphql-rest-coverage, after stage 4

## Done
Stage 4, PR #1365 (merged by the merge command after this note).
Merged PRs of this EPIC before this one: #1301 (plan), #1307 (start), #1323 (stage 1), #1345 (stage 2), #1357 (stage 3); the task PRs of stage 4, #1360 to #1364, went into the EPIC's branch and are part of #1365.

## Decided since the PLAN
D-19 to D-105 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1324 holds the findings under the floor.

## Open
none

## Next
Stage 5, task 5.1. Read first: tasks.md section 5 and "Parallel order", design.md D-15 and INV-8, issue #1324.
The first commit of stage 5 ticks 4.4 and 4.6; they had to wait, because after the gates only this note may change.
Task 5.2 needs which classes have a type, which of them are aggregates, and the field names that are no slot. All three are private today in `E/graphql_types.py` and `E/graphql_names.py`, so both files are in its list now (D-104). #1324, "To do first in stage 5 (design review)", has the reviewer's proposal; 5.1 checks it against the code.
The page task 5.5 takes the nine points of the stage 4 cold read in #1324.
The owner answered the question of D-100 on 2026-12-29: an assignee who can modify an aggregate may assign other people too, "Yes, after the GraphQL work". It is not a task of stage 5; the lead's bot holds it on an item.
For the builders: a test file never imports a test module, so a task that adds a test file also runs `tests/unit/tooling`, one file at a time (D-94). All cases of a parametrised test carry the same scenario marks and every new test has one.
For the lead: `make check-map CHANGE=graphql-rest-coverage` names three scenarios without a test today, all of stage 5; at its close there must be none. A review point that belongs to a task still running goes to its worker at once: it saved a fix pass in stage 4.
The gate: the static part of `make check-all` (its CHECKS without `test`, JOBS=2), `make test` and `make test-containers CONTAINERS_N=6` ran side by side in three worktrees at one commit, each with a TMPDIR on /home, since / has under 3 GB free.

## Prompt
On feature/graphql-rest-coverage: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 5 of openspec/changes/graphql-rest-coverage from handover.md.
