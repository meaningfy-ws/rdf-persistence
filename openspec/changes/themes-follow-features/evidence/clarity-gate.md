# Clarity gate: themes-follow-features

run 1, 2026-12-23, 8.3/10, fail

Run 1 (`gate-runner`) listed eight gaps; `plan-attacker` ran beside it (nine counterexamples).

run 2, 2026-12-23, 9.1/10, fail

Run 2 (inline, by the planner, on run 1's gaps only): gaps 2 to 8 closed (design D-4, D-7, D-8,
DEC-8; tasks). Gap 1 stays open and alone fails the gate: INV-1 to INV-4 are proposed, not
confirmed by the owner (checklist item 10, which no accepted gap waives). It closes when the owner
answers Q-5 of `inputs/qa.md`.
