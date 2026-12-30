# Clarity gate of confirm-stored-write

The attack and both gate readings were made by independent readers (`plan-attacker`,
`gate-runner`) on Opus. The owner accepts 8.7 or more for this change (the brief,
`inputs/seeds/brief-2026-12-28.md`).

## Attack, 2026-12-28

Ten counterexamples, each folded into the PLAN before run 1:

1. An existing test asserts today's fault → task 1.2 step 0 removes it and names its successor.
2. A stored commit of one root, overtaken before reading 2, is answered `Conflict` → rows 3 and 7
   of the error matrix corrected, RISK-6.
3. Two timed-out reads double the wait → RISK-1.
4. The hand-written count `NAMES` of the public-surface test → task 1.1, RISK-5.
5. The success measure promised more than the no-gos allow → `proposal.md`, Success measure.
6. "Confirmed by one `ASK`" in the living spec and on `data-flows.adoc` → the added requirement
   names itself the one exception (a MODIFIED copy of the long requirement fails
   `openspec validate --strict`); one sentence on the page, D-5.
7. The page's retry example after `CommitUnconfirmed`, and a sentence of `commits.adoc` → D-5,
   task 1.4.
8. Case d) did not reach the diagnosis → `after=2`.
9. A store fault is also a 401 or a redirect; the HTTP adapter already retries a connection →
   RISK-1.
10. A pytest-bdd step cannot be imported → task 1.3 declares its own.

## Gate

run 1, 2026-12-28, 8.5/10, fail
gaps: (1) INV-1 and INV-2 proposed, not confirmed by the owner; (2) INV-2 without the six write
kinds, no test named for bulk and internal; (3) a repeated remove raises `NotFound`, not
`Conflict`; (4) the error matrix missed the reading that returns false without raising; (5) the
hook assertions of task 1.2 depended on unstated seeding; (6) two generated files missing from
the task file lists; (7) task 1.5 without a decision or a `Reuses:` line; (8) two passages of D-5
read twice.
fixes: gaps 2 to 8 revised in `design.md` and `tasks.md` (row 9, case f, the seeding sentence,
the file lists, D-4 and D-5).

run 1, 2026-12-29, gap check: the reader scored the revised PLAN 9.2/10, pass since the owner closed gap 1 on 2026-12-29 (below); at the reading 7 of the 8 gaps of 8.5/10 were closed and it failed on item 10 alone
(the line above was reworded on 2026-12-30 to one line the roadmap reads; the score, the verdict
and the reading are the same, and no further reading was run)
open: gap 1. The planner may not ask the owner, so it goes to the owner as Open Question 3 of
`design.md`, with the recommendation to confirm both rows; the precondition of `tasks.md` keeps a
builder from starting before the answer.
closed, 2026-12-29: the owner confirmed INV-1 and INV-2 as worded ("Yes", `inputs/qa.md`); the
"proposed" wording is removed from `design.md`. No gap is open and no further reading was run:
9.2 is above the 8.7 the owner accepts. pass
found by the gap check and fixed without a further reading: INV-2 names its test for the
internal path; `proposal.md` no longer says a repeated delete is refused by its version; row 6
and D-3 cover an error that is not a store fault in reading 2.
