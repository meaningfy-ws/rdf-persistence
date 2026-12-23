# Decisions log: oversized-modules

## Shaping and planning

- 2026-12-21 · DEC-1 to DEC-7 · shaped from the owner's request of 2026-12-20 · the pattern is `split-the-themes`; the maps are read from `14f0666a7`
- 2026-12-21 · DEC-4 · the layer move of #818 stays out · different package and mechanism, no shared file; `generator-layers` was cut by the economy pass and archived 2026-12-20
- 2026-12-21 · DEC-8 · HIGH or CRITICAL `impact` on a move PR pre-approved · GitNexus: `Session` CRITICAL (130), `ServiceKit` CRITICAL (42), `Aggregates` MEDIUM (13), `problem_of` LOW (4), on an index 258 commits behind
- 2026-12-22 · DEC-9 (was OQ-1) · `Session` takes the outbox break: `session.outbox` public, the outbox delegates dropped, a `feat!` · owner took the planner's recommendation B; also the owner's pre-approval of this `feat!`
- 2026-12-22 · DEC-10 (was OQ-2) · `ServiceKit` stays listed at its measured count, no break; a later EPIC · owner took the recommendation A
- 2026-12-22 · DEC-11 (was OQ-3) · appetite MEDIUM · owner took the planner's reading
- 2026-12-22 · re-shape DEC-6 · `service.py` leaves the EPIC: 301 → 300 lines, out of `CEILINGS` by `public-faces` stage 2 (#1177); stage 1 now three modules, task 1.4 removed, tasks renumbered · the freeze allows a logged re-shape when the bet's premise is gone
- 2026-12-22 · re-read on `17cbe10a5` · `model-extension` and `split-the-themes` archived; `session.py` 685 → 698 (`Session.history`), `aggregates.py` 563 → 548; every other row within 15 lines · D-8
- 2026-12-22 · DEC-9 scope · the eighth outbox delegate, `Session.history` (added by `model-extension` 2.1, one caller, `Collaboration.history`), goes with the group; the planner's reading of the owner's answer, not the owner's words · without it `Session` lands near 300; the PR review is where the owner can object
- 2026-12-22 · D-9, tasks 0.1, 3.4, 3.5, 4.3 · PLAN follows the answers: stage 3 is two PRs (move, then break); task 4.4 removed; RISK-5 now the outbox break · DEC-9, DEC-10
- 2026-12-22 · cross-check 2026-12-22: 1 clash (`public-faces`: `kit.py`, `kit_arguments.py`, `api/__init__.py`; `service.py` no longer ours); fixed in proposal.md Impact and design.md RISK-2 (second to land rebases; D-8 re-reads)
- 2026-12-22 · attack 1 (fresh `plan-attacker`, 9 findings, 2 blockers) · folded: `Session` after the break measures about 325, not 285 (the floor counted one-line docstrings; D-4 now uses first-sentence trim); callers of the eight delegates widened (`event_stream`, `sse`, `activity_reads`, tests, six pages) and the break split into tasks 3.5 to 3.8; `_EXPLAINED` and `_REFUSAL_STATUSES` stay in `problems.py`; 59 uses in 11 files, not 14 import lines; D-3 names and ranges corrected (`_Planned` pin); `open_session` importers and the layers-chain row added; stage order stated; an order test added to task 2.1 · D-4, D-9
- 2026-12-22 · OQ-4 · open: `Session` lands at about 325 after the break; default A (stay listed at the measured count), recommendation A · not asked of the owner by the planner; the PLAN is complete under the default
- 2026-12-22 · re-read history (moved out of the shaped files) · the PLAN was first read on `14f0666a7` (2026-12-21) and re-read on `17cbe10a5` (2026-12-22) after `model-extension`, `split-the-themes` and `public-faces` stage 2 landed; `service.py` left the EPIC (DEC-6); `session.py` gained `Session.history` (698 lines) · DEC-6
- 2026-12-22 · gate run 1 8.3/10 fail, ten gaps; folded: invariants stated as `None: <why>` (the EPIC writes no data, so no INV rows to confirm), numbers aligned (problems 285, `Aggregates` 250, five PRs), measurement moved to `evidence/measurement.md`, grep lists bounded by the task's done-when, error matrix gained a "found by" column and a RISK-4 row, scenario proofs added to the tasks preface · run 2 inline 9/10 pass (see `clarity-gate.md`)
- 2026-12-22 · DEC-12 · `session.py` stays listed at its measured count (was OQ-4, answer A) · owner-delegated: the owner's delegate (mail `msg_17a6a1b1d285`) decided by the planner's recommendation
- 2026-12-22 · DEC-13 · `Session.history` is the eighth outbox delegate of the DEC-9 break; its one library caller is `Collaboration.history`, named in task 3.5 · owner-delegated, same mail, same basis
- 2026-12-22 · closing round · answered: DEC-9 to DEC-11 by the owner, DEC-12 and DEC-13 by the owner's delegate; no question open

## Delivery decisions

- 2026-12-23 · D-1 (stage 1) · one builder did tasks 1.1 to 1.5's file parts, one commit · the tasks share the two pin files; undo: none needed
- 2026-12-23 · D-2 (stage 1) · the full gates run once, after the review and any fix pass, not before the PR · the machine is heavily loaded and the order is one run; reviewers read the task gate; undo: run `make check-all` before review from stage 2
- 2026-12-23 · D-3 (stage 1) · branch `feat/oversized-modules-1`, not `feature/oversized-modules` · the coordinator named it; undo: rename at stage 2
- 2026-12-23 · D-4 (stage 1) · no reindex at stage start, one before the gate · a move only, impact lines already in `tasks.md`
- 2026-12-23 · D-5 (stage 1) · accepted the builder's deviations: `TAKES_A_KEY` in `route_doc_constants.py`, private `_policy_of` in `kit_wiring.py`, no second `Documents` face case (`test_api_faces.py` holds it); it ran `uv sync` in a worktree with no `.venv` (T1: no other session used it; the full gates cover the head)
- 2026-12-23 · D-6 (stage 1) · review of `49eee8018`: no Critical; four Warnings rejected under the floor, kept here (no follow-up issue opened) · undo: fix them in a later stage
  - `howto/enforce-access-on-a-new-surface.adoc:60` still names `problems.py` for `ERROR_KINDS` and `kind_of`, now in `problem_kinds.py`
  - `test_module_size.py:176` `test_g4` marks a size-guard scenario that only the last stage can prove, and its marker replaces the module's
  - `test_api_parts.py:180` marks "a part imports its face" but checks only imports of `kit`; `make check-architecture` is the proof
  - `file_openapi.py:91`, `:128`, `:148` still spell out the pair `TAKES_A_KEY` names
- 2026-12-23 · D-7 (stage 1) · checker: pass, 0 findings; `detect_changes` CRITICAL over the 33 planned files, pre-approved for a move PR (DEC-8)
- 2026-12-23 · D-10 · stage 2: one builder did tasks 2.1 to 2.3, one commit · they edit the same face and pin files; undo: none needed
- 2026-12-23 · D-11 · stage 2: one reindex, after the build; the full gates run once, after the review and the checker, on the head commit (one run started beside the review was stopped) · any file but the hand-over note changing after a run voids it; undo: none needed
- 2026-12-23 · D-12 · stage 2: task 2.1 says a stale `replace` raises `Conflict` before any transform; the unmoved code runs the transform and the commit raises `Conflict`. The order test pins the code · DEC-3 holds behaviour in place; undo: change the behaviour in its own change and the test with it
- 2026-12-23 · D-13 · stage 2: accepted the builder's deviations: `_mark_conflicting` in `write_planning.py` (complexity gate), `ruff.toml` `PLR0913` entries for the new modules; `:page-checked:` not moved on the two pages where only method names changed · undo: move the dates after a whole-page check
- 2026-12-23 · D-14 · stage 2: review of `187a24ecf`: no Critical; two Warnings rejected under the floor, kept here (no follow-up issue opened) · undo: fix them in a later stage
  - `test_batch_refactor_attack.py:1` and `:85` docstrings still name `_replacement`, now `StoredClasses.replacement`
  - `test_oversized_faces.py`: the parts-members test and the call-order test are marked "a face keeps its members", which neither checks
- 2026-12-23 · D-15 · stage 2: checker: pass, 0 findings; `detect_changes` HIGH, only the split's own symbols and `write_all` flows, pre-approved for a move PR (DEC-8)
- 2026-12-23 · D-16 · stage 3: task 3.3 is trimmed where the part had room; `session.py` measures 538, not D-4's about 370, and about 490 after the break, not 325. `aggregate_reads.py` (297) and `transaction.py` (296) cannot take the later sentences of 12 delegates (D-1.1) within 300 lines, and splitting a part is outside the PLAN. `session.py` stays listed at its measured count, as DEC-12 has it · undo: a later change splits `aggregate_reads.py` and finishes the trim
- 2026-12-23 · D-17 · stage 3: one builder did tasks 3.1 to 3.3, one commit; one reindex, at stage start; review and checker before the one full-gates run, as D-11 · undo: none needed
- 2026-12-23 · D-18 · stage 3 move: review of `edb69ffd3`: no Critical. Fixed by the builder, as slips of its own tasks: a misplaced `readable` sentence in `Transaction.remove` (D-1.1) and two unrelated `.importlinter` rows it had changed. The third Warning (checked methods not listed) is closed in `tasks.md` · undo: none needed
- 2026-12-23 · D-19 · stage 3 break: `session.py` measures 493, listed at that count (DEC-12). The face test that counted 40 members counts 33 and is renamed to say so. `assignments.py` and `transitions.py` also pass `session.outbox` to `activities_about`. `:page-checked:` not moved on the edited pages, none checked whole · undo: move the dates after a whole-page check
- 2026-12-23 · D-20 · stage 3 break: review of `08446e146`: no Critical. Fixed, as a slip of task 3.6 (an edited test proves what it proved): the public-owners guard now covers `Outbox`. Rejected under the floor, kept here: the API reference shows `Session.outbox` but no longer lists the eight signatures (the CHANGELOG and the upgrade note name them) · undo: give `Outbox` a reference entry in a later change
