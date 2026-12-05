# Resume note: stage 1, before task 1.6

Written by the lead on 2026-12-05 when the first epic session of stage 1 closed. A fresh session
resumes from here; this note is not the stage 2 hand-over (`handover.md`, written after stage 1
merges).

## Where it stands

- Worktree `.worktrees/scenario-map-1`, branch `feat/scenario-map-from-markers-1`, rebased on
  develop `d91361005` (B4 stage 2). Not pushed. B5 stage 1 (#838) merged since as `a53034197`.
- Tasks 1.1 to 1.5 committed and ticked. Delivery decisions DD-1 to DD-4 and the findings under the
  floor S1 to S3 are in `design.md`; `proposal.md` carries the rolling reconciliation table.
- GitNexus re-indexed this stage (slot from the coordinator); the conftest hook's impact is LOW.
- Review set (P-0005, MEDIUM): one pass of L2 and L3 together, then the checker. CI is ignored for
  now (owner, 2026-12-05): merge on local gates, `make check-all` plus `make check-spec` on the
  rebased branch.

## What waits

1. **The marking go.** The coordinator session `rdf-persistence-6c` gives it once B10 stage 1
   merges (DD-1). It knows the go now goes to whichever session resumes this stage: send it a line
   with the new session's name when you start.
2. **Task 1.6** (the lead's), in order:
   1. `git fetch origin`, then `git rebase origin/develop`; for `tests/audit/scenario-map.csv` and
      `CHANGELOG.md` keep both sides of a conflict. Rebase also on B14 stage 3 if it merged (it edits
      `tests/conftest.py` and the `Makefile`; our conftest change is one import and one call).
   2. `cp tests/audit/scenario-map.csv openspec/changes/scenario-map-from-markers/evidence/scenario-map-before.csv`.
   3. Records: `uv run pytest tests --collect-only -q -p no:randomly -p tests.audit.spec_markers --spec-markers-out temp/spec-markers.json`.
   4. Mark: `uv run python -m tests.audit.mark_from_map tests/audit/scenario-map.csv temp/spec-markers.json .`;
      save its output; read its `part` lists (flagged, and the word not flagged) and the unplaced list.
   5. `make format`, `make lint`, then `make scenario-map`.
   6. Map the tests this stage added, which have no hand row: `tests/unit/tooling/test_spec_markers.py`,
      `tests/unit/tooling/test_mark_from_map.py`, the new and renamed tests of
      `tests/unit/tooling/test_refresh_map.py` and the renamed `refresh-map` test of
      `tests/unit/tooling/test_lanes.py`. Give each a `spec` marker (capability `rp-developer-checks`,
      the requirement its tests serve), then `make scenario-map` again.
   7. M-1 (design.md, *Algorithm*): compare the projections of `evidence/scenario-map-before.csv`
      and the generated map; write the result, the duplicates dropped and the `part` lists to
      `evidence/equivalence.md`. Watch S2 (a level-none row with `part`). Any difference stops the
      stage.
   8. `CHANGELOG.md` entry; commit the marking alone.
3. **Close of the stage:** `make check-all` once in the background; the L2+L3 review and the
   checker (S1 to S3 go to the review); decide the findings, one fix pass, `make check-all` again;
   ask the coordinator for a reindex slot, then `detect_changes`; the PR into develop: its text goes
   to the owner first. The body lists the unplaced tests, the D-8 rule for open branches and DD-4.
   `rdf-persistence-6c` admin-merges. Then `handover.md` for stage 2, which starts on the
   coordinator's go.

## Builder guards (pasted word for word into every brief)

Stop a process by its PID only, never pkill -f or any kill by pattern; never run make test-fast,
make test, make test-changed, make check-all, make test-seed or pytest --testmon by hand; wait for
a long command through its completion notice, never tail --pid, tail -f | grep -m1 or a timeout
around a wait; only the lead runs make generate or uv sync in a shared worktree.
