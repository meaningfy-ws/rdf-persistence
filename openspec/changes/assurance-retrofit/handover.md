# Hand-over: assurance-retrofit, accepted

## Done
All five build stages. Merged PRs of this EPIC: #1224, #1227, #1230, #1236, #1239.
Close PR #1243 (merged by the merge command after this note): evidence/acceptance-report.md, evidence/demo.md and evidence/acceptance.md, the owner's `accept assurance-retrofit` of 2026-12-25.
Checks: `make check-all` passed at c6f64af7f.

## Decided since the PLAN
D-1 to D-23 in evidence/decisions-log.md, Delivery decisions.

## Open
none

## Next
Docs stage, on branch feature/assurance-retrofit resynced with develop: load `technical-writing`, write evidence/docs-owed.md, then the pages it lists. Known to be owed: the changelog names neither `icontract` nor the new conformance cases, which adopters running the shared suites on their own adapter will meet.
After it, each its own step: the archive, then the close-out.
Read first: evidence/acceptance-report.md (section 7).
Follow-ups, each its own change: the `check_profile.py` failure waived in D-23; the `vet_root` defect in D-19.

## Prompt
Act as the team lead. The owner has accepted assurance-retrofit and close PR #1243 is merged: run the docs stage of openspec/changes/assurance-retrofit from handover.md.
