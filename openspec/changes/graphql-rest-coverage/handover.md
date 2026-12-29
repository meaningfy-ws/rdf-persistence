# Hand-over: graphql-rest-coverage, after stage 5

## Done
Stage 5, PR #1367 (merged by the merge command after this note). It is the last build stage: every stage of the plan is in `develop`.
Merged PRs of this EPIC before this one: #1301 (plan), #1307 (start), #1323 (stage 1), #1345 (stage 2), #1357 (stage 3), #1365 (stage 4); #1366, the page task of stage 5, went into the EPIC's branch and is part of this one.
The epic-end reviews (correctness, security, design) took the whole change: no Critical stands.

## Decided since the PLAN
D-19 to D-114 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1324 holds the findings under the floor.

## Open
none

## Next
The close, one step per session. First the acceptance report: step 2 of task 5.5, the manual run of `features/graphql_coverage_manual.feature` (M1 and M2) and its record, with every criterion of proposal.md judged. Then the acceptance, the archive of task 5.6 by `spec-stewardship` (with `make records-flip` for the planned rows of ADR-021), and the close-out.
5.5 and 5.6 are unticked for that reason: their pages, gates and figures are done, the report and the archive are not.
For M2, the worked example is section 8 of `howto/graphql.adoc`; a test runs its query. The example for a list, with `@graph`, was run by hand only.
For the session that archives: the requirement on the JSON-LD context in `specs/rp-graphql-surface/spec.md` does not say, as the page and D-15 do, that a client's alias inside the object is outside the promise; add "and an answer without aliases" to its last sentence but one.
After the archive, two items of the lead's bot start work that waits for this EPIC: the fixes the owner decided on 2026-12-29 (the one of D-100 among them). They are no part of the close, and neither is a release.
The gate: the static part of `make check-all` (its CHECKS without `test`, JOBS=2) and `make test` ran side by side in two worktrees at one commit, each with a TMPDIR on /home; the containers ran one commit earlier (D-114). A second worktree also needs `make quality-tools` and `make quality-fetch`, or 8 tests are skipped there.

## Prompt
On develop: start on opus (guardrails §5). Act as the roadmap lead. Take the first step of the close of openspec/changes/graphql-rest-coverage, the acceptance report, from handover.md.
