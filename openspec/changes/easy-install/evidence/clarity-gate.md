# Clarity gate of easy-install

The attack and the gate reading were made by independent readers (`plan-attacker`, `gate-runner`) on
Opus. The owner accepts 8.7 or more for this change (the planning brief of 2027-01-02, given through
the coordinating session).

## Attack, 2027-01-02

Eleven counterexamples and one surplus, each folded into the PLAN before run 1:

1. The test of the missing S3 extra depended on the order of tests, because the package keeps a name
   once loaded → every case in a subprocess (task 1.2).
2. The lock check of task 1.2 refused a correct change: the toy example's lock loses four packages →
   task 1.2 step 2.
3. Renaming a test would turn `make check-integrity` red → a line in D-1.
4. The instruction check let other wrong forms pass → D-8 is a positive rule; the delta; cases in
   task 2.2.
5. A pull request that changes only the README met no check → `docs.yaml` lists it (D-8, task 2.2).
6. A rerun of a publishing job could upload its artifact twice; suspected, not confirmed → two jobs
   (D-9), which is right either way; the artifact's life and "Re-run all jobs" added with it.
7. `site.url` sent the local preview's title link to the online site → the header partial (D-9, task
   2.1); tried on a built site.
8. New tests would be mapped to another requirement by their file's marker → a "Marks" line in tasks
   1.1, 1.2, 1.3, 2.2 and 2.3.
9. The success measure was never taken from a tag → task 2.6.
10. RISK-4's answer contradicted the requirement → an overrun goes to the planner.
11. The container runs of task 1.5 could test the same set twice → both steps written out.

Surplus: the attribute `release-version` repeated `display_version` → dropped; Antora's own attribute
carries the value (D-7); tried on a built site.

## Gate

run 1, 2027-01-02, 8.4/10, fail
gaps: (1) the version-set job contradicts two present requirements; (2) a new release of a library we
do not declare is diagnosed wrongly; (3) the repair of D-5 fails the test of task 1.1; (4) the
generator's tests were tried at neither end before the build; (5) task 1.1 step 4 changes the shared
environment and the lock file; (6) unclear what replaces the install page's block.

Revised: (1) two MODIFIED requirements in `rp-developer-checks`; (2) D-5 and an error row; (3) the test
allows `!=`; (4) task 0.1 and the recheck list; (5) the trial moves to a clone, by the lead; (6) task
2.1 step 3. The reader's six remarks are folded in too.

run 1, 2027-01-02, gap check of 8.4/10: 6 of 6 gaps closed, pass

The same independent reader scored the revised PLAN again: 8.925/10, above the 8.7 the owner accepts,
so there is no further run. It named two new faults, corrected afterwards and not read again: the
repair for a library we do not declare needs a lower end (D-5), and the shortened requirement had lost
two reasons (put back).

After the gate the newest test run ended and brought D-13 and task 1.4 (the answer to `HEAD`), so the
later tasks of stage 1 moved up by one number: the "task 1.5" above is 1.6 now. D-13 was written by the
planner and read by nobody else.

