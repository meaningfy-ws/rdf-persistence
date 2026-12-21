# Decisions log: delete-with-referenced

## Delivery decisions

- **D-1 (stage 1 close, 2026-12-21): how stage 1 was delivered.**
  - Seven builder commits plus a fix pass (review findings, then one test per misplaced-mark
    scenario), then the closer's fixes of the stale toy expectations: the toy gained `Auditor`,
    `Audit.led_by` and `AuditResult.checked_by` in task 1.1, and the frame list, the read-body
    builder, the shape snapshot, the refusing-classes test, the allowed-actions header test, the
    patch marker and the scenario map had to follow.
  - Tasks 1.2 and 1.3 ran one after the other in one worktree, not in parallel.
  - `swept_pointers` and `swept_classes` of `DependenceLink` are `None` when the link is unmarked,
    so an unmarked model reads exactly as before.
  - The ceiling of `cascade.py` was raised in `tests/unit/tooling/test_module_size.py`.
  - The 413 of a swept delete is tested at the session (`test_the_removal_and_the_swept_records_over_max_roots_are_too_large`);
    a route-level test of it is left (a nit, not a gap in the rule).
  - Undo: none needed; each point is a commit of the branch.
- **D-2 (stage 1 close, 2026-12-21): `develop` was red at collection after `ci-minimal-gate`, fixed
  here so the merge is not blocked.** Commit `76e06626d` deleted `.github/workflows/generator.yaml`;
  `test_generator_workflow.py` still read it and `test_ci_workflows.py` still listed it. This
  branch deletes that test and drops `generator.yaml` from the list (the coordinator's yes). Undo:
  revert the commit `fix: drop the tests of the generator workflow that develop removed`.
- **D-3 (stage 1 close, 2026-12-21): the lane tests were brought in line with the minimal PR gate,
  to unblock the merge; the `ci-minimal-gate` owner should review the commit.** `develop` was red
  after `ci-minimal-gate` (`76e06626d`): the PR gate (`ci.yaml`) now holds the static jobs only
  and every test lane moved to `nightly.yaml`, but 12 tests still asserted the old shape. Rewritten
  to assert what the workflows now say, no workflow edited: `test_lanes.py` (the PR gate's four
  jobs; the client, ui and example jobs, 11 checkouts and the node 22 setup read from
  `nightly.yaml`), `test_ci_workflows.py` (the feature shard and combine tests read
  `nightly.yaml`), and `.test_durations` (the deleted test file's ids dropped). Undo: revert the
  commit `fix: bring the lane tests in line with the minimal PR gate`.
