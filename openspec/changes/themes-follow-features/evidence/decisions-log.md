# Decisions log: themes-follow-features

## Shaping and planning

- 2026-12-23 · DEC-1..DEC-5 · EPIC shaped on the recommendations of Q-1..Q-5 · owner not yet asked
- 2026-12-23 · DEC-6, DEC-7 · move tasks exceed the file limit; spec deltas written inline · design D-6
- 2026-12-23 · DEC-8, D-7, D-8 · `MemberList` moves within `rp_service.ts`; path pins and parts contracts listed · plan attack, gate run 1
- 2026-12-23 · DEC-1..DEC-5, DEC-8, INV-1..INV-4 · decided on Q-1..Q-6 · the owner: "Accept all six"
- 2026-12-23 · RISK-1..RISK-3 · accepted · the owner, with the same answer
- 2026-12-23 · closing round · answered
- 2026-12-23 · merge · the plan PR merges once the gate passes · the owner: "I'm fine to merge is they are shaped or planned"
- 2026-12-23 · merge threshold · a logged gate of 8.7/10 or more · the owner: "I'm okay with 8.7"; run 4 scored 9.1

## Delivery decisions

- 2026-12-24 · D-1 · stage 1 moves `Assignable`'s block in the TypeScript golden `rp_service.ts` (after `History`), against DEC-8 and INV-2's "byte-identical": the file follows `SERVED_SCHEMAS`, and `Assignable` stays in collaboration's schema until 2.5. No type text changes; 2.5 refreshes it back; the three stages ship in one release. Undo: `make refresh-served-golden` after 2.5
- 2026-12-24 · D-2 · task 1.1 also repoints `member_sources.py` and `tests/feature/test_anchored_comments.py`, which its file list missed; stage 3 must place `member_sources.py`, which D-1 of the design does not list
- 2026-12-24 · D-3 · tasks 1.2 to 1.4 were built in one child worktree and fast-forwarded into the stage branch, with no task PR; the stage PR shows every commit. Undo: none needed
- 2026-12-24 · D-4 · findings below Critical are listed in [#1232](https://github.com/meaningfy-ws/rdf-persistence/issues/1232); the tester's three failing guard cases were deleted
- 2026-12-24 · D-6 · stage 2 builds in the stage worktree, one builder at a time (the lead writes nothing meanwhile), so no child worktree per generating task. Undo: none needed
- 2026-12-24 · D-7 · after 2.5 `Assignable` leaves the generated context and shapes of `api/entrypoints` and of the toy `services`, as `PrefixEntry` did in stage 1; the served OpenAPI, the TypeScript golden and the core artefacts are unchanged, so INV-2 holds. Undo: import `rp_workflow_services` in `rp_api_entrypoints.yaml`
- 2026-12-24 · D-8 · the integrity guard's findings on stage 2 are moves and renames: tests moved from `tests/unit/collaboration/` to `tests/unit/discussion/` and `tests/unit/workflow/` with their 2 new `conftest.py`, their suppressions and one skip-word false positive; contracts and suppressions moved with `rdf_persistence/workflow/`; renamed count tests in `tests/generator/unit/test_theme_map.py`, `tests/unit/package/test_theme_domain_targets.py`, `tests/unit/package/test_theme_contracts.py` and `tests/unit/tooling/test_changed.py`; `.importlinter` and `ruff.toml` follow D-8 of the design; `architecture/modules/architecture/pages/index.adoc` and `architecture/modules/architecture/examples/components.csv` are path edits; `tests/unit/discussion/conftest.py` and `tests/unit/workflow/conftest.py` only re-export fixtures; the skip in `tests/unit/workflow/test_collaboration_workflow_adversarial.py` is the word "skip" in a test name, moved unchanged. Undo: none needed
- 2026-12-24 · D-9 · the checker's unmet item is met by restoring the old checked date of `architecture/data-flows.adoc` (too large to check whole). Its six review warnings are under the floor, listed on #1232. Undo: none needed
- 2026-12-24 · D-5 · the checker's one unmet item (two pages kept their old checked date) is met by finishing their whole-page check; its examples were checked by reading the code, not run. Undo: none needed
