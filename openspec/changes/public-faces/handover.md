# Hand-over: public-faces, after stage 2

## Done
Stage 2 is built (tasks 2.1 to 2.3 of `tasks.md`): `rules` is optional on `install_service`
(`kit_arguments.service_rules`), the first-api example and tutorial lose their role step, the two
scenario-map rows ("a first project with no rules", "a project that passes its own") are marked, and
`CHANGELOG.md` and the upgrade notes carry both stages' breaks. Gates: `make check-all` green on
37e47270e (the head before this note); no adapter changed, so no `make test-containers`. Load at the
gate: uptime 15.35 17.01 17.56.
- Delivery decision D-5 is in `evidence/decisions-log.md` (no reindex or `impact` this stage).
- The review (correctness, design) found no Critical or Important; its four minors are fixed.

## Decided since the PLAN
D-5 of `evidence/decisions-log.md`.

## Open
None.

## Next
No stage remains. Both stages ship in one release (DEC-8); no release is cut by the lead, the owner
releases later. RISK-1: the nightly "example-release" check stays red until the release. Closing
#860 and #782 and ticking #946's name-list box (DEC-7) follow the PR's merge.
