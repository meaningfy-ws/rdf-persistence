<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of faster-tests-and-ci-lanes

The shaping brief of 2026-12-04 (lead, B3 to B5) and the backlog row it points to. The EPIC
(`proposal.md`) is the shaped truth; this file only says where the seed came from.

## The backlog row

`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
wave 2, row **B3 Faster tests and CI lanes**, appetite MEDIUM, approved by the owner on 2026-12-04:

> set-up, not redundancy, is the cost; every later EPIC runs these tests

- Findings: F-P7-001, -002, -003, -004, -006 to -009, -011, -021; F-P0-008, -009, -011, -012,
  -017; F-P2-003, -008, -010, -017, -019; F-P1A-026.
- MWBv2 cost: low (test-only; the test fixture may change).
- Depends on: B1 (`safe-defaults-and-green-nightly`, the nightly green first).
- Open questions carried: Q-10 to Q-15, Q-18.

## The evidence the row rests on

- `analysis/p7-maintainability-tests.md` §§ 1, 3.4 to 3.7 (reductions R-1 to R-7), § 5 (run
  strategy S1 to S8), § 6 (findings F-P7-001 to F-P7-021).
- `analysis/p0-baseline.md` metric 8 (F-P0-008 to F-P0-012, F-P0-017).
- `analysis/p2-history.md` (F-P2-003, F-P2-008, F-P2-010, F-P2-017, F-P2-019).
- `analysis/p1-code-library.md` F-P1A-026 (the conformance suites).

## The lead's brief, specific to B3

- Load `test-suite-care` and `test-strategy`; start from R-1 (a shared service fixture), R-2, R-5,
  R-7 and S3 (durations).
- Guarantee: no specified feature loses its test; every reduction maps tests to the scenarios they
  serve.
- No test lane is run while shaping; figures come from recorded data, and an unmeasured figure is
  said to be one.
- A measurable target with a baseline from recorded data, and how delivery measures it.
- B4 (split the session) and B5 (enforcement in the core) follow and will change many tests: say
  what the fixtures must offer them.
- B1 already puts the generator lane on PRs in 3 shards with timeouts and one timed run: build on
  it, name the boundary, do not re-plan it.
