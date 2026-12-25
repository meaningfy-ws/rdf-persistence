# Clarity gate of listing-query-cost

The PLAN pair (`design.md` and `tasks.md`) was scored by the named agent `gate-runner`, both runs,
after the plan attack was folded in (`decisions-log.md`). Run 2 read only the gaps of run 1. The
scenario sign-off is skipped (rule R-0033).

## Runs

run 1, 2026-12-22, 8.5/10, fail
run 2, 2026-12-22, 9.3/10, pass

Accepted `DEC-` ids: none.

## Run 1 gaps and their fold-in

| # | Gap | Fold-in |
|---|---|---|
| 1 | INV-1, INV-2, INV-3 and INV-5 named no test per write path; INV-3 no file | each row names its file, its test and one step or test per path |
| 2 | `internal` carried a reason | `internal: none` |
| 3 | task 2.4 cited no decision | `D-5`, `D-6` added |
| 4 | tasks 1.3, 1.5, 2.3 and 3.2 over 3 files when tests count | the rule stated (tests count); a test file dropped from 1.3; `collaboration.py` moved to 1.6; 2.3 split (2.3b); the Fuseki case of 3.2 is task 3.2b |
| 5 | task 1.8 held two behaviours | its title states the one behaviour |
| 6 | wrong anchor for `_refusing_among` | `commit_refusals.py:94`, and `aggregate_reads.py:239` for `heads` |
| 7 | "the five paths" undefined | defined above the Invariants table |

## Re-gate after the re-shape to LARGE

The owner's answer "join everything" re-shaped the EPIC (stage 4, `decisions-log.md`); a second
plan attack was folded in, then `gate-runner` scored the whole pair again.

re-gate run 1, 2026-12-22, 9.2/10, pass

Its nine gaps, none blocking, folded in after the run: a Fuseki case for the `head_graph` sample
(task 1.8); the OQ-5 exception in the spec delta, task 4.6 and the proposal's Impact; task
numbers in "Tests moved or rewritten"; two clauses that still waited for answered questions; the
proposal's Impact list; test ids for INV-4 and the unreadable referrer in INV-3's steps; 4.4c
ordered after 4.4b; "D-2's counts"; task 1.7 limited to the stage-1 steps.

Not checked by the re-gate: whether the SPARQL of D-1 to D-3 runs on the fake store and on
Fuseki (tasks 1.3, 1.4, 1.8 and stage 4 test it); most line anchors (tasks 1.1 and 4.1 re-read
them).

## Open at the gate (runs 1 and 2, the MEDIUM plan)

- INV-5's two new unit tests sit in the conditional task 3.2. Folded in after run 2: one line
  under the Invariants table says what INV-5 rests on when 3.2 is not taken.
- OQ-1 (D-2 narrows DEC-2) waits for the owner in the closing round.
- Not checked by the gate: whether the SPARQL of D-1 and D-3 runs on Fuseki (tasks 1.3, 1.4 and
  1.8 test it); the line anchors in `scope_guard.py`, `cursor.py`, `policy.py` and
  `role_permissions.py` (task 1.1 re-reads them).
