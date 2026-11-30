# Hand-over: replace-keeps-its-class, after stage 3

## Done
Stage 1, PR #577; stage 2, PR #583 (closed #540 by hand: `develop` is not the default branch);
stage 3, PR 3 (merged by the watch-and-merge command after this note). The final review (D-30)
ran on all three.

## Decided since the PLAN
D-12 to D-33 (design.md, Delivery decisions). The findings under the floor of stages 1, 2 and the
final review are listed there and go to one follow-up issue.

## Open
- For the owner: F-W1 (DEC-7 drops a filter on the route class's own slot when a subclass declares
  it differently; recommended: keep the route class's own slots always); D-18, D-20, D-29 impact
  ratings; the acceptance demo (`evidence/acceptance.md`).
- Todos in tasks.md *Open issues*: one family helper (six copies), the generator bootstrap.

## Next
Archive the change in its own PR (`openspec archive replace-keeps-its-class`, `openspec validate
--strict`), the delta MODIFYING "A read body goes back unchanged" included (D-33); file the
follow-up issue with the findings under the floor; remove the worktrees and branches.

## Prompt
Act as the team lead. Archive openspec/changes/replace-keeps-its-class from handover.md, in a
worktree off origin/develop.
