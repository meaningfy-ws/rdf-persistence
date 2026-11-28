# Hand-over: test-time-cuts, after planning

## Done
Planning: EPIC, PLAN (gate 8.9, accepted under R-0005), scenarios signed off by the developer,
2026-11-28 (`evidence/clarity-gate.md`). Planning PR: docs/plan-test-time-cuts.

## Decided since the PLAN
none.

## Open
- RISK-6: a schema edit still falls back to `make test-fast`; the gain of DEC-1 is on generator
  and template changes only.
- Task 1.4 may close with no code if the measured saving is under 0.3 s per run (DEC-7).
- The machine is shared with up to six worktrees: the lead seeds once (P-0022) and builders
  follow the guards in `AGENTS.md`; this change's own rules (task 1.5) do not apply until merged.

## Next
Stage 1, tasks 1.1 to 1.4 in parallel, then 1.5 and 1.6. Read first: `tasks.md` §1,
`design.md` Decisions PD-1 to PD-6 and Test cases, `specs/*/spec.md`.

## Prompt
Act as the team lead. Deliver stage 1 of openspec/changes/test-time-cuts from handover.md, in a
worktree off develop after the planning PR is merged.
