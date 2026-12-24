> Derives from: [themes-follow-features](proposal.md) (PLAN: [design.md](design.md))

**At each stage start** list `rdf_persistence/collaboration/services/` against
[D-1](design.md#d-1-the-theme-map) (RISK-4), re-run `impact` on the stage's classes, and grep the
importers and pins again: the lists here and in [D-7](design.md#d-7-pins-of-paths-names-and-counts)
are of `92a191876`. A task that runs `make generate` builds in its own worktree (AGENTS guards).
**Test first** in a move: point the tests' imports, patch targets and pins at the new path, see
them fail, then move (a domain or technical module: generate it first,
[D-4](design.md#d-4-the-recipe-for-one-theme) steps 2 and 4). Every task ends with `make lint
check-quality` green, the D-7 pins of its row updated, and no hit for the old path, dotted or
slash, in code, tests and config (`docs/`, `openspec/` and CHANGELOG aside); 1.4, 2.6 and 3.3
extend that search to `docs/` ([DEC-4](proposal.md#key-decisions)). Paths below:
`rp/` = `rdf_persistence/`, `c/` = `rp/collaboration/`, `gen/` = `rdf_persistence_generation/`.

"Registration" = [D-4](design.md#d-4-the-recipe-for-one-theme) step 1, plus one planted-import
test for the theme in `test_theme_contracts.py` (INV-3).

## 1. Stage 1: shared helpers and `prefixes`

- [x] 1.1 Move the shared write helpers to `persistence` · D-1 · DEC-3
  Files: `c/services/toolkit_writes.py` → `rp/persistence/services/`; `decode_typed` out of
  `c/services/discussion.py` into `rp/persistence/services/typed_decoding.py`; importers
  `messaging/services/messagebus.py`, `c/services/{collection_reads,assignments,transitions,
  write_guards,prefixes,discussion}.py`; their `layout_table.py` rows.
  Steps: test first (`test_collaboration_faces.py` pins of `decode_typed`, the D-7 pins of 1.1);
  move; repoint.
  Keep: every body.
  Done when: `make check-architecture` passes and `discussion` is no longer imported by `prefixes`.
  impact: `decode_typed` LOW, 3 direct; `trusted` not in the index.
- [x] 1.2 Register the `prefixes` theme and generate its domain module in it · D-4 · DEC-2
  Files: `rp/prefixes/` (new); registration; `rp/model/rp_prefixes.yaml`,
  `rp/model/rp_collaboration.yaml` (drops the import), `pyproject.toml`; importers `rp/__init__.py`,
  `c/services/prefixes.py`; `test_theme_domain_targets.py`, `test_theme_map.py`.
  Steps: D-4 step 2.
  Keep: the class URIs and the combined core artefacts. Stop and ask if the migrations lock or
  schema version changes (RISK-5).
  Done when: `rp_prefixes`'s classes import from `rp/prefixes/domain/generated/` (requirement
  "Each domain module is generated in its theme").
- [x] 1.3 Move the prefix registry and its technical models into `prefixes` · D-1 · D-4 · DEC-6
  Files: `c/services/prefixes.py` → `rp/prefixes/services/`;
  `rp/model/technical/prefixes/rp_prefixes_services.yaml` (new: `PrefixEntry`, `PrefixList`,
  their slots), `rp_collaboration_services.yaml` (loses them), `pyproject.toml`,
  `rp/schema/services/schema.py` (`SERVED_SCHEMAS`, DEC-8); importers `testkit/prefixes.py`,
  `c/services/collaboration.py`, `api/entrypoints/{openapi_components,prefix_routes,
  route_doc_constants}.py`, `rp/__init__.py`; `layout_table.py`; `test_theme_layout.py` (INV-4).
  Steps: test first (the INV-4 rows); D-4 step 4; move; `make refresh-surface` and check only
  values changed.
  Keep: the served OpenAPI golden and the TypeScript golden, unedited (INV-2).
  Done when: scenario "a feature module's old path" passes for `prefixes`.
  impact: `PrefixRegistry` CRITICAL (fan-in, DEC-6), 8 direct.
- [x] 1.4 Move the prefix tests and close the stage's docs · D-4 · small 0
  Files: `tests/unit/collaboration/test_{prefixes,prefix_rules,prefix_registry_access}.py` →
  `tests/unit/prefixes/` (with `__init__.py`, `conftest.py`); `CHANGELOG.md`; under
  `docs/modules/ROOT/pages/`: `howto/prefix-registry.adoc`, `architecture/data-flows.adoc`,
  `reference/python-api.adoc` (generated); `tests/audit/scenario-map.csv`.
  Done when: `make check-docs check-map` pass, the moved tests collect and pass, and `docs/` has no
  old `prefixes` or helper path.

## 2. Stage 2: `discussion`, then `workflow`

- [x] 2.1 Register `discussion` and generate `rp_discussion` in it · D-4 · DEC-2
  Files: `rp/discussion/` (new); registration; `rp_discussion.yaml`, `rp_collaboration.yaml`,
  `pyproject.toml`; importers of `c.domain.generated`: `rp/__init__.py`,
  `api/entrypoints/{thread_routes,kit_wiring}.py`, `c/services/{collaboration,comment_checks,
  comment_fields,comment_visibility,discussion,transitions}.py`,
  `messaging/services/messagebus.py`, `tests/toy.py`; `test_theme_domain_targets.py`,
  `test_theme_map.py`.
  Done when: `rp_discussion`'s classes import from `rp/discussion/domain/generated/`.
- [x] 2.2 Move the discussion modules · D-1 · D-8 · DEC-6 · after 2.1
  Files: `c/services/{discussion,comment_checks,comment_fields,comment_visibility}.py` →
  `rp/discussion/services/`; importers `c/services/{referrer_reads,collaboration,
  schema_sessions}.py`, `api/entrypoints/{route_assembly,openapi_components}.py`;
  `.importlinter`, `ruff.toml`, `layout_table.py`, `test_theme_layout.py`.
  Keep: bodies. Done when: scenario "a feature module's old path" passes for `discussion`.
  impact: `Discussion` CRITICAL (fan-in, DEC-6), 15 direct.
- [x] 2.3 Move the discussion tests · D-4 · small 0
  Files: `tests/unit/collaboration/test_{collaboration_discussion,
  collaboration_discussion_adversarial,comment_extension,comment_fields,
  comment_fields_adversarial,comment_in_transaction,discussion_visible}.py` →
  `tests/unit/discussion/`; `scenario-map.csv`.
  Done when: `make check-map` passes and the moved tests pass.
- [x] 2.4 Register `workflow` and generate `rp_workflow` in it · D-4 · DEC-2 · after 2.1
  Files: `rp/workflow/` (new); registration; `rp_workflow.yaml`, `rp_collaboration.yaml`,
  `pyproject.toml`; importers of `c.domain.generated`: `rp/__init__.py`,
  `api/entrypoints/kit_wiring.py`, `c/services/{assignee_release,assignments,collaboration,
  transitions,workflow_checks,workflow_guard,workflow_states,workflows}.py`,
  `messaging/services/messagebus.py`, `tests/toy.py`,
  `gen/{behaviour_documents,model_behaviour}.py`, `gen/extensions/asciidoc/roles.py`,
  `gen/uml/services/workflows/{entries,statechart}.py`.
  Steps: D-4 step 2, its order matters here: the generator imports `rp_workflow`.
  Done when: `rp_workflow`'s classes import from `rp/workflow/domain/generated/` (scenario "a
  feature's domain module").
- [x] 2.5 Move the workflow modules and `Assignable` · D-1 · D-8 · DEC-6 · after 2.2, 2.4
  Files: the seven `workflow` modules of D-1 → `rp/workflow/services/`;
  `technical/workflow/rp_workflow_services.yaml` (new), `rp_collaboration_services.yaml`,
  `pyproject.toml`, `schema.py`; importers `rp/__init__.py`,
  `c/services/{collaboration,write_guards}.py`,
  `api/entrypoints/{kit_arguments,kit_collaboration,service,kit,kit_wiring,kit_parts}.py`,
  `gen/{library_interface,behaviour_documents}.py`,
  `gen/uml/services/workflows/statechart.py`; `.importlinter`, `ruff.toml`, `layout_table.py`,
  `test_theme_layout.py`.
  Steps: test first; D-4 step 4; move; `make generate` (a generator input moved);
  `make refresh-surface`.
  Keep: bodies; the goldens. `assignments` logs under its new name (CHANGELOG).
  Done when: scenario "a feature module's old path" passes for `workflow`.
  impact: `Workflows` CRITICAL (fan-in, DEC-6), 33 direct.
- [x] 2.6 Move the workflow tests and close the stage's docs · D-4 · small 0
  Files: `tests/unit/collaboration/test_{workflows,workflows_consistent,collaboration_workflow,
  collaboration_workflow_adversarial,collaboration_assignees,
  collaboration_assignees_adversarial,assignable_principals,assignee_release_service,
  move_ceiling}.py` → `tests/unit/workflow/`; `CHANGELOG.md`; under `docs/modules/ROOT/pages/`:
  `howto/workflow.adoc`, `develop/generator.adoc`, `architecture/{data-flows,index,generation}.adoc`
  (the discussion and workflow paths), `reference/python-api.adoc`; `scenario-map.csv`.
  Done when: `make check-docs check-map` pass, the moved tests pass, and `docs/` has no old
  `discussion` or `workflow` path.

## 3. Stage 3: `reference_collections`

- [x] 3.1 Register `reference_collections`, generate `rp_collections` in it, remove the root
  · D-3 · D-4 · DEC-3
  Files: `rp/reference_collections/` (new); registration; `rp_collections.yaml`;
  `rp/model/rp_collaboration.yaml` and `c/domain/` (deleted); `pyproject.toml`; importers of
  `c.domain.generated`: `rp/__init__.py`, `api/entrypoints/kit_wiring.py`, `tests/toy.py`, the
  collection modules of D-1; `layout_table.py` (the `collaboration` `domain` row goes),
  `test_theme_layout.py`, `test_theme_domain_targets.py` (the two tests of the root go),
  `test_theme_map.py`, `test_schema.py`, `test_rp_model.py`.
  Keep: the combined core artefacts. Done when: no code, test or config file names
  `rp_collaboration.yaml` (the docs follow in 3.3).
- [ ] 3.2 Move the collection modules and `MemberList` · D-1 · D-8 · DEC-6 · DEC-8 · after 3.1
  Files: the eight modules of D-1 → `rp/reference_collections/services/`;
  `technical/reference_collections/rp_reference_collections_services.yaml` (new: `MemberList`,
  its slots, `hidden_count`), `rp_collaboration_services.yaml` (imports it), `pyproject.toml`,
  `schema.py`; importers `rp/__init__.py`, `c/services/{collaboration,write_guards}.py`,
  `api/entrypoints/{aggregate_routes,route_assembly,reach_queries,openapi_components}.py`;
  `technical/api/rp_api_entrypoints.yaml` (description only); `.importlinter`, `ruff.toml`, `layout_table.py` (the `Placed` row of
  `MemberList`), `test_theme_layout.py`, `test_theme_contracts.py`.
  Steps: test first; D-4 step 4; move; `make refresh-surface`; `make refresh-served-golden` and
  check the diff moves the `MemberList` block of `rp_service.ts` only and leaves `openapi.json`.
  Keep: bodies. Done when: scenario "a feature module's old path" passes for
  `reference_collections`.
  impact: `ReferenceCollections` CRITICAL (fan-in, DEC-6), 9 direct.
- [ ] 3.3 Move the collection tests and close the docs · D-4 · small 0
  Files: `tests/unit/collaboration/test_{collaboration_cascade,collaboration_collections,
  collaboration_collections_adversarial,collaboration_nested_reads,collaboration_nesting,
  collaboration_nesting_adversarial,collaboration_nesting_cycles,collection_class,
  collections_of_slots,collections_slots,member_source,membership_rule_slots}.py` →
  `tests/unit/reference_collections/`; `CHANGELOG.md`; under `docs/modules/ROOT/pages/`:
  `howto/{store-and-read,generate}.adoc`, `develop/index.adoc`,
  `architecture/{data-flows,index,generation}.adoc`, `reference/python-api.adoc`;
  `scenario-map.csv`.
  Done when: `make check-docs check-map CHANGE=themes-follow-features` pass and `docs/` has no
  moved path, `rp_collaboration.yaml` included.

## Moved and rewritten tests

| Tests | CI lane after | Still proves |
|---|---|---|
| the files moved by 1.4, 2.3, 2.6, 3.3 | unit (`tests/unit/`), as before | the same assertions; only paths and imports change |
| the two `rp_collaboration` root tests in `test_theme_domain_targets.py` (removed, 3.1) | none | nothing to prove: the root is gone; each module's package stays pinned by `ANNOTATIONS` |
| the pins of D-7 | unit, generator unit | the same guard over the new names |

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [x] 2.6 · [x] 3.1 · [ ] 3.2 · [ ] 3.3

## Verification

Per stage: `make check-all`, `make test-containers` (adapters and importers changed), the goldens
(DEC-8) and `public-surface.json` key set unchanged. Whole change: `make check-map
CHANGE=themes-follow-features`, `openspec validate themes-follow-features --strict`.
