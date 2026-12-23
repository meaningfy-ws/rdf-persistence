> Derives from: [themes-follow-features](proposal.md) (PLAN: [design.md](design.md))

**At each stage start** list `rdf_persistence/collaboration/services/` against
[D-1](design.md#d-1-the-theme-map) (RISK-4), re-run `impact` on the stage's classes, and grep the
importers again: the lists below are of `92a191876`. A task that runs `make generate` builds in
its own worktree (AGENTS guards). **Test first** in a move: point the tests' imports, patch
targets and pinned lists at the new path, see them fail, then move. Every task ends with `make lint
check-quality` green and no hit for the old dotted path outside CHANGELOG and archives (DEC-4).
Paths below: `rp/` = `rdf_persistence/`, `c/` = `rp/collaboration/`, `gen/` =
`rdf_persistence_generation/`.

"Theme registration" ([D-4](design.md#d-4-the-recipe-for-one-theme) step 1): `.importlinter`
(`themes-layered`, `themes-ordered`, `toolkit-route-modules`), `tests/changed.py`, the pinned theme
lists in `tests/unit/tooling/test_changed.py` and `tests/unit/package/`, and one planted-import
test for the theme in `test_theme_contracts.py` (INV-3).

## 1. Stage 1: shared helpers and `prefixes`

- [ ] 1.1 Move the shared write helpers to `persistence` · D-1 · DEC-3
  Files: `c/services/toolkit_writes.py` → `rp/persistence/services/`; `decode_typed` out of
  `c/services/discussion.py` into `rp/persistence/services/typed_decoding.py`; importers
  `messaging/services/messagebus.py`, `c/services/{collection_reads,assignments,transitions,
  write_guards,prefixes,discussion}.py`; their `layout_table.py` rows.
  Steps: test first (`test_collaboration_faces.py` pins of `decode_typed`, the two tests importing
  `toolkit_writes`); move; repoint.
  Keep: every body.
  Done when: `make check-architecture` passes and `discussion` is no longer imported by `prefixes`.
  impact: `decode_typed` LOW, 3 direct; `trusted` not in the index.
- [ ] 1.2 Register the `prefixes` theme and generate its domain module in it · D-4 · DEC-2
  Files: `rp/prefixes/{__init__,domain/__init__}.py` (new); theme registration;
  `rp/model/rp_prefixes.yaml` (`python_package`), `rp/model/rp_collaboration.yaml` (drops the
  import), `pyproject.toml`; `rp/__init__.py`, `c/services/prefixes.py`,
  `gen/` manifests by `make generate`; `test_theme_domain_targets.py`, `test_theme_map.py`,
  `test_hard_check.py` package and target lists.
  Steps: test first; `make generate`; delete the stale `c/domain/generated/rp_prefixes.py`.
  Keep: the class URIs and the combined core artefacts. Stop and ask if the migrations lock or
  schema version changes (RISK-5).
  Done when: `rp-generation` scenario "each domain module in its theme" holds for `rp_prefixes`.
- [ ] 1.3 Move the prefix registry and its technical models into `prefixes` · D-1 · D-4 · DEC-6
  Files: `c/services/prefixes.py` → `rp/prefixes/services/`;
  `rp/model/technical/prefixes/rp_prefixes_services.yaml` (new: `PrefixEntry`, `PrefixList`,
  their slots), `rp_collaboration_services.yaml` (loses them), `pyproject.toml`,
  `rp/schema/services/schema.py` (`SERVED_SCHEMAS`); importers `testkit/prefixes.py`,
  `c/services/collaboration.py`, `api/entrypoints/{openapi_components,prefix_routes,
  route_doc_constants}.py`, `rp/__init__.py`; `layout_table.py`; `test_theme_layout.py` (INV-4).
  Steps: test first (the INV-4 rows); move; `make generate`; `make refresh-surface` and check
  only values changed.
  Keep: the served OpenAPI golden and the TypeScript golden, unedited (INV-2).
  Done when: scenario "a feature module's old path" passes for `prefixes`.
  impact: `PrefixRegistry` CRITICAL (fan-in, DEC-6), 8 direct.
- [ ] 1.4 Move the prefix tests and close the stage's docs · D-4 · small 0
  Files: `tests/unit/collaboration/test_{prefixes,prefix_rules,prefix_registry_access}.py` →
  `tests/unit/prefixes/` (with `__init__.py`, `conftest.py`); `CHANGELOG.md`;
  `docs/…/howto/prefix-registry.adoc`, the generated `reference/python-api.adoc`;
  `tests/audit/scenario-map.csv`.
  Done when: `make check-docs check-map` pass and the moved tests collect and pass.

## 2. Stage 2: `discussion`, then `workflow`

- [ ] 2.1 Register `discussion` and generate `rp_discussion` in it · D-4 · DEC-2
  Files: `rp/discussion/…` (new); theme registration; `rp_discussion.yaml`,
  `rp_collaboration.yaml`, `pyproject.toml` (before the targets that import it); importers of
  `c.domain.generated.rp_discussion`: `rp/__init__.py`, `api/entrypoints/thread_routes.py`,
  `c/services/{collaboration,comment_checks,comment_fields,comment_visibility,discussion,
  transitions}.py`, `messaging/services/messagebus.py`; the generation tests of 1.2.
  Done when: as 1.2 for `rp_discussion`.
- [ ] 2.2 Move the discussion modules · D-1 · DEC-6 · after 2.1
  Files: `c/services/{discussion,comment_checks,comment_fields,comment_visibility}.py` →
  `rp/discussion/services/`; importers `c/services/{referrer_reads,collaboration,
  schema_sessions}.py`, `api/entrypoints/{route_assembly,openapi_components}.py`;
  `.importlinter` parts contracts, `ruff.toml`, `layout_table.py`, `test_theme_layout.py`.
  Keep: bodies. Done when: scenario "a feature module's old path" passes for `discussion`.
  impact: `Discussion` CRITICAL (fan-in, DEC-6), 15 direct.
- [ ] 2.3 Move the discussion tests · D-4 · small 0
  Files: `tests/unit/collaboration/test_{collaboration_discussion,
  collaboration_discussion_adversarial,comment_extension,comment_fields,
  comment_fields_adversarial,comment_in_transaction,discussion_visible}.py` →
  `tests/unit/discussion/`; `scenario-map.csv`.
  Done when: `make check-map` passes and the moved tests pass.
- [ ] 2.4 Register `workflow` and generate `rp_workflow` in it · D-4 · DEC-2 · after 2.1
  Files: `rp/workflow/…` (new); theme registration; `rp_workflow.yaml`,
  `rp_collaboration.yaml`, `pyproject.toml`; importers of `c.domain.generated.rp_workflow`:
  `rp/__init__.py`, `c/services/{assignee_release,assignments,collaboration,transitions,
  workflow_checks,workflow_guard,workflow_states,workflows}.py`,
  `messaging/services/messagebus.py`, `gen/{behaviour_documents,model_behaviour}.py`,
  `gen/extensions/asciidoc/roles.py`, `gen/uml/services/workflows/{entries,statechart}.py`.
  Done when: as 1.2 for `rp_workflow`.
- [ ] 2.5 Move the workflow modules and `Assignable` · D-1 · DEC-6 · after 2.2, 2.4
  Files: the seven `workflow` modules of D-1 → `rp/workflow/services/`;
  `technical/workflow/rp_workflow_services.yaml` (new), `rp_collaboration_services.yaml`,
  `pyproject.toml`, `schema.py`; importers `rp/__init__.py`,
  `c/services/{collaboration,write_guards}.py`,
  `api/entrypoints/{kit_arguments,kit_collaboration,service,kit,kit_wiring,kit_parts,
  route_doc_constants}.py`, `gen/{library_interface,behaviour_documents}.py`,
  `gen/uml/services/workflows/statechart.py`; `.importlinter` (`workflow-parts`), `ruff.toml`,
  `layout_table.py`, `test_theme_layout.py`.
  Steps: test first; move; `make generate` (a generator input moved); `make refresh-surface`.
  Keep: bodies; the goldens. `assignments` logs under its new name (CHANGELOG).
  Done when: scenario "a feature module's old path" passes for `workflow`.
  impact: `Workflows` CRITICAL (fan-in, DEC-6), 33 direct.
- [ ] 2.6 Move the workflow tests and close the stage's docs · D-4 · small 0
  Files: `tests/unit/collaboration/test_{workflows,workflows_consistent,collaboration_workflow,
  collaboration_workflow_adversarial,collaboration_assignees,
  collaboration_assignees_adversarial,assignable_principals,assignee_release_service,
  move_ceiling}.py` → `tests/unit/workflow/`; `CHANGELOG.md`; `docs/…/howto/workflow.adoc`,
  `reference/python-api.adoc`; `scenario-map.csv`.
  Done when: `make check-docs check-map` pass and the moved tests pass.

## 3. Stage 3: `reference_collections`

- [ ] 3.1 Register `reference_collections`, generate `rp_collections` in it, remove the root
  · D-3 · DEC-3
  Files: `rp/reference_collections/…` (new); theme registration;
  `rp_collections.yaml`; `rp/model/rp_collaboration.yaml` and `c/domain/` (deleted);
  `pyproject.toml`; importers of `c.domain.generated.rp_collections`: `rp/__init__.py` and the
  collection modules of D-1; `layout_table.py`, `test_theme_domain_targets.py` (the two tests of
  the root go), `test_theme_map.py`, `test_schema.py`, `test_rp_model.py`,
  `test_hard_check.py`.
  Keep: the combined core artefacts. Done when: no file names `rp_collaboration.yaml` but
  CHANGELOG and archives.
- [ ] 3.2 Move the collection modules and `MemberList` · D-1 · DEC-6 · after 3.1
  Files: the eight modules of D-1 → `rp/reference_collections/services/`;
  `technical/reference_collections/rp_reference_collections_services.yaml` (new: `MemberList`,
  its slots, `hidden_count`), `rp_collaboration_services.yaml` (imports it), `pyproject.toml`,
  `schema.py`; importers `rp/__init__.py`, `c/services/{collaboration,write_guards}.py`,
  `api/entrypoints/{aggregate_routes,route_assembly,reach_queries,openapi_components,
  route_doc_constants}.py`; `.importlinter` (`collaboration-rule-parts`, `collaboration-layers`),
  `ruff.toml`, `layout_table.py`, `test_theme_layout.py`, `test_theme_contracts.py`.
  Keep: bodies; the goldens. Done when: scenario "a feature module's old path" passes for
  `reference_collections`.
  impact: `ReferenceCollections` CRITICAL (fan-in, DEC-6), 9 direct.
- [ ] 3.3 Move the collection tests and close the docs · D-4 · small 0
  Files: `tests/unit/collaboration/test_{collaboration_cascade,collaboration_collections,
  collaboration_collections_adversarial,collaboration_nested_reads,collaboration_nesting,
  collaboration_nesting_adversarial,collaboration_nesting_cycles,collection_class,
  collections_of_slots,collections_slots,member_source,membership_rule_slots}.py` →
  `tests/unit/reference_collections/`; `CHANGELOG.md`;
  `docs/…/{howto/store-and-read,develop/index,architecture/index,architecture/generation,
  howto/generate}.adoc`, `reference/python-api.adoc`; `scenario-map.csv`.
  Done when: `make check-docs check-map CHANGE=themes-follow-features` pass.

## Moved and rewritten tests

| Tests | CI lane after | Still proves |
|---|---|---|
| the files moved by 1.4, 2.3, 2.6, 3.3 | unit (`tests/unit/`), as before | the same assertions; only paths and imports change |
| the two `rp_collaboration` root tests in `test_theme_domain_targets.py` (removed, 3.1) | none | nothing to prove: the root is gone; each module's package stays pinned by `ANNOTATIONS` |
| the pinned lists (themes, packages, contracts, layout) | unit, generator unit | the same guard over the new names |

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 2.1 · [ ] 2.2 · [ ] 2.3 · [ ] 2.4 · [ ] 2.5 · [ ] 2.6 · [ ] 3.1 · [ ] 3.2 · [ ] 3.3

## Verification

Per stage: `make check-all`, `make test-containers` (adapters and importers changed), the goldens
and `public-surface.json` key set unchanged. Whole change: `make check-map
CHANGE=themes-follow-features`, `openspec validate themes-follow-features --strict`.
