---
kind: rule
id: P-0049
type: procedure
strength: default
status: active
scope:
  - activity:coding
when: the lead considers running or re-running a test run (a builder's task gate, any make test lane) before the epic's closing full gates, or briefs a builder's test runs
do: run tests only when the result is genuinely uncertain; skip a run whose green result is expected or already shown on the same code, record that earlier evidence in the PR body, run only the checks the new commits could break, and rely on one make check-all per stage; a builder runs only the test files it edits (red first, then green) and make lint check-quality once, no make test-changed and no make test-seed; a non-test check (lint, types, architecture, docs) may be re-run; a fix pass that adds, moves or removes an import in a test file also runs tests/unit/tooling/test_no_cross_test_imports.py, which make lint check-quality does not cover
instead_of: re-running a test gate on every trigger
because: test runs are costly on the shared machine, and the full gates before the PR catch what a skipped re-run would
source: "2026-11-28: 'not sure it is wise to re-run teh gate (unless it is somthing else than make tests-xxx), you will run a gate closer to the end of the epic implemntation. minimise running tests because they are costly, so rnthem only when you are not sure of teh resutls'; 2026-11-28 (PR #502, folded in): 'skip the unnecessary tests and checks, espceically where you know thye are most likley green or you have seen evidence for green previously'; 2026-11-30: 'minimise the execution of tests, limit to only when needed or rather avoid redundant ones, when clealry known they will coem green'; 2026-12-02: 'Do those', approving the lead's proposal after review-floor-sweep (a fix pass that added a test-module import reached develop red, #687)"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-12-02
private: false
---
