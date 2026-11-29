# Acceptance: test-time-cuts

**Skipped** by the developer, 2026-11-28 ("skip demo"), during the epic session.

The demo in `tasks.md` (two fresh worktrees on one develop commit: seed and store, then reuse in
seconds; a generator change's `make test-changed` runs no `test-fast`; a wide single-process run
stops with the hint) was not run. Its cost is one full seed, about 13 minutes of queue. Each
observation is covered by unit tests TC-1, TC-2, TC-3, TC-5 and TC-6, and by `make check-all`
before the PR.
