# MWB2's strict xfail against this branch (task 1.9)

2026-11-28, run once by a subagent of the lead, on a local clone of MWB2; MWB2 itself untouched.

- MWB2 `develop` at `5531cd4`, cloned; rdf-persistence branch `feat/collection-members-route` at
  `ff3d14a6`, installed over the clone's v0.18.0 (`uv pip install --no-deps`, run with `--no-sync`).
- The consumer's freshness check needed a regenerate first (the branch adds `MemberPage` to the
  served models): its two `make generate` steps ran in the clone only.
- `pytest tests/feature/test_collections.py::test_reading_deeply_lists_the_files_of_both`:
  `FAILED [XPASS(strict)] the deep read is not served yet: meaningfy-ws/rdf-persistence#419` —
  the strict xfail now fails, as wanted.
- The same with `--runxfail`: passed.

Follow-up in MWB2 (its own change, v2-03-collection-nesting, after the release that carries this):
remove the strict xfail, and run `make generate` on the toolkit upgrade.
