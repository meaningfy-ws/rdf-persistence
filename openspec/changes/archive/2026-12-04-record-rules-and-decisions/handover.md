# Hand-over: record-rules-and-decisions, after stage 1

## Done
Stage 1, PR #778 (merged by the watch-and-merge command after this note).

## Decided since the PLAN
D-8, D-9, D-10, D-11, D-12, and the review findings (design.md, Delivery decisions).

## Open
- The archive PR (task 2.3, D-8) carries the map rows of the two ADDED `rp-service-api`
  requirements and the re-key of the folded tenant-root rows. They were prepared by task 1.3 in
  the worktree's git-ignored `temp/1.3-archive-rows.csv` and `temp/1.3-rekey.txt`; if those are
  gone, derive them again from design.md D-5.
- B3 todos: tasks.md § Open issues.
- GitNexus impact on `Transaction.commit` reads CRITICAL by reach; the edit is its docstring
  only. Flagged to the owner in the PR and the session report.
- The feature lane did not run in the stage's `make check-all` (stopped at a unit failure, since
  fixed); CI ran the PR gate.

## Next
Task 2.3, the archive, in its own PR. Read first: tasks.md 2.3, design.md D-8 and the error matrix.

## Prompt
Act as the team lead. Archive openspec/changes/record-rules-and-decisions in its own PR from
handover.md: `openspec archive record-rules-and-decisions --yes`, then `make fix-spec-links`,
task 2.3.
