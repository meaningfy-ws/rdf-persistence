# Hand-over: generic-write-contract, after stage 1

## Done
Stage 1 (#538), draft PR #549 into `develop`: tasks 1.1 to 1.5. `make check-all` green before
the PR and after the fix pass; the L2+L3 review (one finding lead-fixed, four under the floor);
the checker passed. The developer owns the merge, last of four (after value-class-mapping,
member-reads-for-jobs, guard-hardening): rebase on `origin/develop` before it and after each
earlier change merges; on a conflict in a generated file, carry the source change and run
`make generate` (P-0003).

## Decided since the PLAN
D-1, D-2, D-3, D-4, D-5 (design.md, Delivery decisions).

## Open
- D-5 S1-4 (two docs lines on `RpModel` and a read body's `type`) is carried to task 2.8.
- The shared machine's test queue was saturated by other sessions during stage 1 (D-3): a seed
  started behind it hit the 30-minute background limit. Start `make test-seed` with the 2-hour
  limit, and only when builders will run `make test-changed`.
- The worktree `.worktrees/gwc-rpmodel` (D-1) has served its purpose; remove it when convenient.

## Next
Stage 2 (#528), task 2.0 (the lead's, own worktree, `make generate`). Base it on `origin/develop`
once #549 has merged; until then, on `feat/generic-write-contract`, rebased onto `develop` after
#549 merges. Read first: tasks.md §2, design.md PD-4 to PD-11 and D-1 to D-5,
`specs/rp-service-api/spec.md`, `features/write_transformers.feature`,
`features/batch_json_ld.feature`. Stage 2 shares `kit.py` and `router.py` with value-class-mapping
and member-reads-for-jobs: run its impact on `ServiceKit`, `install_service`, `TenantApi._plan`
and `Aggregates` after rebasing on them. Its review is D-4's full review (L1, L2, L3 separately,
L4+L5 as one) and the adversarial tester on 2.2, 2.4 and 2.4b.

## Prompt
Act as the team lead (meaningfy-building:team-lead). Deliver stage 2 of
openspec/changes/generic-write-contract (#528) from handover.md, following epic-delivery and
docs/modules/ROOT/pages/develop/agents.adoc. Do not re-plan; a question that changes the PLAN
comes to me as one round with a recommendation. #540 is out of scope.
