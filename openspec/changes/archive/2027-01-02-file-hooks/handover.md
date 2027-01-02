# Hand-over: file-hooks, after the archive

## Done
The plan (#1372), both build stages (#1420) and the close: demo, acceptance report, acceptance and archive in one pull request. No docs were owed (`evidence/docs-owed.md`).
The change is archived: its requirements are merged into the living specs `rp-file-store`, `rp-generation` and `rp-graphql-surface`. The gate result is in the body of the close's pull request.

## Decided since the PLAN
D-11 to D-31 (evidence/decisions-log.md, Delivery decisions).

## Open
Does the owner accept file-hooks? `accept file-hooks` or `reject file-hooks: <what is wrong>`. The standing acceptance needs a merged report, and the report is in this pull request (D-31).

## Next
On the owner's accept: write their words into `evidence/acceptance.md`, set Open to none, run the one full gate when the shared machine is free, merge, then run the close-out (closeout.py). No release is part of it.

## Prompt
None needed. Only if the close-out did not run: on develop, run closeout.py for
openspec/changes/archive/2027-01-02-file-hooks (epic-delivery, The close).
