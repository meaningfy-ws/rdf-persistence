# Acceptance: assignee-release-hardening

- **Demo:** run for the developer on 2026-11-29, after the last build stage and before the merge
  (MEDIUM appetite: offered, and the developer asked for it). **Verdict: accepted**, by the
  developer, 2026-11-29.
- **What was shown:** each signed scenario of the `rp-workflow` and `rp-observability` deltas
  beside the test that proves it (the rows of `tests/audit/scenario-map.csv` this change adds),
  run live on the head rebased on `origin/develop` 089f9e9d: 26 passed. The five scenario test
  files together gave 104 passed (`tests/unit/collaboration/test_assignee_release_service.py`,
  `tests/unit/api/test_assignee_release.py`,
  `tests/unit/collaboration/test_collaboration_assignees.py`, T8 in
  `tests/unit/tenancy/test_migration_runner.py`, `tests/feature/test_assignees.py`).
- **Also shown, not delivered, as decided:** the assign/grants race is documented (DEC-8), there
  is no metric (DEC-6), and a roles-file change or a restore is not released (No-gos). The
  findings under the floor are in `design.md` D-15.
- **Evidence besides the demo:** the stage checker (5 of 5 items met), the review set (D-10,
  D-15), and the gate reports in PR #512.
