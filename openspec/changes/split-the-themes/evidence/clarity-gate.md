# Clarity gate of split-the-themes

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite VERY LARGE. Pass at 9/10 or above (the owner's
instruction, 2026-12-05). At most two runs; run 2 reads only the gaps run 1 listed. Who ran each:
P-0006, a fresh read-only reviewer who did not write the PLAN.

## The attack (before the gate)

A fresh read-only agent tried to break the PLAN against the code at `e15eea4bd` (2026-12-05). Its
18 findings, each checked against the code by the planner before folding:

| # | Severity | Finding | Fold-in |
|---|---|---|---|
| 1 | blocker | `test_log_calls.py:11`, `:60-73` refuses any module-level logger but `log = logging.getLogger(__name__)`; D-1.6's logger constants fail it | D-1.6: the face's `log` injected into parts; `test_log_calls.py` checks `self._log` calls (tasks.md "Loggers"); RISK-10 (B4, B6 prescribe the same constant) |
| 2 | major | `uuid4` is also called at `layout.py:69`, `session.py:1336`, `:1394` and three testkit modules; a `"urn:uuid:"` substring hits generated code and docstrings | D-12: the allow-list a table of kinds of id, `generated/` and `testkit/` excluded, constants only; D-8: `iris.activity_uuid(new_activity_id())` |
| 3 | major | stage 4a edits `kit.py:358`, `router.py`, `openapi.py` (B6 stages 2, 3) and `aggregates.py` (B14 stage 2) | waits added (D-5, proposal, README, tasks) |
| 4 | major | stage 4b edits `sse.py:32` (B6 stage 3) | wait added |
| 5 | major | after B10, `sparql.py`, `vocabulary.py`, `layout.py` are manifest inputs; tasks 3.4 and 5.5 lacked the own-worktree guard | D-13, tasks 3.4, 5.5 and the preamble; stage 4b waits for B10 |
| 6 | major | five planned EPICs (B8, B9, B11, B12, B13) edit the same modules | D-14: "in flight" read as in delivery; RISK-9 |
| 7 | major | `TenantRouting(get=records.get)` and records filling the routing cache form a cycle | D-3: `store_name_of`, `store_of` stay on the face; records get `remember`; worked example rewritten |
| 8 | major | the `Tenancy` face cannot fit 280 lines (31 public members) | D-3 estimate 290 to 340; A-1 to the owner (the public `records` part, CC-ISP) with a measured ceiling until the bundle PR |
| 9 | major | `select` and `reader` differ in signature between registries; tests call `WriteTransformers.select("Magazine")` | D-7: the base holds only what is shared; each subtype keeps its `select`, `reader`; `RootRuleRegistry`; no call site changes; TC-4.5c |
| 10 | minor | `rule_registry` needs `Reader` and `_ignore` above it | D-5: `ignore` moves to `aggregate_reader`; D-7: `rule_registry` above `aggregate_reader` |
| 11 | minor | `rule_runs`, `write_transformers` import their face | D-5: `rule_types.py` below them |
| 12 | minor | a part on its face's `|` row is independent of it | D-11: a row of its own directly below |
| 13 | major | the kit passes `schema_invariants(...)`, which carries `keys`; the `ValueError` would refuse it | D-9: equal keys accepted; TC-2.5f; the spec scenario |
| 14 | minor | B4's `CommitRules` holds the same four fields | RISK-8, an open issue |
| 15 | minor | `test_iris_policy.py:216` reads `iris._reserved` | D-10 row |
| 16 | minor | `tests/scene.py:91` assigns `_rules`; B5 may add a holder | D-10: named at stage start |
| 17 | minor | the allow-list named stage-3 modules; `commit_state.py` near 300 | D-12 names "the iris module holding `draw_id`"; D-8 names B4's fallback |
| 18 | minor | compiling the patterns at construction moves error timing | D-4: `cached_property` kept |

## Runs

run 1, 2026-12-05, 8.58/10, fail (fresh reviewer)
run 2, 2026-12-05, 9.23/10, pass (the same fresh reviewer, run 1's gaps only)

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 9 | 9.5 |
| Specificity | 0.20 | 9 | 9.5 |
| Consistency | 0.15 | 7.5 | 9 |
| Structure | 0.15 | 8.5 | 8.5 |
| Disambiguation | 0.15 | 8.5 | 9.5 |
| Reference clarity | 0.10 | 8.5 | 9 |

Run 2: gaps 1, 3, 4, 6, 7, 9, 11 to 16 closed; 2, 8, 10 partly closed; 5 open by choice (to the
owner). Item 12 still failed on six tasks without a `design.md#d-n` link. Two new minor gaps: N1
(the `__all__` scenario never applies to a library face, none defines `__all__`) and N2
(`ID_PREFIX`'s importer not repointed). After run 2 the planner closed N1 (the scenario says
review holds faces without `__all__`), N2 (the importer named in D-8 and task 5.5) and the six
links; not re-scored (the two-run limit).

Checklist items 10 (test cases placed) and 12 (deep links) failed; 11 passed. About 35
references spot-checked against the code, almost all exact. Minimums for VERY LARGE met: 12
anti-pattern rows, 26 error-matrix rows, 4 worked examples.

### Gaps of run 1, folded in

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| 1 | major | the rp-messages spec allowed fewer kinds of UUID than D-12's table | the spec lists every kind and the exclusions |
| 2 | major | "a moved name at its old deep path" claimed an `ImportError` that a face's own import prevents | the scenario is "a face does not list a moved name"; D-12's face test checks `__all__` |
| 3 | major | `check_no_cycle` takes `_CollectionCheck`, mapped above it | `CollectionCheck` to `nesting_walk.py`; `HAND_WRITTEN` row |
| 4 | major | A-1 undecided | the owner's Q-19: DEC-17 (`tenancy.records`); TC-2.5g |
| 5 | minor | design.md 56 KB against a 24 KB budget | not folded: the maps stay in design.md (the precedent PLAN overran 2x); accepted by the owner, 2026-12-05 ([signoff.md](signoff.md)) |
| 6 | minor | `ensure_application_database`, `_routed_session` unmapped; renames unmarked | D-3 note |
| 7 | minor | "15 parameters" | 14 |
| 8 | minor | `_PROVISIONAL_PREFIX`, `ID_PREFIX` left to the builder | decided in D-8 |
| 9 | minor | no test for "ids are unchanged" | TC-5.5f |
| 10 | minor | tasks lacked `design.md#d-n` links | added |
| 11 | minor | stale lines (`.importlinter:156`, `:269`, `fake_session :532`) | corrected |
| 12 | minor | DEC-7 and D-1 fallbacks differed | DEC-7: first sentence |
| 13 | minor | D-1.4 named a `TYPE_CHECKING` exception D-11 lacks | D-1.4: none |
| 14 | minor | `comment_visibility` under 60 lines after D-8 | kept: a concept tests import on their own (D-1.3) |
| 15 | minor | "three rounds" | four rounds and the gate's question |
| 16 | minor | 6.1's Grep had no pattern | the pattern given |
