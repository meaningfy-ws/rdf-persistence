> Derives from: EPIC `assignee-release-hardening` (proposal.md), issue #460. Decisions: DEC-1 to DEC-13 (proposal.md), D-1 to D-9 (design.md).

Every task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body
`Refs: assignee-release-hardening <task> <D-n>`. Builders never commit, never run `make generate`,
`uv sync` or the full lanes; the lead does. No model change. One stage.

## 1. Stage 1: release on every path, narrowly and visibly

Wave A: 1.1 ∥ 1.2 (disjoint files). Wave B: 1.3 ∥ 1.4 ∥ 1.5. Wave C: 1.6, then 1.7.

- [x] 1.1 `Tenancy.caller_access` (services; [D-2](design.md#d-2), DEC-9). Files:
  `rdf_persistence/tenancy/services/tenancy.py`, `tests/unit/tenancy/test_tenancy.py`. Test first:
  T1. Accept: T1 passes; no `_access_of` left (`grep`).
- [x] 1.2 Refactors (services; [D-8](design.md#d-8)). Files: `collaboration/services/{workflows,
  assignments,transitions,aggregate_activities,collaboration}.py`, `schema/services/vocabulary.py`,
  `persistence/services/listing.py`, `ruff.toml`, the listing test file holding `BadQuery` cases.
  Test first: T14 (red on the U+00A0 case), unit tests of `assignees_of`, `with_root_values`,
  `workflow_of` in `tests/unit/collaboration/test_workflows.py` (a positive and a negative case
  each). Accept: those pass; every existing test unchanged and green; `make lint` passes without
  the two file waivers.
- [x] 1.3 The release itself (services; [D-4](design.md#d-4), [D-5](design.md#d-5),
  [D-6](design.md#d-6)), after 1.2. Files: `collaboration/services/assignments.py`,
  `tests/unit/collaboration/test_assignee_release_service.py` (new; fixtures from
  `tests/unit/collaboration/assignees_world.py`); by [D-12](design.md#d-12) also D-2 itself:
  `api/entrypoints/kit.py` (`release_assignees`), `collaboration/services/collaboration.py`
  (remove `release_unreadable`), `tests/unit/collaboration/test_private_transaction_pieces.py`.
  Test first: T2, T3, T4, T5, T7. Accept: they pass; no `except Exception` and no `assert` in
  `assignments.py`; the existing `tests/unit/api/test_assignee_release.py` green. The tester runs
  after its commit ([D-11](design.md#d-11)).
- [x] 1.4 `migrate_shared` says when grants were migrated (services; [D-3](design.md#d-3)), after
  1.1. Files: `tenancy/services/migration_runner.py`, `tests/unit/tenancy/test_migration_runner.py`.
  Test first: T8 (a chain with `grant_roles` → `True`; without → `False`; the application database
  never counts). Accept: T8 and the existing runner tests pass.
- [x] 1.5 Missing tests of `assign` and the queue (tests only; [design.md#tests](design.md#tests)),
  after 1.2. Files: `tests/unit/collaboration/test_collaboration_assignees.py` (T11, the history
  rewrite), `tests/feature/assignees.feature` and `tests/feature/test_assignees.py` (T12, copied
  from `features/assignee_release_hardening.feature`). Accept: they pass with no production change;
  a red one stops the builder and goes to the lead (a defect outside the plan).
- [x] 1.6 The kit, the route, the start-up (entrypoints; [D-1](design.md#d-1),
  [D-2](design.md#d-2), [D-3](design.md#d-3)), after 1.1, 1.3, 1.4. Files:
  `api/entrypoints/{kit,router,service}.py`, `tests/unit/api/test_assignee_release.py`,
  `tests/feature/assignees.feature` and `test_assignees.py` (T13). D-2 went to 1.3
  ([D-12](design.md#d-12)). Test first: T6, T9, T10, T13, and the rewrites of
  `test_assignee_release.py` listed in design.md#tests. Accept: they pass; the route answers as
  before (its existing tests unchanged).
- [x] 1.7 Docs, map, CHANGELOG (lead or docs builder; [D-7](design.md#d-7)), after 1.6. Files:
  `docs/modules/ROOT/pages/user-manual/access.adoc`, `howto/workflow.adoc` (the re-add limit, and
  the rewrite of the release paragraph and its limits, l.427-437, named in D-7), `CHANGELOG.md`,
  `tests/audit/scenario-map.csv`. Accept: `make check-docs` (checker); one map row per new spec
  scenario and the two T14 cases.

## Roadmap

- [x] 1.1 ∥ 1.2 · [x] 1.3 ∥ 1.4 ∥ 1.5 · [x] 1.6 · [x] 1.7 · [x] review (P-0005, D-10) ∥
  checker · [x] fix to the floor (D-15) · [x] `make check-all` · [x] PR #512

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head (no
adapter changes, so no `make test-containers`); the checker: `make check-docs`;
`openspec validate assignee-release-hardening --strict`. The PLAN is gated (`evidence/clarity-gate.md`).
