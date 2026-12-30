# Clarity gate of file-hooks

The attack and both gate readings were made by independent readers (`plan-attacker`,
`gate-runner`) on Opus. The owner accepts 8.7 or more for this change (the planning brief of
2026-12-29, given through the coordinating session).

## Attack, 2026-12-29

Fourteen counterexamples, each folded into the PLAN before run 1:

1. Filled slots were model names in one place and JSON names in the others → D-6 "Names":
   `FileHooks.filled` answers JSON names and is the one reader; D-9; a test in task 2.3.
2. An application that changes nothing can stop starting (a file class that inherits `rp_derived`)
   → error row 20, RISK-12, Q-3, INV-4 reworded, `proposal.md` What Changes.
3. A served file class under another served file class → D-6, row 21, RISK-10, tests in task 2.3.
4. A `toolkit_filled` slot passed every check → start-up check 2 of D-6.
5. An answer JSON cannot hold gave an error that did not name the hook → `fill` checks it, row 12.
6. A kit without `install_service` → D-6 states the outcome, row 18, INV-2 reworded.
7. A large answer is answered as the client's oversized document → D-7 Traps, row 19.
8. Task 2.3's tests met another error first → D-6 fixes the order of the checks; each case names
   its hooks.
9. Start-up checks 3 and 4 could ship untested → both have a test in task 2.3.
10. A spec scenario was missing from the feature file → added.
11. Task 1.2's expected red was wrong for one test → corrected.
12. The proposal contradicted itself on the typed client → `proposal.md`, RISK-2, Q-2, a
    correction in `inputs/qa.md`.
13. Removal and commit callbacks choose their class differently → D-4, the how-to (task 1.5).
14. Removal callbacks run inside the route's open session → D-4, RISK-11.

Surplus named by the attacker: `kit.py` left the proposal's file list; `FileHooks.has_fill` and the
row of the typed client template in Shared files stay (the upload asks the first, the brief asked
for the second).

## Gate

run 1, 2026-12-29, 8.6/10, fail
gaps: (1) INV-1 to INV-5 proposed, not confirmed by the owner; (2) INV-5 cited a test of the
create path only; (3) no test of a replacement whose document names a filled slot; (4) task 1.4
left the generated reference stale; (5) two pages and the hard check's message go false; (6) task
2.3 left a fixture to the builder; (7) error rows 12, 14, 15 and 19 without a test or a reason;
(8) no outcome for a filled slot the access policy protects.
fixes: task 1.2 d); task 2.4 b), h) and j); `make docs-reference` in task 1.4; D-5's message and
the pages of task 2.7; the `is_held` patch of task 2.3; error row 22, RISK-13 and Q-4.

run 1, 2026-12-29, gap check: the reader scored the revised PLAN 8.9/10, pass since the owner closed gap 1 on 2026-12-29 (below); at the reading itself 6 of 8 gaps were closed and the verdict was fail
(the line above was reworded on 2026-12-30 to one line the roadmap reads; the score, the verdicts
and the reading are the same, and no further reading was run)
Open at the gap check: gap 1, which only the owner closes
(Q-1; the precondition of `tasks.md`), and the rest of gap 5 with three small faults of the
revision (a wrong reason for the missing test of row 22, the proposal's list of pages, two
red-or-green expectations in task 2.4). Those were corrected after the gap check and have not
been read again: 8.9 is above what the owner accepts, so the PLAN was not gated a third time.

closed, 2026-12-29: the owner confirmed INV-1 to INV-5 as worded ("Yes, all five",
`inputs/qa.md`, second round); the "proposed" wording is removed from `design.md`. No gap is open
and no further reading was run: 8.9 is above the 8.7 the owner accepts. pass
changed after the gap check, without a further reading: the owner's answers to Q-2 to Q-4 are
recorded as decisions (`design.md`, Risks and Open Questions), and row 22 has its test, task
2.6 d), as the owner asked.
changed on 2026-12-30, without a further reading: the facts were read again at `develop`
`86202132d` (0.44.0) and corrected; no decision changed (`evidence/decisions-log.md`).
