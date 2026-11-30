# Hand-over: replace-keeps-its-class, after stage 1

## Done
Stage 1 (tasks 1.0 to 1.6), PR #577 (merged by the watch-and-merge command after this note).

## Decided since the PLAN
D-12 to D-19 (design.md, Delivery decisions); stage 1 findings under the floor listed there.

## Open
- D-18: GitNexus rates `document_response` CRITICAL (every read, create and replace route); for
  the owner's attention at the end.
- Todo: one family helper (D-15, S1-W7), tasks.md *Open issues*.
- T6 and T7 rows are `xfail(strict=True, reason="stage 2")`; stage 2 removes each mark it turns
  green.

## Next
Stage 2, tasks 2.1 and 2.2 in parallel. Read first: tasks.md §2, design.md D-4, D-5, D-12 (`_settle`
is the name of `_settled`), D-16 (`document_response` takes the root), and
specs/rp-service-api/spec.md (the create and the replace).

## Prompt
Act as the team lead. Deliver stage 2 of openspec/changes/replace-keeps-its-class from handover.md,
in the worktree `.worktrees/replace-keeps-its-class-stage-2` off origin/develop.
