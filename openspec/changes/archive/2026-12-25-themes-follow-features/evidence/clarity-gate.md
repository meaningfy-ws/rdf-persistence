# Clarity gate: themes-follow-features

run 1, 2026-12-23, 8.3/10, fail

Run 1 (`gate-runner`) listed eight gaps; `plan-attacker` ran beside it (nine counterexamples).

run 2, 2026-12-23, 9.1/10, fail

Run 2 (inline, by the planner, on run 1's gaps only): gaps 2 to 8 closed (design D-4, D-7, D-8,
DEC-8; tasks). Gap 1 stays open and alone fails the gate: INV-1 to INV-4 are proposed, not
confirmed by the owner (checklist item 10, which no accepted gap waives). It closes when the owner
answers Q-5 of `inputs/qa.md`.

run 3, 2026-12-23, 8.7/10, fail

Run 3 (`gate-runner`, independent reader, after the owner's answers): four gaps (done conditions
against later docs tasks, invariant write paths, the INV-3 checks, references without a path). All
four fixed.

run 4, 2026-12-23, 9.1/10, pass

Run 4 (a fresh `gate-runner`, on the revised plan): pass, six non-blocking gaps. After it, two were
fixed (the API schema's imports in D-4 step 4; `route_doc_constants.py` dropped from tasks 2.5 and
3.2); the other four are left as they are.

Owner decision, 2026-12-23: "I'm okay with 8.7" and higher; the merge threshold for this plan's
pull request is a logged gate of 8.7/10 or more.
