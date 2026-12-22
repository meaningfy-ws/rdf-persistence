# Hand-over: public-faces, accepted

## Done
The owner accepted the EPIC on 2026-12-22 (`evidence/acceptance.md`); both stages and the close PR
#1181 are merged. `make check-all check-spec check-docs` green on 2d05e8ea, rebased on `develop`
(13988, 3081 and 616 tests passed in the three largest runs); no `make test-containers`, since no
code changed. Load at the gate: uptime 2.25 4.66 8.45 at start, 19.97 18.63 17.07 at end.
Merged PRs of this EPIC: #1175, #1177, #1181.

## Decided since the PLAN
D-2 to D-7 of `evidence/decisions-log.md`. The close merge keeps `feature/public-faces` (the docs
stage and the archive still use it; the close-out removes it), against P-0013's `--delete-branch`.

## Open
None.

## Next
Docs stage, owed because the EPIC changed user-facing behaviour (the import paths and the optional
`rules`): load `technical-writing`, write `evidence/docs-owed.md`, then the docs PR. Then the
archive. Owed before the archive: a marked test for "the testkit and the api"
(`make check-map CHANGE=public-faces` fails, D-7) and ticking #946's name-list box (DEC-7). No
release is cut by the lead; RISK-1 (nightly "example-release" red) stands until the owner releases.

## Prompt
On `feature/public-faces`: act as the team lead and run the close of
`openspec/changes/public-faces` from `handover.md`: the docs stage.
