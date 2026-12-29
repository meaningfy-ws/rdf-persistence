# Hand-over: graphql-rest-coverage, after the archive

## Done
The five stages (#1323, #1345, #1357, #1365, #1367), the acceptance (#1368, #1369) and the documentation step (#1370).
The change is archived: its spec deltas are merged into `openspec/specs/` (`rp-graphql-surface`, `rp-discussion`, `rp-service-api`), and the rows ADR-0021 and DR-9 are present. The gate result is in the body of the archive PR.

## Decided since the PLAN
D-19 to D-119 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1324 holds the findings under the floor and the points for the owner.

## Open
none

## Next
None: the change is closed. The session that merges the archive PR runs its close-out (closeout.py). No release is part of it.
The owner has not answered the acceptance report; a `reject graphql-rest-coverage: …` still counts and starts a fix as a new change. The work that waited for this EPIC, on the owner's decisions of 2026-12-28 and 2026-12-29, is started by the items of the lead's bot.

## Prompt
None needed. Only if the close-out did not run: on develop, run closeout.py for
openspec/changes/archive/2026-12-29-graphql-rest-coverage (epic-delivery, The close).
