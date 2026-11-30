EPIC: test-tooling-hygiene (proposal.md, #505, #506). Decisions: DEC-1, design.md PD-1 to PD-4.

## 1. One stage — branch `fix/test-tooling-hygiene`, one PR

- [x] 1.1 **generator unit: the freshness plugin's project generated before pytester** — PD-1,
  TC-1. Red first: the issue's command (`-n0`, two tests) errors; then the session fixture in
  `tests/generator/unit/test_freshness_plugin.py`. Accept: the file passes with `-n0` and
  `-n 4 --dist loadgroup`.
- [x] 1.2 **unit: seed cache housekeeping** — PD-2, PD-3, TC-2 to TC-5. Tests first in
  `tests/unit/testkit/test_selection_data.py`, then `rdf_persistence/testkit/selection_data.py`.
  Accept: the tests failed before the fix (TC-5 excepted, D-5) and pass after.
- [x] 1.3 **generator unit: one inverse of `recorded_path`** — PD-4, TC-6. Test first in
  `tests/generator/unit/test_freshness.py`, then `resolve_recorded` in
  `rdf_persistence_generation/manifest.py`, used by `testkit/freshness.py`; `make generate`.
  Accept: the test failed before and passes after; task gate green.
- [ ] 1.4 **owner** — `make check-all`; one review pass (TINY); PR into `develop` closing #505
  and #506; merged on green CI. The change is archived with the fixes, so this task stays open in
  the archive until the PR merges.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [ ] 1.4

## Verification

The three test files pass alone (the plugin file with `-n0` and `-n 4`); `make test-changed
check-quality` green.
