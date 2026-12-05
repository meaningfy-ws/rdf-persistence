# Hand-over: split-the-session, after stage 4

## Done
Stage 4 "the transaction" (tasks 4.1 to 4.5), branch `refactor/split-the-session-stage-4`, PR #849
into `develop`. Four parts hold the last rows of D-1: `commit_state.py` (`Ledger`, `Ledger.of`,
`refuse_foreign`), `commit_refusals.py` (`CommitRefusals`), `commit_request.py` (`CommitRequest`,
B5's commit point `send`), `transaction.py` (`Transaction`). `session.py` holds only `Session` and
`open_session`: 1,438 → 626 lines (ceiling 626); every D-1 module at most 300 (`transaction.py`
293, `commit_state.py` 282). No private name crosses between the parts (DD-10, proof run).
CHANGELOG *Unreleased* lists every deep path that left `session.py`, stages 1 to 3's missed ones
included. Docs: `architecture/{index,data-flows,api}.adoc`.

Gates: `make check-all` green on `49e480ec8` (unit 11,624, feature 382, generator 2,798, spec
44/44); `make test-containers` 426 passed, 1 load-induced timeout (`test_activity_cost.py`, green
alone in 61 s). Rebased on `b73c20ce8` (0.33.0, B10 stage 2 #847): `make install`, the map
regenerated with no change, `make check-all` and `make check-spec` re-run (below). Review: the epic's full set once (P-0005) — `L1: 0/0/0`, `L2: 0/3/3`, `L3: 0/1/3`,
`L4+L5: 0/5/6` (critical/warning/suggestion); checker stage 4 pass, 0 findings. Lead-fixed: L2-W1,
L2-W3, L2-S4, L45-W5, L45-S10; the rest under the floor (design.md "Epic review after stage 4").
GitNexus `detect_changes` on `edd9b99f6`: CRITICAL (87 symbols, 37 files, 676 flows), the
expected reach of the move, accepted under Q-5 (a). `make check-all` on the rebased
`edd9b99f6`: green (unit 11,624, feature 382, generator 2,823); `make check-spec` 44/44.

The same review set covered enforcement-in-the-core stage 1 (#838, #845; its DD-8): its findings
are in `openspec/changes/enforcement-in-the-core/evidence/stage-1-review.md`, for that change's
lead, with one Critical (tenant creation ignores the agent's ceiling, `kit.py:622`), verified.
The owner decided (2026-12-05): it is the next task of enforcement-in-the-core, before its stage
2; the coordinator passes it to that change's lead.

## Decided since the PLAN
DD-10 (the parts' private names made public), DD-11 (stage-4 impact), DD-12 (`placed_activity()`
without arguments; `remove_read` injected; the `BLE001` noqa), DD-13 (`transaction.py`'s three
extra cuts), DD-14 (`collaboration-layers`' four ignores; `Session._log`).

## Open
- Task 4.6, after this PR merges (lead, through the owner; nothing sent without consent):
  hand design.md's "The seam for B5" to the B5 planner (it now cites `CommitRequest.send`); tell
  the first consumer's owner the moved deep paths (the CHANGELOG list) and this change id (D-12);
  open the follow-up issues of tasks.md's open issues, two of them new from the epic review
  ("The transaction's hold on the session", "Tidy the session's parts").
- Then the close: the acceptance verdict (`epic-delivery`, the demo offered: a pure split, so
  likely skipped, `evidence/acceptance.md`), docs owed (`evidence/docs-owed.md`: none expected
  beyond 4.4), the archive (`spec-stewardship`: merge the two spec deltas into
  `rp-package-boundaries` and `rp-aggregate-store`); every task box ticked or struck (P-0057).
- `check-map` did not flag the two unmapped ADDED scenarios of an in-flight change (L2-W1 found
  them): a note for `scenario-map-from-markers` stage 2.

## Next: the close of split-the-session
1. After this PR merges: a session on `develop` (worktree `.worktrees/split-the-session-close`),
   `make install`.
2. Task 4.6 as above, each message shown to the owner first.
3. Acceptance, docs owed, reconcile `proposal.md`'s table (stage 4's PR number), archive.
