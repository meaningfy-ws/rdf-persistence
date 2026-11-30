# Hand-over: member-reads-for-jobs, after stage 1

## Done
Stage 1 (the only stage), draft PR #547 into `develop`: tasks 1.1 to 1.5, the one L2+L3 review
pass, the fix pass (F-1, F-2), the checker (pass), `make check-all` green after the fix pass on
`55e18e35`. The owner owns the PR and merges it; this note is its last commit.

## Decided since the PLAN
D-5 to D-10, F-1, F-2 and the floor (design.md, *Delivery decisions* and *Review findings*).

## Open
- Merge order: second of four. Rebase on `origin/develop` again if `value-class-mapping` merges
  before this PR (it had no PR open at hand-over); `guard-hardening` and `generic-write-contract`
  follow and also edit `kit.py`.
- Consumer trace (tasks.md, open issues): tell the consumer's change `v2-05-target-and-fragments`
  the change id and the release that carries it.
- `make refresh-map` drops 17 rows of other changes on `develop` (tasks.md, open issues): an issue
  to file.
- Acceptance: SMALL; the demo is offered to the owner (a job reading members as a member, the
  feature scenarios), and the verdict or skip goes to `evidence/acceptance.md`.
- Issues #527, #536, #529 were commented when the PR opened; the PR closes them on merge.

## Next
After the merge: acceptance (`evidence/acceptance.md`), then "no docs owed" (`evidence/docs-owed.md`:
the docs shipped in 1.5), then archive per `spec-stewardship` (`openspec archive member-reads-for-jobs
--yes`). Read first: tasks.md (open issues), proposal.md (*Delivered*).

## Prompt
Act as the team lead. PR #547 of `member-reads-for-jobs` is merged: record the acceptance, write
"no docs owed", archive the change, and tell the consumer's change the release, from
openspec/changes/member-reads-for-jobs/handover.md.
