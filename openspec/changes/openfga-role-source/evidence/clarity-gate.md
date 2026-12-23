# Clarity gate of openfga-role-source

run 1, 2026-12-23, 7.6/10, fail
run 2, 2026-12-23, 9.0/10, fail

Run 1 by `gate-runner`: ten gaps. Run 2 inline by the planner, reading those gaps only: 2 to 10
fixed in `design.md` and `tasks.md`; gap 1 is half fixed (the rows now have the required form) and
half open: **the invariants are proposed, not confirmed** (`inputs/qa.md`, Q5). That item is a hard
fail that no accepted gap waives, so the PLAN does not pass until the owner answers.

Plan attack by `plan-attacker`, between the two runs: six counterexamples, all taken into
`design.md` and `tasks.md`. The revised design was not attacked again.
