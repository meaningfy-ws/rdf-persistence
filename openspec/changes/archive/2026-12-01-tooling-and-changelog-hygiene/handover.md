# Hand-over: tooling-and-changelog-hygiene, after its one stage

## Done
Stage 1, PR #619 (merged by the watch-and-merge command after this note). Tasks 1.1 to 1.9 ticked.

## Decided since the PLAN
DD-1 to DD-13 (design.md, *Delivery decisions*). DD-13: after the second rebase, 21 `none` rows
of `uml-converter-followups` were re-worded to the reason rule. Every later change whose map rows
were written before this PR merged meets the same rule at its next rebase.

## Open
- For the owner: the verdict on the 20 rows of `evidence/owner-sample.md` (DEC-4); a correction
  re-maps the rows named, in a later change. #584 stays open until it is given.
- For the owner: approval to open the spec-grooming issue drafted in
  `evidence/spec-grooming-issue.md` (DEC-5, DEC-6; 26 rows and the testkit / developer-checks
  overlap).
- Review findings under the floor (DD-12: W4, S5, S6, S7): one follow-up issue.
- #584 item 13 (`_Walk.path`) is carried to the next change that edits `mapper.py`.
- The 0.20.0 and 0.21.0 GitHub release notes lack 7 breaking notes; the CHANGELOG now carries
  them; the owner decides whether to edit the releases.

## Next
Close: acceptance (no use case changed, no demo owed: `evidence/acceptance.md`), no docs owed
beyond the stage's (`evidence/docs-owed.md`), archive the change in its own PR, comment on #602
and #584 naming PR #619.

## Prompt
Act as the team lead. Close openspec/changes/tooling-and-changelog-hygiene from handover.md:
archive it in its own PR, close #602 naming PR #619, comment each #584 item's fate, remove the
worktree and branch.
