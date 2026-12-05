# Hand-over: enforcement-in-the-core, after stage 1

## Done

Stage 1, part one: tasks 1.1 (the policy file), 1.2 (the caller's agent) and 1.5 (SHACL in the
library), with the stage-1 part of 0.2. The PR is the one this note closes
(`feat/enforcement-in-the-core-1`), merged by the owner's direction without review and with CI
skipped (DD-8). Tasks 1.3 and 1.4 are not done: the owner held them back (DD-1).

## Decided since the PLAN

DD-1 to DD-9 (design.md, Delivery decisions).

## Open

- **1.3 and 1.4 need the owner's go** (DD-1): GitNexus rated `AccessRules` HIGH and
  `ServiceKit.collaboration` CRITICAL. Neither needs a B4 file. Ask the owner first.
- **DD-6 for 1.3:** keep `_relation_permits` out of every read decision; non-read actions imply
  read (PD-9).
- **The review this stage skipped** (DD-8): the epic-end full review (DD-2, P-0005) must cover
  stage 1's diff too.
- **Stage 2 waits for B4** (split-the-session) stages 2 to 4: `session_scope.py`,
  `aggregate_reads.py`, `commit_request.py`, `commit_state.py`. Then finish 0.2: re-read D-4's
  table against B4's delivered code and fold any drift into D-4 (RISK-5).
- **Coordination:** rdf-persistence-6c holds the reindex slot, the merges and worktree removal;
  ask it before `make reindex`. develop moves often: rebase before the PR. On a generated-file
  conflict, delete the conflicted files inside the rebase step and run `make generate` (and
  `make docs-reference` for `partials/reference/`); the `no-shell-edits` hook refuses
  `git checkout` of a file.
- **Gates the task gate misses:** `make lint check-quality` runs no test lane, so the layout table
  (`tests/unit/layout_table.py`), `.test_durations`, the 300-line module limit and the
  model-shape snapshot (`make refresh-snapshot`) failed only in `make check-all`. Builder briefs
  that move or add a module or a model slot must name these.

## Next

Stage 1, part two: tasks 1.3 and then 1.4, once the owner says go; 1.6's close for that part.
Then stage 2 (2.1 to 2.6) once B4's stages 2 to 4 are merged. Read first: tasks.md §1 (1.3, 1.4)
and §2; design.md D-1, D-3, D-4 to D-6, D-9 and Delivery decisions;
`specs/rp-access/spec.md`.

## Prompt

Act as the team lead. Deliver the rest of stage 1 (tasks 1.3 and 1.4, then 1.6) of
openspec/changes/enforcement-in-the-core from handover.md: ask me first for the go that DD-1
holds back; then, once split-the-session stages 2 to 4 are merged, stage 2. Worktree under
.worktrees/, branch from develop; ask rdf-persistence-6c (or whoever coordinates) for the reindex
slot.
