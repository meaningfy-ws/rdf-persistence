# Hand-over: tenant-prefix-registry, after stage 1

## Done

Stage 1 (tasks 0.1, 1.1 to 1.8), PR #674 (merged after this note): the `rp_prefixes` module, the two
errors, `PrefixDeclarations` and `PrefixRegistry`, `Collaboration.prefixes`, `declare_prefixes`, the
exports, the stage-1 scenarios.

## Decided since the PLAN

DD-1 to DD-10; F-1 to F-3 accepted, the rest under the floor (`design.md`, Delivery decisions).

## Open

- Stage 2 removes the `@stage2` tags and the `pytest_bdd_apply_tag` hook in `tests/feature/conftest.py`
  (DD-8), and un-skips F4, F5, F8.
- The concurrency clause of `rp-prefix-registry` ("two writes at once") is proven only by T7 (2.5).
- `rdf_persistence/testkit/__init__.py`: `declare_prefixes` sits first in `__all__` (cosmetic).
- 2.2 moves `test_problems.py`'s two rows to `invalid-prefix-declaration` 422 and `prefix-taken` 409.
- The stage's full review (L1, L2, L3 separate, L4+L5 one) runs once after stage 2 (DD-10).
- `make reindex` queued behind other sessions for over 30 minutes at stage start (DD-6): start it
  first.

## Next

Stage 2, task 2.1 (lead, alone, in the stage worktree: `rp_api_entrypoints.yaml` and `problems.py`
`_ROWS` in one commit, then `make generate`). Read first: `tasks.md` § 2, `design.md` D-2, D-4, D-5,
D-7, DD-5, DD-8, DD-10, `specs/rp-service-api/spec.md`, `inputs/plan-detail.md` § 2 and § 6.

## Prompt

Act as the team lead (meaningfy-building:team-lead). Deliver stage 2 of
openspec/changes/tenant-prefix-registry from handover.md, in a new worktree
.worktrees/tenant-prefix-registry-2 on branch feat/tenant-prefix-registry-routes from origin/develop;
then archive, sync the specs, set row 37 of openspec/changes/README.md to "delivered", comment on
#653 and draft the note for #187.
