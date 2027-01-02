# Hand-over: file-hooks, after the archive

## Done
The plan (#1372), both build stages (#1420) and the close: demo, acceptance report, acceptance and archive in one pull request. No docs were owed (`evidence/docs-owed.md`).
The change is archived: its requirements are merged into the living specs `rp-file-store`, `rp-generation` and `rp-graphql-surface`. The gate result is in the body of the close's pull request.

## Decided since the PLAN
D-11 to D-30 (evidence/decisions-log.md, Delivery decisions).

## Open
none

## Next
None: the change is closed. The session that merges the close's pull request runs its close-out (closeout.py). No release is part of it.
The owner has not answered the acceptance report; a `reject file-hooks: …` still counts and starts a fix as a new change.

## Prompt
None needed. Only if the close-out did not run: on develop, run closeout.py for
openspec/changes/archive/2027-01-02-file-hooks (epic-delivery, The close).
