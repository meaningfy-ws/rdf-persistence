run 1, 2026-12-24, 7/10, fail
run 2, 2026-12-24, 9/10, pass

Run 1: independent reader (`gate-runner`), 14 gaps; the plan attack (`plan-attacker`) ran beside it,
12 findings, fixed in the same revision. Run 2: inline by the planner, reading only the 14 gaps. It
is not an independent score. Open after run 2: whether stages 1 and 2 may start before
`assurance-retrofit` is archived (owner's question, gap 14).
