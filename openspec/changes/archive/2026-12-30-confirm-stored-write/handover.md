# Hand-over: confirm-stored-write, after the acceptance

## Done
The acceptance, `evidence/acceptance.md`, on the owner's standing words of 2026-12-20; the owner has not answered the report, `evidence/acceptance-report.md`. No docs owed (`evidence/docs-owed.md`).
Merged PRs of this EPIC: #1337 (the plan), #1383 (stage 1, the only build stage), #1385 (the acceptance report), #1387 (the acceptance, merged by the merge command after this note).
Full gate PASS `make check-all` @da16b94.

## Decided since the PLAN
D-6 to D-14 (evidence/decisions-log.md, Delivery decisions).

## Open
none

## Next
The close, last step: the archive, by `spec-stewardship`, in a session of its own, unless the owner has answered `reject confirm-stored-write: <what is wrong>`.
Read first: `specs/rp-aggregate-store/spec.md` and `evidence/decisions-log.md`.
For the lead:
- Before the archive: `make check-map CHANGE=confirm-stored-write` and the review-cost record, `evidence/review-cost.md` (`session-retrospective`, *Review cost*).
- After its PR has merged, the same session runs the close-out, `closeout.py confirm-stored-write`.
- The worktree is removed after this merge: a new one needs `make install quality-tools`, and a gate a TMPDIR on /home.
- Issues #1384 and #1324 stay open. No release.

## Prompt
On feature/confirm-stored-write: start on opus (guardrails §5). Act as the roadmap lead. Run the close of openspec/changes/confirm-stored-write from handover.md, last step the archive.
