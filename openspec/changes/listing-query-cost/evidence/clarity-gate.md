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

## Open at the gate

- INV-5's two new unit tests sit in the conditional task 3.2. Folded in after run 2: one line
  under the Invariants table says what INV-5 rests on when 3.2 is not taken.
- OQ-1 (D-2 narrows DEC-2) waits for the owner in the closing round.
- Not checked by the gate: whether the SPARQL of D-1 and D-3 runs on Fuseki (tasks 1.3, 1.4 and
  1.8 test it); the line anchors in `scope_guard.py`, `cursor.py`, `policy.py` and
  `role_permissions.py` (task 1.1 re-reads them).
