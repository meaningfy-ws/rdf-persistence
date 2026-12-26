# Hand-over: graphql-second-contract, stage 1 waiting for the owner's reading

## Done
Stage 1, tasks 1.1 to 1.3, PR #1276 (draft, not merged). `make check-all` and `make build-docs` pass on
`99c189a64`. The review (correctness and design) has no findings, and the first three scenarios of the
feature file hold on the built site.
Merged PRs of this EPIC: none in delivery.

## Decided since the PLAN
D-7, D-8 (evidence/decisions-log.md, Delivery decisions).

## Open
Task 1.4, step 2: the owner reads ADR-020, ADR-006 and the architecture page, then runs step 4 in the
worktree `graphql-second-contract-1`: `git apply temp/reading.patch`, then
`make page-read READER="Eugeniu Costetchi"`. The patch carries the date 2026-12-26; on a later day the
lead corrects `read_on` first. The rows are `draft` until then, and the design holds the merge
while they are ("The rows wait for the owner as drafts").

## Next
Stage 1, task 1.4, step 5: commit the three files, run `make check-all` once, set Open to `none`, merge
PR #1276. Then the close. Read first: tasks.md 1.4.

## Prompt
On `feat/graphql-second-contract-1`: Start on sonnet. Act as the team lead. The owner has recorded the
reading of ADR-020. Finish task 1.4, step 5, of openspec/changes/graphql-second-contract from handover.md
and merge PR #1276.
