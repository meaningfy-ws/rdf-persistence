# Hand-over: public-faces, before stage 1

## Done
Nothing is built yet: the change is planned and gated (`design.md`, `tasks.md`, 0/12 tasks).
- `split-the-themes`, which DEC-8 waits for, is archived (2026-12-21, PR #1127). The change
  starts after nothing (proposal.md, **Starts after:** none).

## Decided since the PLAN
Nothing. Owner questions Q-1 to Q-6 are each taken as recommended.

## Open
Task 1.1 re-ground found drift (evidence/re-ground-1-1.md): NAMES is 202 not 197; importers 43 not 39; pydantic_split is now a package, so the task 1.3 file list is stale (RISK-7 fired); core/domain also holds sparql_check and sparql_patterns. Question for the owner: send the drift to the planner to amend design.md and tasks.md (recommended), or deliver with the amended numbers taken as a D-n? Answer with `answer public-faces: <text>`.

## Next
Task 1.1 re-grounds the anchors and the **Assumed:** rows on the `split-the-themes` merge
commit; any drift goes back to the planner.

Stage 1: two faces (tasks 1.1 to 1.12 of `tasks.md`), branch `feat/public-faces-1`, then stage 2:
the default for `rules`. Both stages ship in one release (DEC-8).

## Prompt
Act as the team lead. Deliver openspec/changes/public-faces from its gated PLAN, stage 1, in a
worktree under .worktrees/, branched from develop.
