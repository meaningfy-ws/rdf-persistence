# Hand-over: confirm-stored-write, after the archive

## Done
The plan (#1337), the only build stage (#1383), the acceptance report (#1385) and the acceptance (#1387). No docs were owed (`evidence/docs-owed.md`).
The change is archived: its one requirement is merged into `openspec/specs/rp-aggregate-store/spec.md`. The gate result is in the body of the archive PR, #1388.

## Decided since the PLAN
D-6 to D-15 (evidence/decisions-log.md, Delivery decisions).

## Open
none

## Next
None: the change is closed. The session that merges the archive PR runs its close-out (closeout.py). No release is part of it.
The owner has not answered the acceptance report; a `reject confirm-stored-write: …` still counts and starts a fix as a new change. Issue #1384 is closed (#1386); issue #1324 stays open.

## Prompt
None needed. Only if the close-out did not run: on develop, run closeout.py for
openspec/changes/archive/2026-12-30-confirm-stored-write (epic-delivery, The close).
