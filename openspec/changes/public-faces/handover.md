# Hand-over: public-faces, before stage 1

## Done
Nothing is built yet: the change is planned and gated (`design.md`, `tasks.md`, 0/12 tasks).
- `split-the-themes`, which DEC-8 waits for, is archived (2026-12-21, PR #1127). The change
  starts after nothing (proposal.md, **Starts after:** none).

## Decided since the PLAN
Nothing. Owner questions Q-1 to Q-6 are each taken as recommended.

## Open
None.

## Next
Task 1.1 is done (ticked; `evidence/re-ground-1-1.md`); the planner folded its drift into
`design.md` and `tasks.md` (NAMES 202, 43 importers, 41 by rewrite, `pydantic_split/` package,
`core/domain` rows, line counts, `test_environment.py` has no root assert). Stage 1 building starts
from 1.2; the lead still runs `make reindex-graph` and GitNexus `impact` before briefing.

Stage 1: two faces (tasks 1.2 to 1.12 of `tasks.md`), branch `feat/public-faces-1`, then stage 2:
the default for `rules`. Both stages ship in one release (DEC-8).

## Prompt
Act as the team lead. Deliver openspec/changes/public-faces from its gated PLAN, stage 1, in a
worktree under .worktrees/, branched from develop.
