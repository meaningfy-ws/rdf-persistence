# Hand-over: graphql-second-contract, after the archive

## Done
Stage 1, the only stage, PR #1276. Close PR #1282, accepted by the owner on 2026-12-26 with criterion 6 as
the exception (evidence/acceptance.md). No docs owed (evidence/docs-owed.md).
The change is archived; it had no spec delta to merge. The gate result is in the body of the archive PR.

## Decided since the PLAN
D-7 to D-12 (evidence/decisions-log.md, Delivery decisions).

## Open
none

## Next
None: the change is closed. The session that merges the archive PR runs its close-out (closeout.py).
The rows ADR-0020 and DR-9 stay planned until `graphql-read-write` is archived (DEC-3).

## Prompt
None needed. Only if the close-out did not run: on develop, run closeout.py for
openspec/changes/archive/2026-12-26-graphql-second-contract (epic-delivery, The close).
