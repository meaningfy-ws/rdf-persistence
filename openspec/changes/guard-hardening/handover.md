# Hand-over: guard-hardening, after stage 1

## Done
Stage 1 (tasks 1.1, 1.2, 1.3), PR #566, merged on the local gates (D-9) after this note.
#517 is closed by it and #516's first item is ticked; #516 stays open for its other items.

## Decided since the PLAN
D-7, D-8, D-9 (design.md, Delivery decisions); the stage-1 challenge and what is under the floor
(design.md, *Stage 1 challenge*).

## Open
- Stage 2 is already built (D-8) on `feat/guard-hardening-stage-2`, worktree
  `.worktrees/guard-hardening-2`, commits `a0d1c17a` (2.1) and `7e92bc1d` (2.2), off `develop`
  `6d5187e5`. It has passed its builder's gate (`make check-quality`, the four pins and the edited
  files), not yet `make check-all`. Rebasing it on `develop` after this merge conflicts in
  `tasks.md`, `CHANGELOG.md`, `data-flows.adoc` and `scenario-map.csv` (both stages add lines in
  the same places): keep both sides.
- The epic's full review (P-0005: L1, L2, L3 apart, L4+L5 as one) was started over both stages
  while stage 1 was gated; its findings are decided in stage 2.
- Docs follow-up, older than this change: the cold reader's 8 gaps in
  `howto/reference-collections.adoc` (design.md, *Stage 1 challenge*, last bullet).
- GitNexus: `make reindex` failed once in this session; the clean-and-analyse recovery of
  `develop/agents.adoc#reindex` worked.

## Next
Stage 2: rebase `feat/guard-hardening-stage-2` on `develop`, re-run the `GuardContext` impact after
`make reindex` (tasks.md 2.1 Accept), decide the full review's findings, the fix pass, `make
check-all`, the PR. Then reconcile `proposal.md` (P-0004), close #533 naming option 1, archive.
Merge order: before generic-write-contract. Read first: tasks.md §2 and the open items, design.md
D-4, D-7, D-8, D-9.

## Prompt
Act as the team lead (meaningfy-building:team-lead). Deliver stage 2 of
openspec/changes/guard-hardening from its handover.md: rebase the built stage-2 branch, gate it,
decide the epic's full review, reconcile proposal.md, merge before generic-write-contract, archive.
