# Hand-over: graphql-read-write, after the archive

## Done
The four stages (#1286, #1287, #1288, #1289), the acceptance (#1290) and the docs stage (#1291).
The change is archived: its spec delta is merged into `openspec/specs/rp-graphql-surface/spec.md`, and the
rows ADR-0020 and DR-9 are present. The gate result is in the body of the archive PR.

## Decided since the PLAN
D-21 to D-76 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1285 holds the findings under the floor.

## Open
none

## Next
None: the change is closed. The session that merges the archive PR runs its close-out (closeout.py). No release is part of it.
The items of section 7 of evidence/acceptance-report.md stay with the owner, and nothing is changed for them.

## Prompt
None needed. Only if the close-out did not run: on develop, run closeout.py for
openspec/changes/archive/2026-12-27-graphql-read-write (epic-delivery, The close).
