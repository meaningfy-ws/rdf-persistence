<!-- Parents: openspec/specs/rp-developer-checks, requirement "A test cannot hang the checks". -->

# EPIC: the nightly has time to finish on a slow runner

## Appetite

**TINY.** Four figures, in the workflow, the Makefile and the one requirement that states them.

## Why

The nightly of 2026-12-30 could not finish. Its runners were slower than the days before, and the
limits left no room: unit shards were cancelled at 30 minutes with 78 to 95 % of their tests run, and
feature tests that were still working were stopped at 120 s. A cancelled lane proves nothing, so a
release waits on it. The coordinator of release 0.44.0 decided to raise the limits and to
amend the requirement with them.

Measured in the hand-run nightlies 52782080354 and 52788659918:

| What | Longest measured | Limit before | Limit now |
|---|---|---|---|
| Unit shard | cancelled at 30 min with 78 % run, so about 39 min | 30 min | 60 min |
| Feature shard | 29.7 min | 30 min | 60 min |
| Generator job | 28 min | 45 min | 45 min |
| Feature test | 128 s passed; two stopped at 120 s | 120 s | 300 s, nightly only |

## Solution outline

The unit and feature shards get a longer job limit. The nightly feature lane passes its own limit per
test to pytest; every other run keeps the one in `pytest.ini`.

## Key decisions

- **DEC-1:** the nightly unit and feature shards stop after 60 minutes, since the speed of the
  runners differs by up to 50 %. The generator job keeps its 45.
- **DEC-2:** a feature test stops after 300 s in the nightly, and after 120 s everywhere else.
- **DEC-3:** the unit test that traces every allocation stops after 300 s. The nightly 52798350524
  stopped it at 120 s. The tooling test names it as an exception, since the mark `slow` would take it
  out of the nightly.

## Rabbit-holes

- Making the parity tests faster: a change of its own.

## No-gos

- No test is skipped, retried or given a weaker assertion.
- The 120 s of `pytest.ini` and the 30 minutes of every other CI job do not change. The rules for a
  test's own timeout mark gain one named exception (DEC-3) and nothing else.

---

## What Changes

- The nightly unit and feature shards stop after 60 minutes instead of 30.
- A feature test in the nightly stops after 300 s instead of 120 s.
- One named unit test stops after 300 s instead of 120 s.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-developer-checks`: the requirement "A test cannot hang the checks" states the new limits.

## Impact

`.github/workflows/nightly.yaml`, `Makefile` (`test-feature-ci`), `tests/unit/tooling/test_ci_workflows.py`,
`tests/unit/tooling/test_timeouts.py`, `tests/unit/testkit/test_memory.py` and the page on testing. No change to the package.
