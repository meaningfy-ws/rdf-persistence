# Hand-over: public-faces, acceptance

## Done
Both stages are merged; the acceptance report is `evidence/acceptance-report.md`, in PR #1181, which
waits for the owner. `make check-all` green on 8d17f3c1a (the head before this note); no
`make test-containers`, since no code changed. Load at the gate: uptime 6.78 11.66 15.16 at start,
9.83 15.87 17.11 at end.
Merged PRs of this EPIC: #1175, #1177.

## Decided since the PLAN
D-2 to D-7 of `evidence/decisions-log.md`.

## Open
None.

## Next
Accept, by the owner only: `accept public-faces` or `reject public-faces: <what is wrong>` on PR
#1181, which the lead never merges before that. On accept: `evidence/acceptance.md`, merge, docs
stage, then archive. Owed before the archive: a marked test for "the testkit and the api"
(`make check-map CHANGE=public-faces` fails, D-7) and ticking #946's name-list box (DEC-7). No
release is cut by the lead; RISK-1 (nightly "example-release" red) stands until the owner releases.

## Prompt
On `feature/public-faces`: after the owner's answer, act as the team lead and run the close of
`openspec/changes/public-faces` from `handover.md` (`accept public-faces` or
`reject public-faces: <text>`).
