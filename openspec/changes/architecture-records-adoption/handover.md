# Hand-over: architecture-records-adoption, after stage 3

## Done
Stage 3, PR #1263 (merged by the merge command after this note).
Merged PRs of this EPIC: #1229 (plan), #1234 (stage 1), #1237 (stage 2), #1263 (stage 3).

## Decided since the PLAN
The entries of stages 1 to 3 in evidence/decisions-log.md, Delivery decisions.

## Open
Stage 4 waits for the owner (task 4.1):
- confirm the owner of each need in the record tables;
- confirm the reader's name in `architecture/readers.txt`, then read the page and run `make page-read`; no agent runs it.

## Next
Stage 4, task 4.1, once the owner has confirmed both points. Read first: tasks.md §4, design.md, Decisions.
- `check-fit` refuses a `development` change that edits `architecture/`; `openfga-role-source`, `ldes-view`, `second-store` and `graphdb-store` name such pages, so each needs another kind or an architecture change first.
- Run the gate as `make check-all BASE=origin/develop` when the local `develop` is behind.
- Findings under the floor: #1235.

## Prompt
On feature/architecture-records-adoption-4: Start on sonnet. Act as the team lead. Deliver stage 4 of openspec/changes/architecture-records-adoption from handover.md, after the owner has confirmed each need's owner and the reader's name.
