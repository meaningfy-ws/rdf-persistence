# Hand-over: assignee-release-hardening, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.7), the only stage, in PR #512 into `develop`, rebased on #513
(`generic-api-collection-routes`) and merged after this note. The acceptance demo ran and the
developer accepted it on 2026-11-29 (`evidence/acceptance.md`); no docs owed
(`evidence/docs-owed.md`).

## Decided since the PLAN
D-10 to D-16 (design.md, Delivery decisions): the review set, the tester after 1.3, D-2 moved
into 1.3, no `_Change` dataclass, the tester's tests sorted, the accepted review findings F-1 to
F-5, and the CRITICAL impact rating accepted.

## Open
- The findings under the floor in D-15 (no issue filed; the developer accepted without
  follow-ups). Each can become an issue if a consumer meets it.
- The consumer (MWB2) switches `kit.tenancy.set_grants` to `kit.set_grants` in its
  `v2-06-cm-assignees`; the BREAKING removal of `Collaboration.release_unreadable` goes into the
  next release's notes (CHANGELOG `[Unreleased]`).

## Next
After the merge: archive the change per `spec-stewardship` (`openspec archive
assignee-release-hardening --yes`, which syncs the specs, then `openspec validate --all
--strict`), set row 26 of `openspec/changes/README.md` to "delivered", and close #460 with the
PR link.

## Prompt
Act as the team lead. Close openspec/changes/assignee-release-hardening from handover.md: archive
it, sync the specs, mark row 26 of openspec/changes/README.md delivered, and open the archive PR
into develop.
