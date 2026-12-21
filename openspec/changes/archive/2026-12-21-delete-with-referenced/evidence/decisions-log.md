# Decisions log: delete-with-referenced

## Delivery decisions

- **stage 1 close · D-1 · 2026-12-21: how stage 1 was delivered.**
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
- **D-2 (stage 1 close, 2026-12-21): `develop` was red after `ci-minimal-gate`; fixed here first,
  then taken from `develop`.** Commit `76e06626d` moved every test lane to `nightly.yaml` and
  deleted `generator.yaml`, leaving 12 tests (`test_generator_workflow.py`, `test_lanes.py`,
  `test_ci_workflows.py`, `.test_durations`) asserting the old shape, so `make check-all` could not
  go green. This branch rewrote them (the coordinator's yes) while `develop` landed the same fix
  (`97ac5fe12`); the merge took `develop`'s version, so the branch carries no change to those
  files beyond `test_module_size.py`. Nothing for the `ci-minimal-gate` owner to review here.
