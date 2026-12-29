# Hand-over: graphql-rest-coverage, after stage 3

## Done
Stage 3, PR #1357 (merged by the merge command after this note).
Merged PRs of this EPIC before this one: #1301 (plan), #1307 (start), #1323 (stage 1), #1345 (stage 2); the task PRs of stage 3, #1346 to #1359, went into the EPIC's branch and are part of #1357.

## Decided since the PLAN
D-19 to D-94 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1324 holds the findings under the floor.

## Open
none

## Next
Stage 4, task 4.1. Read first: tasks.md section 4 and "Parallel order", design.md D-8, D-11 and D-14, issue #1324.
The first commit of stage 4 ticks 3.9; it had to wait, because after the gates only this note may change.
Before 4.2, one builder does the items "To do first in stage 4 (design review)" of #1324: stage 4 builds on that code and would copy it.
Task 4.7 is new (D-91, the owner's "Remove them, in the next GraphQL stage"): the four fields that are always null go. It is a breaking change on the owner's word, so it needs no new question. It is not in one wave with 4.2.
The page task 4.5 takes the nine points of the stage 3 cold read in #1324.
For the builders: `surface_around.py` is at 294 of 300 lines, so nothing more goes there. A test file never imports a test module, so a task that adds a test file also runs `tests/unit/tooling`, one file at a time (D-94). All cases of a parametrised test carry the same scenario marks and every new test has one, or `make scenario-map` refuses at the close.
For the lead: the tester's branch takes the EPIC's branch in before its last run (D-93); a deliberate change to an existing test or spec needs a decision line that names its path (D-92).
The gate: `make test` with JOBS over 1 is not safe, since the unit and the feature lane write the same coverage file. The static part of `make check-all`, `make test` and `make test-containers CONTAINERS_N=6` ran side by side in three worktrees at one commit. On 2 workers, 19 parity rows once got a 500 from Fuseki, and `test_zitadel.py::test_the_states_of_a_live_zitadels_users_are_all_known_states` failed once (D-93, D-94); neither cause is proven.

## Prompt
On feature/graphql-rest-coverage: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 4 of openspec/changes/graphql-rest-coverage from handover.md.
