# Clarity gate of enforcement-in-the-core

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`. Acceptance at 8.8 or above (R-0005). At most two runs; run 2
reads only the gaps run 1 listed.

run 1, 2026-12-04, 8.90/10, pass (planner's own score)
run 2, 2026-12-04, 8.40/10, fail (fresh reviewer, independent of the planner)
fold-in, 2026-12-04: every item of run 2 verified against the code at `78694b38b` and folded in
run 3, 2026-12-04, 8.90/10, accepted under R-0005 (the same fresh reviewer re-scored after the
fold-in, each fix checked against the code: actionability 9, specificity 9, consistency 8.5,
structure 9, disambiguation 8.5, reference clarity 9; no blocker open or new). Two residual
items, by the lead: the hidden-aggregate error row now answers `NotFound` outside the grants and
`Forbidden` under a Prohibition; `require_principal` carrying no agent is a todo in `tasks.md`
§ Open issues, to close before stage 3 ends
once (below); not re-gated (at most two runs). The lead decides whether the folded PLAN goes on.

## Run 1 (planner)

| Criterion | Weight | Score |
|---|---|---|
| Actionability | 0.25 | 9 |
| Specificity | 0.20 | 8.5 |
| Consistency | 0.15 | 9 |
| Structure | 0.15 | 9 |
| Disambiguation | 0.15 | 9 |
| Reference clarity | 0.10 | 9 |
| **Weighted** | | **8.90** |

Before run 1 the planner attacked the PLAN and folded in: no tenant check on `find` (it would
refuse the toolkit's own `find` for callers granted per aggregate); a row for toolkit code reading a
hidden aggregate; a task spawned in a trusted block inherits it.

## Run 2 (fresh reviewer): 8.4, fail. Items and fixes

Each verified against the code before folding; all held.

| # | Item (kind) | Verified | Fix |
|---|---|---|---|
| B1 | A service agent loses its claim: `Authorised` has no `agent`; the kit rebuilds callers at `kit.py:592`, `:796`, `:815` (blocker) | yes: `rp_api_entrypoints.py:218`; the three lines build `VerifiedCaller(principal=…, global_roles=…)` | D-3: `Authorised.agent` (input `model/technical/api/rp_api_entrypoints.yaml:49`, `make generate` guard), `Gate.authorised` copies it, one `ServiceKit.caller_of`; task 1.2 (files, TC-1.2-6), 1.4 (`caller_of` at the three lines), 2.4 TC-2.4-3 (agent through `kit.collaboration`); RISK-10; anti-pattern row; proposal What Changes |
| B2 | `kit.session` (`kit.py:963`) opens unchecked caller sessions (`aggregates_with` `:799`, SSE replay `sse.py:100`) (blocker) | yes, and six more: `router.py:353`, `:377`, `:426`, `:463`, `catalogue_routes.py:97`, `kit.py:770` | D-6: new `ServiceKit.checked_session(caller, access)`; all eight move to it; `kit.py:430` stays system reach; `kit.session` stays public, documented as system reach; 2.4 acceptance `rg` finds only `:430`; TC-2.4-5 to -7; D-8 names the replay |
| B3 | 1.4 misses `reference_collections.py`, `discussion.py`; search only `api/` (blocker) | yes: 5 and 4 rule calls | 1.4 files widened (plus every rule method); acceptance search over `rdf_persistence/`, allowed only in `policy.py` |
| G1 | D-6 undercounts `may_read=` sites | yes: `aggregates.py` 98, 137, 221, 226, 268, 275, 307, 344, 388; `kit.py:740`; `tenancy.py:791` (from `router.py:857-862` through `Tenancy.rename`) | D-6: a before → after table of every site; signature changes listed (`Aggregates._replace_class`, `_transformed`, `create`, `replace`, `remove`, `write_all`, `_plan`, `remove_with_files`: `may_read` → `guard`; `Tenancy.rename`, `_relabel_root` gain `guard`); 2.4 lists them; proposal marks the API-kit change BREAKING |
| G2 | Observers run on the committing session and would be refused | yes: `MessageBus.publish` `messagebus.py:192-215` builds `Work(session, …)` | Decided: observers run in `trusted("observe")` (system-like reach, as today); DEC-4 corrected (logged in the proposal); D-6; tooling test allows `messagebus.py`; error row; TC-2.4-4; RISK-9; rp-access requirement sentence |
| G3 | IRI policy guard store path missing from system reach | yes: `iri_policy_guard.py:78`, `:106` | added to D-6's system-reach list, with B4's other outside paths |
| G4 | `release_unreadable` under both trusted and system reach | yes | system reach only (it runs in `release_assignees`' system session); removed from the trusted verbs in D-6, DEC-4 and the rp-access requirement |
| G5 | Error row "reads a hidden aggregate" answered two ways | yes | one answer: `Forbidden` (a checked session opens only after the tenant check, so only a Prohibition of `read` hides an aggregate in scope) |
| G6 | 2.3 without TC table; TC-2.2-6 vague; 2.5 headings not ids | yes | TC-2.3-1 to -8; TC-2.2-6 a concrete two-task input; 2.5 scenario ids SC-A1 to SC-A5, SC-S1, SC-V1, SC-V2 (and the owners of SC-A6 to -A10, SC-E1 to -E3, SC-V3) |
| G7 | LARGE needs 3 worked examples | yes (2) | third: an agent through a collaboration, a bus handler and an observer (design § Algorithm) |
| G8 | RISK rows for observer writes and the dropped agent | yes | RISK-9, RISK-10 |
| F1 | `guard_port.py` is B4's planned layout | yes: `WriteGuard` at `persistence/services/session.py:583`, implemented in `collaboration/services/write_guards.py` | Context names both, "in `guard_port.py` after B4's stage 2" |
| F2 | `Session.may_read` is not unused | yes: property `session.py:692`, used at `:1462` and `aggregate_validators.py:367` | Context corrected (handed on to stay blind, never to refuse) |
| F3 | Release line numbers | yes: `release_assignees` `kit.py:822`, `release_assignees_everywhere` `:895` | D-6 corrected (their sessions at `:846`, `:936`) |

Also corrected while folding: RISK-6 named task 3.4 for the token check; it is 3.2.

No accepted `DEC-` below 8.8. Scenario sign-off by the developer is pending (the lead's).
