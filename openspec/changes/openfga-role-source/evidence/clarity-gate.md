# Clarity gate of openfga-role-source

run 1, 2026-12-23, 7.6/10, fail
run 2, 2026-12-23, 9.0/10, fail
run 3, 2026-12-23, 8.6/10, fail
run 4, 2026-12-23, 8.5/10, fail
run 5, 2026-12-23, 8.7/10, pass at the owner's merge threshold, fail at the skill's 9/10

Owner, 2026-12-23: "I'm okay with 8.7" and higher, the threshold to merge this plan. The skill's own
pass line stays 9/10, and run 5 is under it. Run 5's unrounded score is 8.675: it meets 8.7 at the
one decimal these lines carry. Runs 3 to 5 were each a fresh `gate-runner` reading the whole PLAN.
Runs 3 and 4 were addressed in the files. After run 5 (eight gaps) the marker of one scenario moved
from task 1.4 to 1.6, *unreachable* gained task 2.7, the spike gained the SDK's errors, retries and
health endpoint, and three small task and design wordings changed: **not re-scored**. Left open:
INV-2 has no test of concurrent writers (a late diff of one can follow the last version check of
another, until the first retries), and some references have no anchor.

Run 1 by `gate-runner`: ten gaps. Run 2 inline by the planner, reading those gaps only: 2 to 10
fixed in `design.md` and `tasks.md`; gap 1 is half fixed (the rows now have the required form) and
half open: the invariants were then proposed, not confirmed (`inputs/qa.md`, Q5), a hard fail that
no accepted gap waives. The owner confirmed them the same day.

Plan attack by `plan-attacker`, between the two runs: six counterexamples, all taken into
`design.md` and `tasks.md`. The revised design was not attacked again.
