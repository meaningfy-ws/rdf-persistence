# Hand-over: assurance-retrofit, after the acceptance report

## Done
All five build stages. Merged PRs of this EPIC: #1224, #1227, #1230, #1236, #1239.
Close PR #1243, not merged: evidence/acceptance-report.md, and the demo of all four invariants in evidence/demo.md.
Checks: `make check-docs`, `make check-map CHANGE=assurance-retrofit` and `openspec validate --strict` pass. `make check-all` was not run: documents only.

## Decided since the PLAN
D-1 to D-23 in evidence/decisions-log.md, Delivery decisions.

## Open
none

## Next
Accept: the owner answers `accept assurance-retrofit` or `reject assurance-retrofit: <what is wrong>`; only the owner's answer starts it.
On accept, on branch feature/assurance-retrofit: write evidence/acceptance.md, run the local gates, merge #1243, then the docs stage (evidence/docs-owed.md; the changelog names neither `icontract` nor the new conformance cases), the archive and the close-out.
Read first: evidence/acceptance-report.md (sections 4 and 7).
Follow-ups, each its own change: the `check_profile.py` failure waived in D-23; the `vet_root` defect in D-19.

## Prompt
Act as the team lead. The owner has answered `accept assurance-retrofit`: continue the close of openspec/changes/assurance-retrofit from handover.md.
