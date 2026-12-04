# Acceptance: safe-defaults-and-green-nightly

**Demo: skipped** by the owner on 2026-12-04, when offered after the merge of PR #789.

The change alters the tenant-creation use case, so the demo was offered: a `POST /{tenant_segment}`
with no setting answering 403; with `tenant_creator_roles=["founder"]`, 403 without the role and 201
with it; then `open_schema_session` refusing a duplicate key. The owner chose to skip it.

Evidence that stands instead (verification, not validation):

- PR #789's CI green on `bf3cf5059`, the merged head: feature tests, both examples, the three
  generator shards and their coverage floor.
- The feature tests of the five `rp-access` scenarios (`tests/feature/test_tenant_creation.py`) and
  "the kit and the factory agree" (`tests/feature/test_schema_sessions.py`).
- The lead's `make check-all` after the fix pass (design.md D-13): 11299 unit and 380 feature tests
  passed.
- The stage checker's verdict: pass.
