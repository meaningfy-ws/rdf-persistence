run 1, 2026-12-27, 8.7/10, fail
run 2, 2026-12-27, 8.8/10, fail

Both runs are below the skill's line of 9, so each reader's verdict is "fail". The lead gives 8.7 as
the line the owner accepts; no acceptance by the owner of this PLAN is recorded here. The planner
made two rounds of fixes, the most the lead allowed. The fixes of round 2 are not re-scored: 8.8 is
the score of the PLAN before them.

Run 2: a fresh independent reader (`gate-runner`, on Opus), full gate, on the files after the fixes
of round 1; it read neither this file nor the decisions log, and ran no command. Unrounded sum 8.875.
Seven gaps, all fixed after the run, not re-scored:
1. Blocking: the scope list of D-3 left out what stage 1 of `graphql-rest-coverage` builds on the
   aggregate itself. Fixed: a first group, "the aggregate itself, as ADR-020 decides, with the move
   of every class under a workflow and the delete of a collection with its members".
2. Blocking: the scenario "no sentence claims what is not built" failed on the kept ADR-020 line
   of the decisions page. Fixed: it reads the sentences this change adds.
3. Blocking: search S named one allowed hit where two come, and left "context" out of its
   subjects. Fixed: both hits named, the subject added.
4. The answer to a refused `shapes` cell dropped the DR-9 row, against the tasks and DEC-6. Fixed:
   stop, the lead asks the owner.
5. The record did not name the address of a file's content, nor the upload handshake as undecided.
   Fixed in D-3.
6. Three sentences of the record read twice, one untrue after the record exists. Fixed in D-3.
7. The alternatives stood in the proposal and in D-3; two references had no path. Fixed.

Run 1: independent reader (`gate-runner`, on Opus), full gate; it did not read the evidence folder
and ran no command. Unrounded sum 8.75. Six gaps, all fixed before run 2:
1. Blocking: sentences of D-3 broke D-2 and the scenario; one stated the JSON-LD context as
   available. Reworded with the contract as subject; the scenario speaks of what GraphQL offers.
2. Blocking: the plan said both that tasks may start before the owner's answer and that the date
   of that answer is checked before task 1.1. The answer is now a precondition of task 1.1.
3. Blocking for the owner: the list of who can be assigned was in no group. Added.
4. The INV-1 search did not see an untracked page. It now reads the staged difference.
5. The owner was not asked to read the architecture page, whose tables the reading records. Added
   to task 1.3 and to the last scenario.
6. The trial paragraph called a tried thing untried. Corrected.

What still costs points, by the readers' criteria: consistency and disambiguation (8.0 each in run
2), from the gaps above. Neither reader could run a command, and the planner had no environment: no
`make check-records`, `check-integrity` or `check-docs` was tried on these edits.
