# Design: nightly-time-limits

> Derives from: EPIC `nightly-time-limits` (proposal.md, DEC-1 to DEC-3).

## Decisions

- **PD-1 Job limits.** `timeout-minutes: 60` on `unit-shard` and `feature-shard` in `nightly.yaml`.
- **PD-2 Test limit.** `make test-feature-ci` adds `--timeout=300` when `CI` is set. The command line
  wins over `pytest.ini`, and a test's own mark wins over both, so `pytest.ini` stays as it is.
- **PD-3 Named exception.** `test_a_dropped_kit_keeps_no_memory_once_fastapi_caches_are_cleared`
  carries `pytest.mark.timeout(300)`, and `NOT_SLOW_EXCEPTIONS` in `test_timeouts.py` names it.

## Test plan

`tests/unit/tooling/test_ci_workflows.py`: the feature shard's job limit, and that only the nightly
feature lane carries the longer limit per test. The proof of the figures is the nightly on `develop`.
