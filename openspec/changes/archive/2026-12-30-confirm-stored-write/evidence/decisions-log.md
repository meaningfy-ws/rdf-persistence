# Decisions log of confirm-stored-write

## Shaping and planning

2026-12-28 · shape · shaped and planned in one session from the brief in `inputs/seeds/brief-2026-12-28.md` · the owner's "Plan it" of the same day; building needs a separate yes
2026-12-28 · DEC-2 · planned on the planner's recommendation, no new problem type · the planner could not ask the owner; the question is open in `design.md`, Open Questions 1
2026-12-28 · No-gos · a fault of the update request itself is left out on the planner's recommendation · the same; Open Questions 2
2026-12-28 · INV-1, INV-2 · proposed by the planner, not confirmed by the owner · no invariants answer was available
2026-12-28 · RISK-6 · a wider window for the false conflict of an overtaken commit is accepted on the planner's recommendation · found by the plan attack; the diagnosis is a no-go
2026-12-29 · gate · gap check of run 1: the revised PLAN reads 9.2/10, one gap open (the invariants await the owner) · the owner accepts 8.7 or more; no further reading
2026-12-29 · DEC-2 · confirmed by the owner: "No, keep today's answer" · no problem type of its own on REST, GraphQL and MCP
2026-12-29 · No-gos · confirmed by the owner: "Leave it out" · a fault of the update request itself
2026-12-29 · INV-1, INV-2 · confirmed by the owner as worded: "Yes" · closes gap 1 of gate run 1
2026-12-29 · build · the owner: "Build it"; the stage starts only when the coordinating session releases it, after five small fixes it has queued · `handover.md`
2026-12-29 · closing round · answered
2026-12-30 · refresh · the PLAN read again at `develop` 8d6b51b0a and the fault reproduced there; no decision, scope or interface touched; the five fixes are merged (pull requests 1375, 1379, 1380, 1381, 1382) and the merge of pull request 1337 releases the stage · `tasks.md`, `handover.md`

## Delivery decisions

2026-12-30 · D-6 · `test_a_store_failure_during_the_confirming_ask_propagates_though_the_commit_applied` is removed from `tests/unit/persistence/test_session_transaction.py` · it asserted the fault this change corrects; cases a) and b) of `tests/unit/persistence/test_commit_unconfirmed.py` take its place (`tasks.md` 1.2, step 0) · undo: restore it from `develop`
2026-12-30 · D-7 · the second scenario of `tests/feature/test_confirm_stored_write.py` wakes the relay itself, where the PLAN only waits · an unconfirmed commit wakes nobody and the relay's default interval (5 s) equals the test's time limit; relaying by the interval alone is not exercised · undo: give the test's service a shorter interval
2026-12-30 · D-8 · no `impact` run at stage start; `detect_changes` runs after the last code edit · the PLAN's callers were read again by text at `develop` 8d6b51b0a · undo: run `impact` on `CommitRequest.send` and `_confirmed`
2026-12-30 · D-9 · task 1.4 corrects about 14 false claims on the three pages beyond the sentences of design D-5 (3 in `howto/store-and-read.adoc`, 1 in `architecture/commits.adoc`, about 10 in `architecture/data-flows.adoc`) · moving `:page-checked:` needs the whole page true against the code, and the full check found them false · undo: revert the page edits of task 1.4 other than those of design D-5, and the dates with them
2026-12-30 · D-10 · the scenarios of `tests/feature/confirm_stored_write.feature` are new: the file is the copy of the change's own feature file that `tasks.md` 1.3 asks for · it adds two scenarios and changes none · undo: remove the file with its test module
2026-12-30 · D-11 · the warning of `_settled` logs a string literal, where design D-1 logs the constant `UNCONFIRMED`; the error keeps the constant's exact text, the step and the activity id stay · `tests/unit/package/test_log_calls.py` allows only a literal message (first full gate, red) · undo: none needed
2026-12-30 · D-12 · `Faults` and `RELAY_TIMEOUT` move from `tests/feature/test_testkit_faults.py` to a helper module of `tests/feature/`, which both test modules import, where `tasks.md` 1.3 imports them from the test module · `tests/unit/tooling/test_no_cross_test_imports.py` forbids that import (first full gate, red); no test is changed or removed · undo: none needed
2026-12-30 · D-13 · review of PR #1383, finding C1 (Critical, accepted): `architecture/data-flows.adoc` said that listing tenants reads no access record; it reads every one and keeps those the caller may read · a page correction of D-9 was itself false; fixed in the one fix pass · undo: none needed
2026-12-30 · D-14 · review of PR #1383, three suggestions under the floor: S1, two docstrings that omit `CommitUnconfirmed`, is in follow-up issue #1384; S2, `docs/development/roadmap.html` changes in this stage because it is generated from the ticked tasks, as every stage does; S3, `rdf_persistence/core/domain/exceptions.py` is not an input of the generated manifests, so `design.md` RISK-4 and RISK-5, `inputs/qa.md` S-12, `proposal.md` Impact and `tasks.md` 1.1 are wrong on that point and no later plan should copy it · undo: none needed
2026-12-30 · D-15 · archive · the acceptance is the one of `evidence/acceptance.md`, not taken again. One requirement is added to `openspec/specs/rp-aggregate-store/spec.md`; no architecture record was planned for this change, so none is made present. The scenarios and the delta are moved, not changed: `openspec/changes/confirm-stored-write/features/confirm-stored-write.feature` to `openspec/changes/archive/2026-12-30-confirm-stored-write/features/confirm-stored-write.feature`, and `openspec/changes/confirm-stored-write/specs/rp-aggregate-store/spec.md` to the same path under the archive folder. `proposal.md` is reconciled with what was built (Impact, As delivered). The review cost shows no recall miss and no skip miss · undo: move the folder back and revert the spec
