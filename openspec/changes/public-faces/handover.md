# Hand-over: public-faces, after the docs stage

## Done
The docs stage, PR #1189 (merged by the merge command after this note): `evidence/docs-owed.md` and
the pages it lists. `make check-all check-spec check-docs` green on cdea1b65b (14031, 3081 and 617
tests passed in the three largest runs); no `make test-containers`, since no code changed. A first
run failed at typecheck only because the new worktree had no optional dependencies
(`make install` fixed it). Load after the gate: uptime 31.89 34.04 32.49.
Merged PRs of this EPIC: #1175, #1177, #1181, #1189.

## Decided since the PLAN
D-2 to D-8 of `evidence/decisions-log.md`.

## Open
None.

## Next
The ARCHIVE step, then the close-out. Owed before the archive: a marked test for "the testkit and
the api" (`make check-map CHANGE=public-faces` fails, D-7) and ticking #946's name-list box (DEC-7).
The change is already released (tag `v0.42.0`); no release is cut by the lead. RISK-1 (nightly
"example-release" red) was not re-checked since that release.

## Prompt
On a new branch off `develop` (e.g. `feature/public-faces-archive`): act as the team lead and run
the close of `openspec/changes/public-faces` from `handover.md`: the archive step.
