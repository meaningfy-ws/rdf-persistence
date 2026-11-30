# Acceptance: value-class-mapping

**Accepted** by the developer, 2026-11-30, with the demo **skipped** ("Skip the demo, enough that
you run it, accept").

The demo would have written a value at a named root, loaded it for an aggregate, committed it and
read it back in a new session. The runs that show the same, on PR #550:

- T10 (`tests/feature/value_class_mapping.feature`, both examples): the round trip through a loaded
  graph on the fake store, in `make check-all` on `51c5d77f` and in CI on the merged head.
- T11 (`tests/integration/store/test_loading.py`): the round trip with two nested blank nodes on
  Fuseki, in `make test-containers` on `bf321be3` (395 passed).
- T1 to T7 and the unchanged mapper tests (T9), last run on the rebased head `319ea896`
  (136 passed) before the merge (`a2e452e6`).
