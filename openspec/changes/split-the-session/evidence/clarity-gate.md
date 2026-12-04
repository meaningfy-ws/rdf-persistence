# Clarity gate of split-the-session

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite LARGE. Acceptance at 8.8 or above (R-0005). At most
two runs; run 2 reads only the gaps run 1 listed.

Run 1 was a fresh read-only reviewer (P-0006: an attack on the PLAN against the code at
`78694b38b`, then the gate). Run 2 was the planner, on run 1's gaps only.

run 1, 2026-12-04, 7.80/10, fail
run 2, 2026-12-04, 8.93/10, pass (planner)
fresh reviewer (lead's), 2026-12-04, 8.33/10, fail; its 4 blockers and 7 gaps folded in once
(below), each checked against the code first; not re-scored (the two-run limit)

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8 | 9 |
| Specificity | 0.20 | 8 | 9 |
| Consistency | 0.15 | 6.5 | 8.5 |
| Structure | 0.15 | 9 | 9 |
| Disambiguation | 0.15 | 7 | 9 |
| Reference clarity | 0.10 | 8 | 9 |
| **Weighted** | | **7.80** | **8.93** |

Minimums for LARGE met in run 1: 8 anti-pattern rows, 17 error-matrix rows, 3 worked examples.
Run 1 failed checklist items 1, 5, 10 and 12; all 13 pass in run 2. Consistency stays at 8.5
because the module sizes in D-1 are estimates; the named fallbacks in D-1 decide what happens
when one is wrong.

## Gaps of run 1 (the attack), folded in once

| # | Severity | Gap (checked in the code) | Fold-in |
|---|---|---|---|
| G1 | blocker | `session_scope | guard_port` as siblings, yet `CommitRules.guards` is typed `WriteGuard`; `Node` (`:539`) unplaced | D-7: `guard_port` below `session_scope`; D-1: `Node` in `guard_port` |
| G2 | blocker | `loaded_graph` reads `READ_GRAPH` (`:1296`), `loaded_graphs` calls `_stored` (`:1309`), both of `aggregate_reads`, a sibling | D-7: `loaded_graphs` above `aggregate_reads | outbox`; D-1: built with the `AggregateReads` |
| G3 | blocker | `_taken_activity` (refusals) calls `_placed_activity` (request), a higher layer | D-1: `placed_activity` on the `Ledger`, read by both |
| G4 | major | `CommitRequest` hands the `Session` to the hook: a fourth type edge | D-7: four named ignores, checked under `TYPE_CHECKING` by D-9 |
| G5 | major | `t._guards` in two tests; `session_module._MARKED` in the perf test | D-1: `_guards` read-only property; D-5: the perf test imports `write_request` |
| G6 | major | the clock row of D-5 needs a fixture change it forbade | D-5: a `ticking` fixture, named and allowed |
| G7 | major | `str(inspect.signature)` prints moved type paths; a property has no signature | D-8: names, kinds, parameters and defaults; no annotations |
| G8 | major | `transaction.py` over 300; `_marker_iri`, `_holds` unplaced | D-1: both to the `Ledger`, `refuse_foreign` and `note_links` too; named fallbacks |
| G9 | minor | `collaboration-layers` and `test_lazy_exports.py` `HEAVY` name only `session` | D-7 and every task: both follow the parts |
| G10 | minor | D-9 fails on `SparqlCatalogue(` in `session.py`, where D-2 built it | D-2: `SessionScope.of` builds it |
| G11 | minor | "15" and "8" members (13 and 7 public); `listings` in neither dataclass | tasks 3.1, 3.2; D-2: `listings` to `AggregateReads` |
| G12 | minor | "the only code that calls the Store" overclaims | the seam names the callers outside the session |
| G13 | minor | tasks 3.1 to 4.3 without test-first or accept; TC-1.2b and TC-4.3b manual | each task has both; the two checks are tests (`test_theme_contracts.py`, D-9) |

No gap accepted as a `DEC-`; none open. Q-1 to Q-5 are settled as (a) by the lead on the
developer's "go ahead, finish"; an overrule re-opens the PLAN (design.md, *Open Questions*).

## Fresh reviewer (lead's), 2026-12-04: 8.33/10, fail

Each item checked in the code at `78694b38b` before the fold-in.

| # | Kind | Finding (verified) | Fold-in |
|---|---|---|---|
| F1 | blocker | `tests/unit/migrations/test_term_models.py:335-337` reads `session.REPLACE`, `REMOVE`, `_DROP_DEPENDENT_RECORDS`; `:241` scans `session` for placeholder dicts | D-5 row; task 1.2 (reads through `write_request`, scan list grows); stage 3 note |
| F2 | blocker | `tests/unit/testkit/test_model_guard.py:76` lists `session.py:GuardContext`; `:151` fails on a stale entry; new dataclasses unlisted | D-5 row; task 2.1 (`guard_port.py:GuardContext`, `SessionScope`, `CommitRules`), task 4.1 (`Ledger`) |
| F3 | blocker | `tests/unit/collaboration/test_private_transaction_pieces.py:15` pins `DEFINED_IN` to `session.py` | D-5 row; DEC-4 allows pinned module paths; task 4.3 |
| F4 | blocker | task 1.1 used `str(inspect.signature)` against D-8; `clock=utc_now` prints an address | task 1.1 follows D-8; callable defaults by `__qualname__` (D-8, TC-1.1a) |
| F5 | gap | `Ledger` constructor unstated | D-1 row `commit_state`: `Ledger(scope, rules, served=, refusing=, marker=)` and what it reads |
| F6 | gap | store callers outside the session missing | the seam lists `migration_runner.py:300`, `iri_policy_guard.py:78`, `:106`, `tenant_sweep.py:114`, `:115`, `:147` |
| F7 | gap | D-9 covered three `Store` methods and a hand list | D-9 and task 2.3: every `Store` method, read from `store.py`; modules read from `session-parts`; an empty contract fails |
| F8 | gap | the spec said `make check-architecture` fails for the four ignored edges | the scenario names the scope test for those |
| F9 | gap | TC-2.2c (one catalogue object) differs from today | recorded in DEC-4 as the one deliberate difference |
| F10 | gap | no risk for tests pinning module paths | RISK-8; task 0.2 greps `tests/` for `session.py` and `services.session` |
| F11 | gap | drift: `Transaction` has 46 methods; 89 test files reach `session` | design Context, proposal Impact and Appetite corrected |

### Fresh re-score, 2026-12-04

The same fresh reviewer re-read the change and checked each fix against the code: **8.93/10**
(actionability 9, specificity 9, consistency 8.5, structure 9, disambiguation 9, reference
clarity 9). No blocker open, none new. Accepted under R-0005 (8.8 or above). The one residual
item, the error-matrix row "A part imports the face at run time", was fixed by the lead: it now
names the scope test for the four ignored edges.
