# Hand-over: class-hierarchy-parts, after planning (parked 2026-12-02)

## Done
EPIC shaped (proposal.md, DEC-1 to DEC-8) and PLAN gated at 9.2/10, pass (evidence/clarity-gate.md).
The developer signed off the scenarios and confirmed A-1 to A-3 (inputs/qa.md). Open as PR #716 into
`develop`, not yet merged.

## Decided since the PLAN
None.

## Open
- The Gherkin is not written: S1 to S11 (design.md, Scenarios) are still to become
  `tests/feature/class_hierarchy_parts.feature` and the `@manual` demo feature of task 3.1
  (`bdd-gherkin`). This must be done before delivery starts.
- Row 43 of `openspec/changes/README.md` still reads "shaping now". It is on the unmerged triage
  branch `docs/triage-eighth-wave` (commit efec825e7) and should read "PLAN gated 9.2, PR #716".
- Delivery is blocked until `catalogue-port` merges into `develop` (RISK-2, task 0.1).
- `epic-planning` cites a dispatch rule "P-0006 (`guardrails`)" that does not exist. A skillery
  feedback issue was offered and is not yet filed.

## Next
1. Planning finish (epic planner): write the two feature files from design.md Scenarios and the
   spec deltas; add them to PR #716; fix row 43 on the triage branch. Read first: design.md
   Scenarios, specs/*/spec.md.
2. The developer reviews and merges #716.
3. After `catalogue-port` merges, deliver stage 1 from task 0.1. Read first: tasks.md §0 and §1,
   design.md D-1 to D-5 and D-11 to D-15.

## Prompt
Step 1: Act as the epic planner. Finish planning openspec/changes/class-hierarchy-parts from
handover.md: write the Gherkin feature files for S1 to S11 and the @manual demo, add them to PR
#716 on branch docs/class-hierarchy-parts-epic (worktree .worktrees/class-hierarchy-parts-epic),
and set row 43 of openspec/changes/README.md on docs/triage-eighth-wave to "PLAN gated 9.2, PR #716".

Step 3, once #716 and catalogue-port are merged: Act as the team lead. Deliver stage 1 of
openspec/changes/class-hierarchy-parts from handover.md, in a new worktree on a branch
feat/class-hierarchy-parts-1 from origin/develop, starting at task 0.1.
