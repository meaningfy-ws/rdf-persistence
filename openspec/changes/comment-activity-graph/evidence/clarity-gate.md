# Clarity gate of comment-activity-graph

run 1, 2026-12-29, 8.8/10, pass at the owner's merge threshold of 8.7, fail at the skill's 9/10

Run 1 by `gate-runner`, an independent reader of the whole PLAN; unrounded 8.775; six gaps. The
owner accepts an independent score of 8.7 or more and asked for no further scoring above it, so
the PLAN was **not re-scored**. Gap check inline by the planner, reading those gaps only:

1. Tests that pin the toolkit's version: closed. Tasks 3.1 and 3.2 name the four unit files, task
   3.6 the line of the integration file; the test of a dump at the last version takes its premise
   from `TOOLKIT_VERSION`.
2. Write paths of INV-2, INV-3 and INV-5 with no named test: closed. Task 3.6 carries the divided
   tenant through a restore and a move and asserts one mark in the home graph; task 1.5 covers the
   marks on restore; the Test cells name them.
3. INV-6 has no confirmation on file: **open**. It is the planner's wording of two confirmed
   conditions for the migrated state (`inputs/qa.md`); the owner confirms it with the pull
   request. The skill fails a gate on an unconfirmed invariant whatever the score.
4. The count query of RISK-4 was not defined: closed, with its text and what it cannot tell.
5. Two lines of a comment test missing from task 2.7: closed.
6. DEC-3 named an accessor that D-1 does not add: closed.

Plan attack by `plan-attacker`, before run 1: eleven counterexamples, all taken into `design.md`
and `tasks.md` (`decisions-log.md`). The revised PLAN was not attacked again.

Not checked by either reader: no query of D-5 or D-7 was run on a store; task 2.3 and task 2.11
do that first in stage 2, and a difference stops the stage (RISK-3).
