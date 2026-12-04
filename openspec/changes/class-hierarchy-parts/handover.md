# Hand-over: class-hierarchy-parts, after the acceptance fix stage

## Done
The acceptance demo (3.1) ran on 2026-12-04: S1, S3 to S9 and S11 passed through the toy service's
HTTP API and the generated files. The developer rejected two things. S2 as seen over HTTP: a part
stored only as `lib:Format` read 200 as plain JSON. S10 shown through the converter's API, not the
CLI. The developer validated DD-1 to DD-20 (DD-23). The fix stage (tasks 3.3 and 3.4, DD-21,
DD-22, DD-24, DD-25) is in this PR:
- the plain-JSON read refuses what the Mapper refuses (`api/services/stored_parts.py`)
- S10 runs through `rp-uml2linkml --check` on a `.qea`

`make check-all` passed on 6ba7eb15d. One checker passed (met 6, partial 1). Every finding is
under the floor.

## Decided since the PLAN
DD-1 to DD-25 (design.md, Delivery decisions), with the floor of each stage.

## Open
- The lead re-runs S2 over HTTP (expect 500 `internal-error`; JSON-LD shows `Format`) and S10
  through the CLI on develop after the merge. The developer said to proceed after the fix
  (2026-12-04), so the re-run is recorded in `evidence/acceptance.md` and 3.1 is ticked; any
  difference from the scenario goes back to the developer.
- DD-24: `Documents.render` is CRITICAL by process count (shared axes LOW); gone ahead on DD-1's
  mitigation, to the developer with this PR.
- Follow-ups 4.1, 4.2, 4.4 and 4.5 are drafts awaiting the developer; 4.3 is #785, 4.6 is #786.

## Next
Acceptance PR (branch `docs/class-hierarchy-parts-accept`): `evidence/acceptance.md`,
`evidence/followup-drafts.md`, `evidence/docs-owed.md` (no docs owed), tick 3.1, 4.3 and 4.6.
Then the archive in its own PR (`openspec archive class-hierarchy-parts --yes`,
`make fix-spec-links`, `openspec validate --all --strict`, `make check-docs`). No release.
