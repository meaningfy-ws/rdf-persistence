---
kind: rule
id: P-0049
type: procedure
strength: default
status: active
scope:
  - activity:coding
when: the lead considers re-running a test run (a builder's task gate on trigger T1 or T2, or any make test lane) before the epic's closing full gates
do: run tests only when the result is genuinely uncertain; skip a re-run whose green result is expected or already shown on the same code, record that earlier evidence in the PR body, run only the checks the new commits could break, and rely on make check-all near the end of the epic; a non-test check (lint, types, architecture, docs) may be re-run
instead_of: re-running a test gate on every trigger
because: test runs are costly on the shared machine, and the full gates before the PR catch what a skipped re-run would
source: "2026-11-28: 'not sure it is wise to re-run teh gate (unless it is somthing else than make tests-xxx), you will run a gate closer to the end of the epic implemntation. minimise running tests because they are costly, so rnthem only when you are not sure of teh resutls'; 2026-11-28 (PR #502, folded in): 'skip the unnecessary tests and checks, espceically where you know thye are most likley green or you have seen evidence for green previously'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
private: false
---
