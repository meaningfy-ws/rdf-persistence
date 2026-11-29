# Hand-over: test-queue-core-slots, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.5 and 1.7), PR #522 (merged by the watch-and-merge command after this
note). MWBv2's `mwb2-test-queue-slots` (its tasks 1.1 to 1.3 and 1.5) waits on its pin to this
PR's merge commit (D-10).

## Decided since the PLAN
D-1 to D-13 (design.md, Delivery decisions; the floor list under *Under the floor*).

## Open
- Task 1.6 (acceptance, the lead, after merge): D-1's reset first (remove
  `~/.cache/meaningfy/pytest.lock` and the remaining old-style `rp-test-<8 hex>` stack once no
  old-version run is live), then the three `@manual` scenarios, recorded in
  `evidence/acceptance.md`.
- Checkouts on an older release still take only `pytest.lock` and no longer exclude new runs
  (D-1): other worktrees should rebase on `develop` after the merge.
- MWBv2: pin this PR's merge commit, `make generate`, run its container lane on workers for the
  first time (watch `test_jobs_containers.py` and `test_hatchet_stack.py`, module-scoped stacks
  that may want an `xdist_group`), its full gates, merge; re-pin to the next release tag later.
- `develop` carried a stale generated fixture (red `check-generated` since #512/#513); this PR
  commits the regenerated output.

## Next
Task 1.6, then the archive (`spec-stewardship`). Read first: `tasks.md` 1.6, `design.md` D-1,
`features/test_queue_core_slots.feature`, `evidence/acceptance.md`.

## Prompt
Act as the team lead. Close openspec/changes/test-queue-core-slots from handover.md: run task
1.6's reset and acceptance on this machine, record it in evidence/acceptance.md, then archive the
change.
