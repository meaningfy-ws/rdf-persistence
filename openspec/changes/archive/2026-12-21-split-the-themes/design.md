> Derives from: EPIC `split-the-themes` (proposal.md); `module-size-and-layers` DEC-7, follow-ups
> F4 #819, F5 #820, F6 #821, F7 #822. Decisions DEC-1 to DEC-17 are the EPIC's
> ([proposal.md#key-decisions](proposal.md#key-decisions)); D-1 to D-14 below are the PLAN's. The
> owner's answers: [inputs/qa.md](inputs/qa.md) (four rounds and the gate's question, 2026-12-05). Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Read on `develop` at `e15eea4bd` (2026-12-05), five readers, one per stage, read-only.
**Re-checked on `develop` at `43228c953` (2026-12-09, after #1045), stages 2 to 4b, by the
planner:** every path, module, symbol, contract and size below is that commit's, but where a row
says otherwise. A line number (`:NNN`) is that commit's where this re-check touched the row, else
still `e15eea4bd`'s; each stage's first task re-reads every one (D-14).

- The 22 modules of [inputs/seed.md](inputs/seed.md) held 11,130 lines. Stage 1 split four (#870);
  the eighteen of stages 2 to 4b hold 9,012 lines on `43228c953` (each size in its D row).
  `split-the-session` (B4) is delivered (#826, #837, #844, #849): `Clock`, `utc_now`, `OnCommit`
  live in `persistence/services/session_scope.py`, `WriteGuard` in `guard_port.py`, `Stored` and
  `READ_GRAPH` in `aggregate_reads.py`, `Transaction` in `transaction.py`.
- The changes whose result the maps assumed (DEC-10), as delivered:

  | Change | Module | As delivered (checked on `43228c953`) |
  |---|---|---|
  | B10 `generator-boundary` (#839, #847, #854) | `schema_structure.py` | as assumed: 686 lines; `listable_slots`, `family_kinds`, `family_listable_slots` in; the manifest reads `library_interface.READING` (`manifest.py:30`, `:99`). The `__getattr__` shim is gone (0.35.0, `consumer-upgrade-fixes` task 1.3) |
  | B14 `robustness-at-run-time` stages 1 and 3 (#831, #841) | `tenant_dump.py`, `tenancy.py`, the tools | the tools in `test-control/rdf_persistence_test_control/` (stage 1 of this change split them). Not as assumed: the dump archive's stream code went to a new module, `tenancy/services/tenant_archive.py` (287 lines: `_open_writer`, `_add`, `_Budget`, `_Counted`, `_Head`, `_blobs_async`, `_readable` … `_finish`; B14 DD-7, `435e6c650`); `tenant_dump.py` keeps `dump`, `restore`, `_head`, `_migrated` and the three checks (340 lines). `_moved`, `_nquads` are module functions of `tenancy.py` (`:1039`, `:1048`) |
  | B14 stage 2 (delivered on its branch `feat/robustness-at-run-time-2`, no PR yet on 2026-12-09) | `api/services/aggregates.py`, `session.py` | moves nothing of this change; edits `aggregates.py` (an importer of `WriteTransformers`, `run_write_transformers`) |
  | B5 `enforcement-in-the-core` (#838, #845, #883, #886) | `access.py`, `tenancy.py`, the collaboration modules, `messagebus.py` | as assumed: `load_role_definitions` returns `load_policy(path).roles` (`access.py:76`); `policy_file.py` (151 lines) holds `_ROLE_KEY`, `_definition`; `readable_slots` left `access.py`; `guard: ScopeGuard | None` on `Tenancy._session` (`:216`); the bus's observers run in `trusted(session, "observe")` (`messagebus.py:220`). Not as assumed: the `assignees` reader is `Session.assignees`, not on `Tenancy`; `mint_iri` moved from `discussion.py` to `toolkit_writes.py`; the store-name checks moved to `tenancy/services/store_wiring.py` (`checked_stores`, `_refuse_bad_store_name`; DD-29); `CollectionCheck`, `exact_heads` to `collaboration/services/collection_check.py` and `rule_filters`, `rule_plan` to `collection_rules.py` (DD-31) |
  | B6 `split-the-api-kit` (#902, #906, #916, #936, #943) | `tenant_dump.py`, the kit, the router | as assumed: the kit's `Tenancy(...)` call is in `kit_wiring.py:211`; the patch target is `kit_tenants.tenant_dump.restore` (`test_toolkit_wiring_adversarial.py:93`); the router and OpenAPI are split by route family |

  Since the PLAN, other changes grew modules here: `collaboration-for-clients` (`Iris.account_of`,
  `Assignments.change_self`, `assignable_principals`, `Collaboration.take`, `drop`),
  `model-extension` stage 1 (`discussion.py` +140: anchors and a joined transaction),
  `fine-grained-access` stages 1 and 2 (`write_guards.py`, `reference_collections.py`), #933
  (`schema_structure.is_client_written`), #977 (`AccessRules.grantable`). Each D row says what it
  changes.
- Seven structure pins name modules by path and follow every move: `test_module_size.py`
  (`CEILINGS`, `PACKAGES`), `tests/unit/layout_table.py` (a `created=` row per new module, else
  "has no row in LAYOUT"), `test_lazy_exports.py` (`HEAVY`), `test_model_guard.py`
  (`HAND_WRITTEN`), `tests/unit/collaboration/test_private_transaction_pieces.py`,
  `tests/unit/migrations/test_term_models.py` (the placeholder scan's module list, `:270`) and
  `tests/fixtures/public-surface.json`.
- `docs/tools/reference.py:231-240` (`listed_members`) lists a class's own members and those of
  its private toolkit bases (it walks the MRO), so a public method that stays on a face as a
  delegate stays in `python-api.adoc`.
- The manifest's library inputs are the modules of `library_interface.READING`
  (`rdf_persistence_generation/library_interface.py:21-29`): `schema.py`, `schema_structure.py`,
  `vocabulary.py`, `core/services/artifacts.py`, `core/domain/sparql.py`,
  `iris/domain/layout.py`, `persistence/services/list_parameters.py`.
- **The refactors before stage 3** (owner, 2026-12-09): #914, #920, #921, #922, #923 and #924
  run before stage 3, so stage 3 starts after all six have merged. Where they touch this change's
  files: #923 edits `migrations.py` (`:355`, stage 2 splits the module) and adds `v.registry_terms`
  sites, as #921 does in `sparql_catalogue.py`, so stage 3's qualifier list (D-10) grows; #920
  splits `listing.py` and `mapper.py` (task 3.3 repoints `listing.py`'s `AGGREGATE_ROOT` import;
  D-8's `GraphDecoder` names `Mapper.from_graph`); #914 reworks `transaction.py` and
  `commit_state.py` (300 lines, at the limit; D-8's size rule), where stage 3 changes a `v.`
  qualifier (`commit_state.py:194`) and stage 4b's D-8 edits `placed_activity` (`:283`); #922 edits
  `session_scope.py`, where stage 2's D-9 adds `SessionInvariants`; #924 edits
  `public-surface.json`, whose module rows every stage edits. Stages 2, 4a and 4b are not ordered
  against them by that decision; D-14's in-delivery rule applies to the overlaps.

## Goals / Non-Goals

**Goals:** every module of the 22 at or under 300 lines and out of `CEILINGS`; each split by
responsibility into collaborators or pure-function modules behind an unchanged face (DEC-15);
the three redesigns of DEC-5; each stage green on its own.

**Non-Goals:** the EPIC's no-gos; the theme move (`themes-follow-features`); F1, F2, F3's modules.

## Decisions

### D-1

**The split rule** (DEC-15, `cosmic-python`). Applied to every map below, and by the lead to any
drift (D-14):

1. **A part is a responsibility**, named for what it holds: a class built with what it needs
   (the store, a mapper, callables such as `get` or `tenant_session`; never the whole face) and
   holding the state only it uses; or a module of pure functions over one concept.
2. **A face composes, it does not inherit.** The face's constructor builds its parts; each public
   member it keeps is its own body or a one-line delegate whose docstring keeps its first sentence
   (what `reference.py` prints). No class is cut into base classes to fit a file.
3. **Below 60 lines a part is a splinter** unless it is a concept other modules import on their
   own (`workflow_states`, `queue_rule`): it joins its nearest responsibility.
4. **Collaborators receive callables, not the face** (the `Cascade` precedent of B4), so no part
   imports its face, not even under `TYPE_CHECKING`: D-2 to D-6 need no such edge (D-11).
5. **A private name another module imports becomes public in its new home** (B4's
   `_filters` → `find_filters.filters`), but for the D-10 rows that keep a private name a test
   reaches.
6. **A logger keeps its name, injected** (`cosmic-python` CC-DIP). `test_log_calls.py:11`,
   `:60-73` allows only `log = logging.getLogger(__name__)` at module level, so a part cannot
   name the face's logger itself. The face keeps its `log` and passes it to each part that logs,
   as the constructor argument `log: logging.Logger`; the part calls `self._log.<level>(...)`.
   `test_log_calls.py` is extended (a D-10 pin) to check calls on `self._log` in the one logging
   style as it checks calls on `log`, so the style rule still covers them. The parts that log:
   `tenant_resources`, `database_migration`, `assignee_release`. Met on `43228c953`:
   `test_log_calls.py` already checks `self._log` calls (`INJECTED_LOGGER`, `:15-26`), so no
   stage edits it.

Estimates below are the readers' from source ranges; the guard measures. Named fallbacks: a face
over 300 shortens the docstrings of its delegates to their first sentence; a part over 300 splits
by the next responsibility its row names. Any other overrun stops the task and goes back to the
planner (DEC-10).

### D-2

**Stage 1, the testkit** (waits: B4 merged; B14 stage 3 merged). `fakes.py` stays in the wheel;
the three tools are mapped at their B14 home, `test-control/rdf_persistence_test_control/`.

| Module | Holds (from) | Est. |
|---|---|---|
| `testkit/fake_instruments.py` | `_Instrumented` `:66-100`; the update splitter `_OPEN_BRACE` … `_PROLOGUE` `:108-114`, `operations` (was `_operations` `:117`), `plain_strings` (`:130`), `Hold` (was `_Hold` `:139-186`) | 140 |
| `testkit/fake_store.py` | `_IN_CALLBACK` `:189`, `_ReadHook` `:194`, `_run_callback` `:203`, `FakeStore` `:207-402` | 245 |
| `testkit/fake_ports.py` | `FakeFileStore` `:405-461`, `FakeIdentity` `:464-529` | 140 |
| `testkit/fake_reader.py` | `FakeAggregateReader` `:585-680` | 105 |
| `testkit/fake_event_bus.py` | `Message` `:59`, `InMemoryBroker` `:683`, `InMemoryEventBus` `:691-737` | 65 |
| `testkit/fakes.py` (face) | `FAKE_DATABASE`, `FAKE_TENANT`, `FAKE_PRINCIPAL` `:61-63`, `fake_session` `:533-582` | 85 |
| `queue_rule.py` | `RESERVED_SLOTS`, `ELASTIC_FLOOR`; `Demand` `:55`, `_wide_max`, `admit` `:71`, `_admit_elastic`, `_admit_ranged`, `mem_available_mb` `:110` (the pure admission rule) | 80 |
| `queue_slots.py` | `RETRY_SECONDS` … `LABEL_WORDS` `:31-35`; `_holder_line` … `_collect` `:130-274` (locks, records, the plan) | 175 |
| `run_queue.py` (face) | `__all__ = ["main", "workers"]`, the settings and constants, `workers` `:39`, `slot_count`, `read_meminfo`, `lock_path` `:125`, `_Settings` … `main` `:277-` | 200 |
| `selection_files.py` | `DATA` … `SIDE_FILES` `:60-64`, the messages `:75-88`, `worktree_lock` `:91`, the seed-file helpers `:113-174`, `_seed_packages`, `check`, `check_file`, `current_packages` `:307-343` | 160 |
| `seed_cache.py` | `ENTRY_SUFFIX` … `TEMPORARY_MAX_AGE` `:69-72`, `default_cache_dir` `:177` … `_store_or_warn` `:239` | 85 |
| `selection_data.py` (face) | its `__all__` (15 names, DEC-16: the moved ones imported and listed), the exits, `swap` `:242`, `seed` `:278`, `_miss`, `restore` `:351`, `main` `:385`; imports `_delete_seed_files` by name (the patch at `test_selection_data.py:289` acts on the face) | 220 |
| `changed_git.py` | `SHA_FORM`, `GitError` `:87`, `_git` `:231`, `changed_files`, `changed_since`, `seed_commit` `:240-264` | 70 |
| `changed_selection.py` | `DIST`, `TESTMON`, `NO_DATA_HINT` `:70-72`, `Classifier` `:75` … `plan` `:228` (the pure planner) | 170 |
| `changed_tests.py` (face) | its `__all__` (10 names, DEC-16), the exits, `UsageError`, `Runner`, `DataState`, `Lock`, `_run_pytest`, `main` … `:267-402` (the patch at `test_changed_tests.py:399` replaces `subprocess.run`, wherever it is called) | 220 |

Orders: `fakes > fake_store | fake_ports | fake_reader | fake_event_bus > fake_instruments`;
`run_queue > queue_slots > queue_rule`; `selection_data > seed_cache > selection_files`;
`changed_tests > changed_selection | changed_git > selection_files`.

### D-3

**Stage 2, tenancy and migrations** (waits, all met on `43228c953`: B4 #849; B14 stage 1 #831;
B5 stage 2 #883; B6 #943). Move PR. `tenancy.py` measures 1,058 lines.

| Module (`tenancy/services/`) | Holds (from `tenancy.py`) | Est. |
|---|---|---|
| `tenant_sessions.py` | `TenantSessions`, built with the session options and `keys` (`:191`): `open` (was `_session` `:205-239`, with the `guard` parameter B5 added, `:216`), `add_root` (was `_add_root` `:327`), `replace_root` (was `_replace_root` `:336`) | 110 |
| `tenant_routing.py` | `DEFAULT_STORE` `:104`, `store_name_in` `:108`; `TenantRouting` (owns the store-name cache of `:186`, takes no record reader; built with the stores `checked_stores` returns, which stays in `store_wiring.py` with `_refuse_bad_store_name`): `stores` `:394`, `known_name` (the cache read of `store_name_of`), `store_of_name`, `wired` (was `_wired` `:418`), `remember`, `forget` | 75 |
| `access_records.py` | `ASK_RECORDS`, `CONSTRUCT_RECORDS`, `RECORD_DESCRIPTION` `:97-101`; `AccessRecords` (holds `rules`, the grant validators and the routing's `remember` callable, which `_records` `:760` calls): `has_access_records` `:428`, `new_record` (was `_new_record` `:562`), `has_record`, `get` `:733`, `read`, `decoded`, `records`, `tenant_of`, `access_records`, `set_grants` `:863`, `replaced`, `tenants` `:897`, `visible_tenants`, `caller_access` `:940`, `database_names` `:998` | 215 |
| `application_database.py` | `other_database_types` (was `_other_database_types` `:121`); `ApplicationDatabase` (the types and listings `:192-196`): `session` (the face's `application_session` `:286`), `iri` (`application_iri` `:312`), `name` (`application_database` `:360`), `refuse_objects` (`_refuse_application_objects` `:668`) | 90 |
| `tenant_roots.py` | `ID_SLOT` `:105`, `plain` (was `_plain` `:1003`), `run_validators` (`_run_validators` `:1014`); `TenantRoots` (the root validators; a `tenant_session` callable): `with_part_iris` `:522`, `part_with_iri` `:547`, `vet_restored_root` `:695`, `rename` `:781`, `relabel_root` `:813`, `vet_root` `:833` | 215 |
| `tenant_resources.py` | `MAX_TENANT_CLASH_DRAWS` `:102`, `log_step` (was `_log_step` `:1053`, takes the injected `log`); `TenantResources` (built with the face's `log`): `stamp` `:423`, `ensure_dataset` (was `_ensure_dataset` `:433`), `ensure_system_database` `:444`, `free_tenant` `:709`, `drop_made` `:674` | 100 |
| `tenant_lifecycle.py` | `TenantLifecycle`: `create` `:459`, `delete` `:953`, `finish_deletion` `:971` | 145 |
| `tenant_restore.py` | `TenantRestore`: `restore` `:578`, `refuse_other_stamps` `:655`; B14's module functions `_moved` `:1039`, `_nquads` `:1048` | 135 |
| `tenancy.py` (face) | `log`, `GrantValidator`, `RootValidator` `:94`, `:115-116`; `Tenancy`: the constructor builds the parts (routing first, then records with `remember=routing.remember`); `behind`, `set_aside`, `system_database`, `toolkit`, `application`, `stamps_graph`, `database_of`, `tenant_session` keep their bodies; `store_name_of` `:398` and `store_of` `:409` stay on the face (they join the routing cache and the record reader, so neither part needs the other); every other public member a delegate; `_add_root`, `_replace_root` private delegates (D-10). Annotation-only imports under `TYPE_CHECKING` with `from __future__ import annotations` | 290 to 340: see A-1 |

Order: `tenancy > tenant_lifecycle | tenant_restore > tenant_resources > tenant_roots >
access_records | application_database > tenant_routing | tenant_sessions`. `store_wiring.py`
(47 lines) and `tenant_move.py` (87) are not split and keep their importers.

Not in a row above: `ensure_application_database` (`:448`) goes to `TenantResources`;
`_routed_session` (`:266`) stays on the face (`tenant_session` calls it). A name another module
now imports loses its underscore (D-1.5), as in D-2: `_stamp` → `stamp`, `_free_tenant` →
`free_tenant`, `_with_part_iris` → `with_part_iris`, and so for every row of this table.

**A-1, the `Tenancy` face** (DEC-17; the attack's finding 8). `Tenancy` has 31 public members; its
face with one-line delegates (four lines each), the constructor (about 70 lines) and its kept
bodies measures about 290 to 340 lines. If it measures over 300 at task 2.2, its `CEILINGS` entry
is lowered to the measured size, and the bundle PR (task 2.5, already `feat!`) makes the access
records one public part, `tenancy.records` (`AccessRecords`' eleven public methods: `get`,
`read`, `records`, `tenants`, `visible_tenants`, `tenant_of`, `access_records`, `has_record`,
`caller_access`, `database_names`, `set_grants`), and drops the face's eight public delegates
(`get`, `tenant_of`, `access_records`, `set_grants`, `tenants`, `visible_tenants`,
`caller_access`, `database_names`; `_read`, `_records`, `_has_record` are private on `Tenancy`
today, `:742`, `:760`, `:726`, with no caller outside), so callers use the narrow
interface they need (`cosmic-python` CC-ISP) and the face leaves `CEILINGS`.

| Module | Holds | Est. |
|---|---|---|
| `tenancy/services/dump_checks.py` | `FORMAT_VERSION` `:73`, `check_schema` (was `_check_schema` `:283`), `check_stamp_agrees` `:298`, `check_manifest` `:314` | 75 |
| `tenancy/services/tenant_dump.py` (face, 340 lines) | `log` `:71`, `dump` `:79`, `_recorded_version`, `_toolkit_version`, `restore` `:176`, B14's `_head` `:248`, `_migrated` `:274`; both log calls | 280 |
| `tenancy/services/database_migration.py` | `DatabaseMigration` (built with the face's `log`): `migrate_schema` (was `_migrate_schema` `:222`), `_stamp_of`, `_read_stamp`, `_apply` `:281`, `_not_forward`, `_name`, `_failed` `:327` | 145 |
| `tenancy/services/migration_runner.py` (face, 338 lines) | `migrate_database` `:46`, `migrate_shared` `:76`, `migrate_tenants` `:117`, `migrate_dataset` `:162`, `_migrate_in_memory`, `_held`, `_refused`, `_shared_databases` | 210 |
| `migrations/services/migration_stamps.py` | `stamp_problems` `:451` … `stamp_if_none` `:532` | 110 |
| `migrations/services/grant_operations.py` | the grant templates `:75-85`, `grant_steps` (was `_grant_steps` `:296`), `rename_steps`, `drop_step`, `grant_problem` `:403`, `name_problem`, `overlap_problem`, `named` `:431` | 105 |
| `migrations/services/migration_chains.py` | `Chain` `:127`, `load_chain`, `SchemaChain` `:180`, `chain_of`, `versions`, `first_version`, `current_version`, `pending_from`, `_file_problem`, `_one_per` | 115 |
| `migrations/services/migrations.py` (stays, 543 lines) | `load_migration` `:88`, `migration_file_name`, `migration_request` `:267` and their helpers (`load_migration` and `migration_request` stay together: `test_migration_files.py:233` patches one and the other must see it); `_step_operation` `:347`, which #923 edits | 265 |

The dump's stream code is already apart: `tenancy/services/tenant_archive.py` (287 lines, B14
DD-7) holds what the PLAN's `dump_reading.py` row mapped (`_Budget`, `_Counted`, `_Head`,
`_blobs_async`, `_readable` … `_finish`, `_open_writer`, `_add`), so that row is dropped and
`tenant_archive.py` is not touched. `opened` no longer exists.

Orders: `tenant_dump > tenant_archive | dump_checks`; `migration_runner > database_migration`;
`migration_chains > migrations > grant_operations | migration_stamps`. The generator imports
`load_migration`, `migration_file_name` from `migrations.py` (`lock_step.py:16`), which stay, so
`library_interface.LOADERS` does not change.

### D-4

**Stage 3, iris, schema, core, access** (waits: B4 #849, B10 #854, B5 #886, all met on
`43228c953`; open: the refactors #914, #920, #921, #922, #923, #924, owner 2026-12-09, Context).
One builder in its own worktree runs `make generate` (AGENTS.md: a manifest input changes).

`iris/services/iris.py` (800; the class `Iris` 585 lines, `:204-788`):

| Module | Holds | Est. |
|---|---|---|
| `iri_policy.py` | the pure policy functions: `:44-50` constants, `resource_name_of` (was `_resource_name`), `templates_of` (`_templates`), `check_iri_policy` `:62`, `check_template` (was `_check_template` `:84`), `DEFAULT_ALPHABET` … `_PROBE_UUID` `:92-108`, `canonical_spec`, `iri_template_variables` `:116`, `effective_policy` `:125`, `policy_differences` `:144`, `IdSource` `:159`, `draw_id` `:162`, `id_pattern`, `alternation`, `compile_template` (was `_compile`), `parts` | 185 |
| `iri_templates.py` | `IriTemplates`, built from the policy and frozen: the effective policy, the template of each resource, `nested_parts`, `part_needs_type`, the tenant and object specs, `application`, the reserved patterns and the seven patterns (`:215-362`), each still a `cached_property` compiled on first use, as today (`:207-209`), so no error moves to construction time | 150 |
| `iri_minter.py` | `IriMinter(templates, id_source)`: `_id_of` `:285`, `_new_id` `:535`, `mint_tenant`, `tenant`, `tenant_id_of`, `access`, `meta`, `registry`, `provenance`, `mint_aggregate`, `aggregate`, `mint_part`, `mint_loaded_graph`, `activity`, `principal`, `resource_name` (`:542-658`) | 150 |
| `iri_reader.py` | `IriReader(templates)`: the reads of an IRI, `_reads_reserved` `:677` … `tenant_of_access` `:766`; and `account_of` `:663` with its pattern `_principal_re` `:660` (`collaboration-for-clients` D-4, a read of a principal IRI, new since the PLAN) | 145 |
| `iri_checks.py` | `require_policy_holds(templates, ...)`: the constructor checks `_require_*` `:364-465`, `require_roots_apart` `:466`, the probes `:495-531` (they call `draw_id`: the three patches of `test_iris_application_adversarial.py:250-353` target this module, D-10) | 175 |
| `iris.py` (face) | `Iris`: `__init__` builds the templates, runs the checks, builds the minter and the reader; `__setattr__` (frozen); each public member a delegate; `DEFAULT_IRIS` `:792` | 235 |

Order: `iris > iri_checks > iri_minter | iri_reader > iri_templates > iri_policy`.

`schema/services/schema_structure.py`, on B10's result (686 lines). Every new module is a
`schema_*` name and joins B10's `READING` list if the generator imports it (D-13):

| Module | Holds | Est. |
|---|---|---|
| `schema_annotations.py` | `ACTIVITY`, `FIELD_NAME_SLOT`, `FIELD_NAME`, `TRUE_TEXT`; `annotation_text`, `annotation`, `workflow_name_of`, `refuses_deletion`, `flag`, `is_owned`, `json_name`, `field_name`, `is_python_name`, `slot_field`, `is_internal`, `is_client_written` (`:193`, #933, new since the PLAN), `is_bookkeeping`, `is_unlabelled`, `is_tenant_root` | 125 |
| `schema_slots.py` | `URI_TYPES`, `LABEL_PREDICATES`; `holds_owned_part`, `holds_iri`, `datatype_of`, `is_lang_range`, `holds_lang_string`, `holds_text`, `label_slots`; and the schema-module reads `is_toolkit_schema`, `own_schemas`, `own_classes`, `declared_slot_names`, `declared_slots` (60 lines alone, a splinter, D-1.3) | 145 |
| `schema_roots.py` | `STORED_FILE_CLASS_URI`, `KEBAB_BOUNDARY`; `stored_file_class`, `_Unset`, `_UNSET`, `is_stored_file`, `is_service_written`, `is_toolkit_written`, `aggregate_roots`, `root_classes`, `_DATABASES`, `database_of`, `database_roots`, `served_roots`, `owned_slots`, `owned_classes`, `kebab_case`, `iri_type_of`, `is_scoped`, `unique_keys_of`, `in_system_database`, `keyed_roots` | 185 |
| `schema_families.py` | `WRITE_SUFFIX`, `ANY_CLASS_URI`; `family`, `concrete_members`, `concrete_class_names`, `own_pointer`, `inherited_pointer`, `write_form`, `derived_slots`, `is_held`, `client_written_roots`, `held_members`, `held_classes` (was `_held_classes`), `write_set`, `concrete_iris` (was `_concrete_iris`), `dependence_links`; B10's `listable_slots`, `family_kinds`, `family_listable_slots` with the paging names they read (`LIMIT`, `OFFSET`, `SORT`, `ABSENT`, `RESERVED`, `:624-625`) | 255 |
| `schema_structure.py` (face) | `LABEL`, `_set_required`, `apply_defaults`, `generation_view`. The `AGGREGATE_ROOT` re-export (`:38`) goes (no shim, DEC-4): its three importers (`checks/boundary.py:13`, `checks/hard.py:41`, `listing.py:36`) import it from `schema` (D-10); its one use here (`:298`) moves with `schema_roots`, which imports it from `schema` | 65 |

Order: `schema_structure > schema_families > schema_roots > schema_slots > schema_annotations >
schema`.

| Module | Holds | Est. |
|---|---|---|
| `schema/services/service_views.py` | `SERVICE_VIEWS` `:105`, `_SERVICE_STORE`, `_SERVICE_LOCK`, `_content_key`, `service_view` `:122`, `_free_dropped_views`, `clear_service_views` `:173` (the cache of service views; the generator imports none, so it is not a reading input) | 90 |
| `schema/services/schema.py` (face) | `:16-50`, `metamodel_importmap`, `generated_folder`, `load_schema` `:90`, the view fixes `:182-335` | 255 |
| `schema/services/template_terms.py` | `registry_terms` `:223`, `key_held_terms`, `key_branch_terms`, `owner_terms`, `listing_terms`, `stamp_guard_terms` `:298` | 105 |
| `schema/services/vocabulary.py` (face) | `:37-217`; its module docstring loses "the factories at the end" | 215 |
| `core/domain/sparql_patterns.py` | `_VARIABLE`, `match_patterns` `:192`, `contains_patterns`, `hop_patterns`, `no_value_patterns`, `value_patterns`, `absent_patterns`, `optional_value_patterns`, `value_variables`, `order_by` `:335` | 150 |
| `core/domain/sparql_check.py` | `CODEPOINT_ESCAPE` `:346` … `MAX_TRIPLE_PATTERNS` `:357`, `checked_group` `:360`, `_parsed`, `_triple_patterns`, `_nodes`, `_node_problem`, `_any_node_problem`, `_template_node_problem` (the only part of `sparql` importing `pyparsing`; `core/domain/sparql_parsing.py`, 59 lines, imports it too and is not split) | 125 |
| `core/domain/sparql.py` (face) | `SparqlTerm` (generated code imports it here, `rp_schema_templates.yaml:35`), `term`, `fill`, `fragment`, `fill_terms`, `fragment_terms`, `join`, `union`, `Triple`, `triples_block`, `term_list`, `count` `:328` | 190 |

`schema_structure`'s, `service_views`', `template_terms`' and `sparql`'s orders: each part below
its face; `service_views > schema`; `template_terms > vocabulary`; `sparql_patterns | sparql_check
> sparql`.

`access/services/access.py`, re-drawn at stage 3's start on `develop` at `aec6f2e76` (D-14,
DEC-10). Measured: 476 lines; `AccessRules` 327 (`:150-476`), 24 methods besides `__init__`, 15
public; `access.py` has a `CEILINGS` entry of 476 in `tests/unit/tooling/test_module_size.py`
(g4), which the split removes. The size is what g4 counts: lines of the file.

| Module | Holds | Est. |
|---|---|---|
| `policy_file.py` (B5's, 151 lines) | already `_ROLE_KEY`, `load_policy`, `_definition`; gains `load_role_definitions` (`access.py:76-85`, a 10-line wrapper of `load_policy`) | 165 |
| `caller_access.py` | `CONSTRUCT_CALLER_ACCESS` `:56`, `access_mapper` (was `_access_mapper` `:99`), `load_caller_access` `:103`, `_caller_access` `:133` (the only access module importing the mapper) | 95 |
| `role_permissions.py` | `RolePermissions(definitions, iris)`, built by the face. Attributes: `_permits`, `_relation_permits` (the two role tables, from `__init__` `:158-164`) and `_iris`. Instance methods (bodies as now): `with_iris(iris)` (`copy.copy(self)` with `_iris` set to `iris`: a copy sharing the tables), `defines(role)` `:343`, `grantable(role)` `:347`, `has(level, role)` (a pair in either table: the test `undefined_roles` `:204-205` makes), `has_system_role(role)` (`(RoleLevel.SYSTEM, role)` in `_permits` only, the test `roles` `:339` makes; a role that needs a relation never counts as a token role, D-9, so `roles` must not use `has`), `validate_ends(rule, tenant)` (`_validate_ends` `:216`), `scope(tenant, target_iri)` (`_scope` `:415`), `permitted_actions(caller, access, scope)` `:423`, `counts(role, level, relations)` `:434`, `relation_actions` `:440`, `system_actions(caller)` `:452`, `granted(grant, tenant)` `:473`. Statics: `level(target, tenant)` (was module `_level` `:88`; the face's `undefined_roles` and `roles` call `RolePermissions.level`), `allows` `:461`, `prohibited` `:466`, `prohibited_targets(caller, access, action, *, implied)` `:396` (the one place the Prohibition rule lives), `hidden(caller, access)` (the body of `hidden_graphs` `:394`, so that delegate is `return RolePermissions.hidden(caller, access)`); `_IMPLY_READ` `:72` at module level | 175 |
| `access.py` (face) | `CREATOR_ANY`, `ACTIONS`, `_gate`; `AccessRules(role_definitions, iris)` builds `self._permissions`; all 15 public methods kept. Own bodies (11): `with_iris` (`rebound = copy.copy(self)`; `rebound._permissions = self._permissions.with_iris(iris)`; return `rebound`: the original is unchanged, the tables are shared, a second rebinding does not stack), `validate_grants`, `undefined_roles`, `administered`, `require`, `require_application`, `require_tenant_creation`, `may`, `roles`, `prohibits`, `allowed_actions`. One-line delegates (4; the docstring keeps its first sentence, D-1.2): `defines`, `grantable`, `hidden_graphs`, `prohibited_targets` | 290 |

Order: `access > role_permissions`; `caller_access`, `policy_file` beside it, imported by no face.
The generator imports `AccessRules` (stays) and `load_policy` from `policy_file`
(`behaviour_documents.py:16-17`); `LOADERS` lists `access` and `policy_file`, `READING` neither,
so the generator's manifest inputs do not change.

**Drift on `develop`, the `access.py` face** (D-14). D-1's rule holds with the 300 ceiling: 476,
less about 160 moved lines (the nine private helpers, the two tables, `caller_access`,
`load_role_definitions`) and about 15 of imports, plus about 10 for building the part, is about
310; the four one-line delegates take about 20 off, so the face is about 290 (a method-by-method
count of the kept bodies gives 280 to 290; margin 10). `scope` and `validate_ends` go with the
part because they read the IRI policy, so `RolePermissions` takes `iris` and `AccessRules._iris`
and `AccessRules._permits` disappear (readers named in task 3.4). `allowed_actions` and `roles`
stay on the face: they call `may` and `require`, and a `may` callable for the part (D-1.4) would
add a seam for 30 lines. The delegates already cut their docstrings to the first sentence, so
D-1's fallback is spent: a face over 300 at g4 stops the task and goes back to the planner
(DEC-10). No public method moves or changes: no scope change, no breaking interface.
`collaboration-for-clients` and `fine-grained-access` still plan edits of `access.py`; the
re-drawn row is re-gated before the brief (DEC-10).

### D-5

**Stage 4a, the commit-side rules** (waits, met on `43228c953`: B4 #849; B5 #886; B6 stages 2
and 3, #906 and #916, which moved `kit.py`'s `_write_transformers` into `kit_wiring.py` and split
the router and its OpenAPI by route family. Open: B14 stage 2, which edits
`api/services/aggregates.py`, delivered on its branch `feat/robustness-at-run-time-2`, no PR yet;
the stage waits for its merge). Move PR. Sizes:
`aggregate_validators.py` 691, `write_guards.py` 535, `reference_collections.py` 562 (re-measured on `0ab9aa1f0`, DD-10).

| Module (`collaboration/services/`) | Holds | Est. |
|---|---|---|
| `rule_types.py` | the rule types every part names: `AggregateReader` (now a Protocol class with four methods, `:55-104`), `Decode` `:109`, `AggregateValidator`, `Selection`, `DeleteValidator`, `DeleteSelection`, `WriteTransformer` `:490` (root names; their `public-surface.json` module rows change, D-10) | 150 |
| `aggregate_validators.py` (face) | `AggregateValidators` `:121`, `aggregate_rules` `:186`, `delete_rules`, `DeleteValidators` `:213` | 150 |
| `aggregate_reader.py` | `Reader` (was `_Reader` `:303-407`, with `any_hidden_referrer` and `_visible`, new since the PLAN), `root_types` `:410`, `ignore` (was `_ignore` `:496`, the snapshot reader's no-op) | 150 |
| `rule_keys.py` | `named_types` (was `_named_types` `:265`), `model_class` (`_model_class`), `select` (`_select` `:283`), `checked_roots` `:647`, `iri`, `chain`, `gather`, `check_callable`, `check_key` `:681` (each was `_`-named) | 100 |
| `rule_runs.py` | `run_aggregate_validators` `:416`, `run_delete_validators` `:459` | 90 |
| `write_transformers.py` | `WriteTransformers` `:500`, `check_served` (was `_check_served` `:567`), `run_write_transformers` `:585`, `_call_transformer`, `_checked_result` | 175 |
| `write_guards.py` (face) | `WriteGuards` (535 lines on `0ab9aa1f0`): `__init__` (same signature) builds `self._walk = NestingWalk(mapper, models, collections)` and `self._guard = CollectionGuard(mapper, listings, walk)` (`collections` is `collection_classes(mapper.view)`; neither takes more than five arguments, so no `PLR0913` entry); `prepare` builds the `CollectionCheck` (`:134`) and calls `guard.check_collection`; `prepare` `:105`, `prepare_remove` `:144`, `_run_aggregate_validators` `:186`, `_decode` `:210`, `_decoded_new` `:214`, `_decoded_stored` `:223` (its `_decoded` `:236` moves to `NestingWalk.decoded`; keeps `root_types` imported: the patch `monkeypatch.setattr(write_guards, "root_types", ...)`, `test_aggregate_validators.py:794`) | 195 |
| `collection_guard.py` | `CollectionGuard`: `check_collection` `:243`, `check_held_member_class` `:266`, `holders` `:286`, `check_members` `:323`, `require_member_class` `:352`, `written_later` `:364`, `not_stored` `:380`, `member_check` `:388` (new since the PLAN, #1034), `unlike_nested` `:508` | 220 |
| `nesting_walk.py` | `walk_from` (was `_walk_from` `:59`); `NestingWalk`: `graph_of` `:299`, `decoded` (was `_decoded` `:236`, the face's), `decoded_of_class` `:305`, `decoded_if_nesting` `:318`, `nested` `:383` (used by `check_members` and `check_no_cycle`), `check_no_cycle` `:423` (takes a `CollectionCheck`, which the face builds), `rely_on_walked` `:445`, `stored_members` `:461`, `skeleton` `:474`, `members_if_alike` `:496`, `collected_or_stored` `:528` | 190 |
| `collection_shape.py` | `COLLECTION_MIXIN` `:52`, `collection_classes` `:55`, `collection_class` `:67`, `member_class_iris`, `accepted_members`, `outside_member_class`, `members_outside_types` `:110` (new since the PLAN), `decode_collection` `:117`, `Held` `:126` (pure reads of the collection shape) | 100 |
| `collection_reads.py` | `CollectionReads` (the constructor of `:132`, same eight keyword arguments plus `session`: `view`, `policy`, `iris`, `mapper`, `models`, `listings`, `caller`, `access`; `collection_reads.py` gets its own `PLR0913` line in `ruff.toml` (the face keeps its entry, `:78`, for its unchanged constructor); `trusted` is imported here, so `test_trusted_blocks.py` lists this module): `may` (`_may` `:360`), `require_aggregate`, `require_collections`, `require_served`, `collection_classes`, `listed` `:380`, `gather` `:398`, `descend`, `sub_collections` `:439`, `nested`, `direct`, `collection` `:493`, `stored_collection` `:498`, `decoded`, `stored_valid`, `rule_holders`, `meets`, `plan` `:560` (each was `_`-named) | 260 |
| `collection_cascade.py` | `CollectionCascade(reads, *, session, view, policy, mapper, caller, access)` (the arguments its bodies use; six keyword arguments past `reads`, so `PLR0913` is a one-line entry in `ruff.toml` for this file): `delete_cascade` `:208`, `service_written_classes`, `require_not_service_written`, `require_of_member_class`, `alike_nested_versions` `:304`, `require_room` `:337`, `require_deletable` `:350` | 190 |
| `reference_collections.py` (face) | `ReferenceCollections` (562 lines on `0ab9aa1f0`): builds `self._reads` and `self._cascade` from its unchanged constructor and keeps `_session`, `_policy`, `_caller`, `_access` (D-10 names `_cascade`); the bodies of `members` `:155` and `collections_of` `:179` stay in the face and call the reads' `require_collections`, `require_aggregate`, `listed`, `gather`, `rule_holders`, `collection_classes`; `delete_cascade` is a delegate to the cascade | 130 |

**Drift, re-drawn on `0ab9aa1f0`** (D-14, DD-10): `fix/reference-classes` (#1068) grew
`write_guards.py` 461 → 535 lines and `reference_collections.py` 561 → 562. The rows above are
drawn on that code by D-1's rule; each estimate counts the part's own imports and docstring, so
the sums (605 and 680) exceed the sources. Each part and each face is under the 300-line limit
(`collection_reads` the closest, about 260 to 275), so no `CEILINGS` entry stays. `collection_guard`
reads `NestingWalk` (`decoded`, `nested`, `graph_of`, `collected_or_stored`), never the reverse.

Already apart on `43228c953` (B5 DD-31), not touched: `collection_check.py` (26 lines,
`CollectionCheck`, `exact_heads`; `write_guards.py:24` imports them, and so will `nesting_walk`
and `collection_guard`) and `collection_rules.py` (40 lines, `rule_filters`, `rule_plan`;
imported by `reference_collections.py:26` and `write_guards.py:25`). The importers of the moved
rule names in the library: `write_guards.py:19`, `kit.py:47`, `kit_wiring.py:38`,
`kit_arguments.py:13`, `service.py:30` (all `api/entrypoints/`), `api/services/aggregates.py:18`,
`testkit/reader_conformance.py:14`; of `collection_classes`: `aggregate_routes.py:32`,
`route_assembly.py:31`, `reach_queries.py:16`, `openapi_components.py:39`.

Order (a new contract `collaboration-rule-parts`, D-11): `write_guards > write_transformers |
rule_runs | aggregate_validators > aggregate_reader | rule_keys > rule_types`; `write_guards >
collection_guard > nesting_walk > collection_shape` (all in `collaboration-rule-parts`; `collection_guard`, `nesting_walk` and the face import `collection_shape`). No part imports a face: `rule_runs` and `write_transformers`
name the rule types through `rule_types`. The builder composes these orders into the
contract's one layer list, each part on a row of its own directly below its face (a `|` row makes
its modules independent); an import the composed order forbids is fixed by moving the symbol down
(D-11). Then: `reference_collections > collection_cascade > collection_reads >
collection_shape` (the two chains share the one `collection_shape` row, the lowest of the parts, composed into the contract's list at 4.3); `collection_check` and `collection_rules` join the contract on a row below
every part that imports them. The `find_checks` names
`aggregate_validators.py:23-31` re-exports today
(`checked_find_values`, `find_items`, `_adapter`, `refuse_values_not_of_the_slot`) are imported
from `find_checks` by their two test importers; the re-export goes (no shim).

### D-6

**Stage 4b, collaboration and the bus** (waits, all met on `43228c953`: B4 #849; B5 #886; B6
stage 3 #916, which edited `api/entrypoints/sse.py`, a D-8 importer; B10 #854, which made
`iris/domain/layout.py` a manifest input, D-13). Move PR. Sizes measured on `ea2ce418a` (stage 4b's
start): `workflows.py` 462, `assignments.py` 372, `discussion.py` 458 (the PLAN's 462 was the
`CEILINGS` entry), `collaboration.py` 367, `messagebus.py` 301. The `:NNN` of this D-6 are those of
that commit (D-14). None of the five modules is in `library_interface.READING` (the move needs no
`make generate`); `workflows.py` is in `LOADERS`, which no part joins (the generator imports only
what stays on its face).

| Module | Holds | Est. |
|---|---|---|
| `collaboration/services/workflow_states.py` | `state_iri` `:87`, `current_state`, `assignees_of`, `with_root_values`, `state_name` `:131` (a concept `assignments`, `transitions` and the root package import on their own) | 55 |
| `collaboration/services/workflow_guard.py` | `Object` and the messages `:32-38` (`SEVERAL` is read by `Workflows._single` `:299`: the face imports it); `values`, `added`, `taking_a_class`, `replaced`, `kept_state`, `kept_assignees` (each was `_`-named, `:306-395`) | 110 |
| `collaboration/services/workflow_checks.py` | `name_or_none`, `require_same_workflows` `:149`, `by_name` `:396`, `check` `:409`, `by_class`, `by_iri` `:452` (each was `_`-named) | 100 |
| `collaboration/services/workflows.py` (face) | `load_workflow` `:41`, `workflow_file_problem`, `_transition_problem`, `workflow_of` `:114`, `Workflows` `:162-303` (with `require_consistent`, `from_files`, `of_types`, new since the PLAN) | about 250 (measured 239 without the part imports) |
| `collaboration/services/assignee_release.py` | `_ROOT_REFUSALS` `:64`; `AssigneeRelease` (built with the session, policy, access, workflows, the bound store call and the face's `log`): `run` (the body of `release_unreadable` `:200`, with the `_require_module` check kept on the face's delegate), `unreadable` `:238`, `release_root` `:251`. The name is also that of `api/entrypoints/assignee_release.py`: another package, no clash | 140 |
| `collaboration/services/assignments.py` (face) | `log`, `ASSIGNMENT_CLASS`, `AccessOf`, `Assignments`: `assign`, `change_self` (new since the PLAN), `assignments`, `_require_*`, `_store`; the module functions `assignable_principals` `:343` (new since the PLAN), `_assigned` `:364`; `release_unreadable` a delegate that keeps the `_require_module()` call and builds the part's call (the pin of `test_private_transaction_pieces.py:58-64` holds) | about 290 (measured 277 without the delegate and the constructor wiring) |
| `collaboration/services/comment_visibility.py` | `visible` `:83`, `climb` (was `_climb` `:99`), `moment_of` `:145`, `oldest_first` (was `_oldest_first` `:150`) | 65 |
| `collaboration/services/comment_checks.py` | `CommentChecks` (built with the session, view, policy and `decode`, a callable `(iri, graph) -> Comment \| None`, so the part never imports its face; no mapper): `collected_in` (was `_collected_in` `:124`) and `graph_of` (was `_graph_of` `:137`), which become module functions of `comment_checks.py` (the face calls `collected_in` in `comment`, `:247`), and the methods `require_joinable` (was `_require_joinable` `:265`), `require_commentable` `:327`, `require_anchor` `:338`, `require_source` `:369`, `require_selector` `:381`, `toolkit_written` `:391`, `require_valid` `:395`, and the `_written` set of toolkit classes (built in `__init__` `:176-181`). Each was `_`-named on the face | 165 (113 moved lines, the rest header, imports and `__init__`) |
| `collaboration/services/discussion.py` (face) | `COMMENT`, `dependent_records` `:62`, `decode_typed` `:70`, `Discussion` `:155-458`: `comment`, `thread`, `judged`, `_relations`, `_require_module`, `_referring`, `_model`, `_join`, `_store`, `_decode` (`mint_iri` left for `toolkit_writes.py`, B5). `_join` and `_store` stay: `trusted` blocks and the `_require_present` call are pinned to this file (`test_trusted_blocks.py:22,106,129`, `test_private_transaction_pieces.py:25`) | about 295 (measured 294 without the constructor wiring) |
| `collaboration/services/referrer_reads.py` | `ReferrerReads` (built with the session, view, policy, iris, caller, access and the `Discussion`): `referrers` `:132`, `readable_referrers` `:163`, `require_readable` (was `_require_readable` `:337`), `require_names` (was `_require_names` `:342`), `listed` (`:349`, a static method) | 120 |
| `collaboration/services/collaboration.py` (face) | `Collaboration`: wiring, `session`, `tenant`, `prefixes`, every other method as today (`take`, `drop` new since the PLAN); `referrers`, `readable_referrers` delegates (the route modules pass `readable_referrers` as `readable=`: `transaction_routes.py:94`, `file_routes.py:177`, `document_api.py:283`, `kit_writes.py:76`), and, by D-1.2, every delegate's docstring cut to its first sentence | about 285 (measured 287 without the delegates and the constructor wiring, about 305 with today's docstrings) |
| `messaging/services/bus_work.py` | `Run` (was `_Run` `:39`), `current_run` (was the `_run` variable `:54`), `publish_depth` (was `_depth` `:55`), `Work` `:58-91`; the face imports the three renamed names (D-1.5) and `Work` | 70 |
| `messaging/services/messagebus.py` (face) | `log` (the pinned name, `test_messagebus.py:461`), `Handler`, `Observer`, `command` `:94`, `_refuse_filled` `:103`, `MessageBus` `:109-237`, the toolkit handlers `_transition` `:240`, `_comment` `:259`, `bootstrap` `:273`; the `_name` alias of `binding.name_of` (`:22`, imported by `tests/unit/testkit/test_messages.py:9`) | about 250 (measured 246) |

Every face is at or under 300 by D-1's rule: no `CEILINGS` fallback is taken, and the five
`CEILINGS` entries (`test_module_size.py:31-36`) go with the move. The margins are small on two
faces (`discussion.py` about 295, `assignments.py` about 290); a face that measures over 300 stops
the task for the planner (D-1), whose pre-decided lever for `discussion.py` is `_model` (about 20
lines) to `comment_checks.py` as a pure builder over the id the face mints.

The PLAN's `bus_handlers.py` row is dropped: `name_of` (was `_name`) and `bind` already live in
`messaging/services/binding.py` (41 lines, not touched), and the two handlers left (about 33
lines) are a splinter by D-1.3, so they stay on the face, which fits at about 250.

Orders: `workflows > workflow_guard | workflow_checks > workflow_states`; `assignments >
assignee_release` (the part imports `aggregate_activities`, so its row sits above that one);
`discussion > comment_visibility | comment_checks` (`aggregate_activities` imports
`comment_visibility` for `moment_of`, so that row sits below `aggregate_activities`);
`collaboration > referrer_reads > discussion | referrer_naming`; `messagebus > bus_work >
collaboration` (`Work` holds a `Collaboration`). `Work`'s root name stays (`__init__.py:371` lazy
map points at `bus_work`; `:202` and `:220` are the `TYPE_CHECKING` imports; `state_iri` and
`state_name` at `:366-367` point at `workflow_states`). The generator imports `Workflows`, `load_workflow`, `workflow_file_problem` from
`workflows.py` (`behaviour_documents.py:19`, `uml/services/workflows/statechart.py:14`), which stay
on the face, so `library_interface.LOADERS` does not change.

**Drift on `43228c953`, the `discussion.py` face** (D-14), re-drawn on `ea2ce418a`.
`model-extension` stage 1 added the comment's anchor and joined-transaction checks (+140 lines:
`_collected_in`, `_graph_of`, `_require_joinable`, `_require_anchor`, `_require_source`,
`_require_selector`, `_join`); with `comment_visibility` out (51 lines) the face still measures 407.
D-1's rule holds with the 300 ceiling: the `CommentChecks` part (`comment_checks.py`) takes 113
lines (the checks, the two pure module functions `collected_in` and `graph_of`, and the
`_written` set), so the face is 294 (measured by deleting the ranges), and about 295 with the
part's wiring (6 lines, one of them the `decode` callable the part needs because `decode_typed`
lives on the face and a part must not import it, D-1.4) less 5 of imports. `_require_module`
stays on the face because it reads `COMMENT`, which also lives on the face (four lines). `_join` and
`_store` stay: their `trusted` blocks and the `_require_present` call are pinned to the file
(`test_trusted_blocks.py`, `test_private_transaction_pieces.py:25`). The `assignments.py` and
`collaboration.py` faces measure 277 and 287 once their part is out; with the delegates and the
wiring they are about 290 and, with today's delegate docstrings, about 305: D-1.2 (a delegate keeps
its first sentence) brings `collaboration.py` to about 285, so D-1's rule and the ceiling both hold
and the `CEILINGS` fallback is not needed. No public member moves out of its module without its
new home being named in the rows above; none is dropped or changes signature: no scope change, no
breaking interface (the root names stay, D-10). `model-extension` stages 2 and 3 and
`collaboration-for-clients` still plan edits of `discussion.py`, `assignments.py` and
`collaboration.py`; the re-drawn rows are re-gated before the brief (DEC-10).

### D-7

**The keyed rule registry** (stage 4a, second PR; DEC-5; F-P1A-009, F-P7-020). Today
`AggregateValidators` and `DeleteValidators` repeat one structure (`_view`, `_names`,
`_class_names`, `_rules` by root IRI; `has_rules`, `select`, `reader`, `model_class`), and
`WriteTransformers` repeats its key checks with a different `select(cls_name)` and `reader`.

- `rule_keys.py` becomes `rule_registry.py`, below the registries and above `aggregate_reader`
  (it builds the `Reader`): `RuleKind(StrEnum)` whose values are the three kind strings today's
  messages print (`"aggregate validator"`, `"delete validator"`, `"write transformer"`), and
  `RuleRegistry[Rule]`, which holds what the three share and nothing whose meaning differs:
  `__init__(view, mapping, folder, *, kind)` runs today's key checks in today's order
  (`check_key`, then `check_callable`); the key-to-rules table along the `is_a` chain
  (`gather`, `chain`); `model_class`; `applies_to(cls_name)`.
- The three registries stay as named subtypes, each keeping its own methods with today's
  signatures and meanings: `AggregateValidators` and `DeleteValidators` their `has_rules`,
  `select(root_iri, type_iris)` and `reader(session, context, decode, root=None)`;
  `WriteTransformers` its `check_served`, `select(cls_name)`, `reader(session, root=None)` and
  `decode_stored`. No subtype overrides a base method with another signature (mypy), and no
  method gains a second meaning. Their constructors and the 22 build sites do not change
  (`cosmic-python` CC-OCP, CC-LSP). `AggregateValidators` and `DeleteValidators` differ only by
  `kind` and their rule types, so their shared `select`, `reader` and `has_rules` live in one
  intermediate subtype, `RootRuleRegistry`, which both extend.
- No call site changes; each registry gains `applies_to` (today only `WriteTransformers` has it)
  and `model_class` (today only the two validators have it): the face test changes by those
  members only.
- The three runners stay separate (`rule_runs`, `write_transformers`), each with its pass-through
  list and messages.
- No root name changes; the registries are deep names.
- `python-api.adoc` after this PR: `RuleRegistry` and `RootRuleRegistry` are private toolkit
  bases, so `listed_members` (`reference.py:231-240`) lists their public members (`applies_to`,
  `model_class`, and `RootRuleRegistry`'s `has_rules`, `select`, `reader`) under each registry
  that the reference shows; `make docs-reference` regenerates it in the registry PR.

### D-8

**The provenance and activity-id home** (stage 4b, second PR; DEC-11; F-P1A-011, F-P1A-029).

- `iris/domain/layout.py` gains `URN_UUID: Final = "urn:uuid:"` beside `is_canonical_uuid`
  (`:102`). `_PROVISIONAL_PREFIX` (`iris.py:106`, in `iri_policy` after stage 3, D-4's `:92-108`
  range) is removed and its users read `URN_UUID`; `stored_triples.new_marker` (`:88-90`) uses it;
  `ID_PREFIX` (`provenance.py:31`, imported by `tests/integration/store/test_activity_cost.py:26`)
  stays a public name of `activity_ids`, defined as `ID_PREFIX: Final = URN_UUID` (one literal,
  two names, the second kept for its importers); its importer
  `tests/integration/store/test_activity_cost.py:26` imports it from `activity_ids`.
- `provenance/services/activity_ids.py` (new, about 50): `new_activity_id`, `is_activity_id` (from
  `provenance.py:31-44`) and `new_activity(cls, **slots)`, the one mint. Its callers:
  `discussion.py:445`, `:447`; `activity_record` (`aggregate_activities.py:67`);
  `messagebus.command` (`:94`; its public name stays, its body calls `new_activity`);
  `api/services/file_removal.py:53`; B4's `Ledger.placed_activity` (`commit_state.py:283-291`, a
  bare `uuid4` it fills into the policy's activity template), which draws it as
  `iris.activity_uuid(new_activity_id())` (`iris.py:702` strips the prefix).
  **The `commit_state.py` size rule** (used by D-8, task 3.3 and task 5.5): an edit of
  `commit_state.py` may not take it over its size measured at the stage's start, or over its
  `CEILINGS` entry if it has one then; if it would, B4's named fallback applies
  (`commit_intake.py`), or #914's split if #914 made one. On `43228c953` it measures 300 with no
  entry; `fix/reference-classes` takes it to 318 with an entry, and #914 reworks it (before
  stage 3, owner 2026-12-09), so the stage start measures it.
- `provenance/services/activity_reads.py` (new, about 130): `activities_about`, `activity_record`,
  `assignment_record` (`:71`, new since the PLAN), `decode_activity` and their helpers (from
  `collaboration/services/aggregate_activities.py`, 90 lines, and
  `persistence/services/decoding.py:15`), `moment_of` (from `comment_visibility`, which keeps
  `visible`, `climb`, `oldest_first`, about 50 lines: a concept the tests import on their own,
  `test_discussion_visible.py:9`, so not a splinter by D-1.3), and two
  Protocols that keep provenance below persistence (`themes-ordered`,
  `session-and-provenance-without-mapper`): `GraphDecoder` (`from_graph`, which `Mapper`
  satisfies, `mapper.py:320`; #920 may move it to a part of `Mapper`) and `ActivitySource`
  (`activities`, which `Session` satisfies, `session.py:308`).
- `persistence/services/decoding.py` keeps `error_text` only (a log formatter, not provenance;
  imported by `kit_events.py:18`, `problems.py:35`, `relay.py:26`, `test_problems.py:25`);
  `collaboration/services/aggregate_activities.py` is removed. Importers repointed:
  `transitions.py:27`, `assignments.py:27`, `assignee_release.py`, `events/services/relay.py:26`,
  `api/entrypoints/sse.py:32`, `tests/unit/persistence/test_decode_activity.py:14`.
- The mint-site test (D-12) holds it.

### D-9

**The `Tenancy` bundle** (stage 2, second PR; DEC-12; F-P1A-020).

- `SessionInvariants` moves from `collaboration/services/schema_sessions.py:36` to
  `persistence/services/session_scope.py` (B4's module; its field types live in `core` and
  `persistence/services/referrers.py`). Root name unchanged; its lazy-map entry and
  `public-surface.json` row change; `schema_sessions` imports it.
- `TenantSessionOptions` (new root name), a frozen dataclass in `tenant_sessions.py`: `clock:
  Clock = utc_now`, `listings: Listings | None = None`, `guards: WriteGuard | None = None`,
  `on_commit: OnCommit | None = None`, `limits: LimitSettings | None = None`. Not a LinkML model:
  it holds callables and ports (B4's D-2 for `SessionScope`); a `HAND_WRITTEN` entry.
- The new signature, 14 parameters (20 today, less the eight session keywords, plus
  `invariants` and `sessions`):

  ```python
  Tenancy(store, files, settings, *, mapper, root_class, access_class, rules, iris=None,
          invariants=SessionInvariants(), sessions=TenantSessionOptions(),
          grant_validators=(), root_validators=(), stamps=(), stores={})
  ```

  `iris` stays a parameter: it serves minting, routing and resource names, not only sessions.
- `keys`: `Tenancy` derives them from its mapper as today (`aggregate_keys(mapper.view)`, `:191`).
  Invariants whose `keys` are empty or equal to the derived keys are accepted (the kit builds its
  invariants with `schema_invariants(view, limits)`, which carries `keys=aggregate_keys(view)`,
  `kit_wiring.py:207`, `schema_sessions.py:47-65`, and passes them on); any other keys raise
  `ValueError("Tenancy derives the unique keys from its mapper: pass invariants without keys or
  with the schema's own")`.
- The 52 construction sites: `kit_wiring.wire()` (`kit_wiring.py:211`) and 51 in 30 test files
  (counted on `43228c953`). Five sites pass a session keyword: `kit_wiring.py:211` (seven
  keywords), `test_tenancy.py:108` (`clock`), `:346` (`clock`, `guards`), `:912` (`clock`, and
  `**`), `test_messagebus_adversarial.py:968` (`on_commit`). Four forward `**kwargs`:
  `test_session_dependence_wiring.py:50`, `test_set_grants_roles.py:35`,
  `test_validators_adversarial.py:59`, `test_tenancy.py:912`. The others are unchanged.
- `session_scope.py`, which gains `SessionInvariants`, is also #922's file (`SessionScope.rows`);
  D-14's in-delivery rule orders the two.
- Docs: `howto/store-and-read.adoc:598` ("unless you pass `removals=`") names `invariants=`; the
  CHANGELOG `feat!` entry and a migration note (before and after); `make docs-reference`
  regenerates `python-api.adoc`.

### D-10

**What a test or a library body may change** (DEC-4). In a move PR, nothing but:

| Allowed edit | Rows found by the readers (each stage's first task greps again, D-14) |
|---|---|
| an import line | every importer of a moved name (the readers' lists; a builder lists them with `ast-grep` on `from <face module> import $$$`) |
| a qualifier: `module.name` → `new_module.name` | `vocabulary` callers `v.<factory>` (on `43228c953`: `migrations.py:285`; in `persistence/services/`: `unique_keys.py:139`, `:149`, `:172`, `listing_query.py:130`, `write_request.py:215`, `:235`, `:239`, `dependence.py:138`, `:169`, `:206`, `aggregate_reads.py:228`, `:251`, `commit_state.py:194`, `lookup_query.py:82`, `referrers.py:115`, `:140`, `loaded_graphs.py:50`, `:64`; and the sites #921 and #923 add; the builder re-lists them with `ast-grep`; `test_term_models.py:70-75` imports the factories by name); `schema_structure.stored_file_class` (`test_schema_imports_no_upper_module.py:15`) |
| a receiver: `self._helper(...)` → `self._part.helper(...)` | each face's calls into its parts; `kit.tenancy._rules` → the part holding `rules` (`AccessRecords`, D-3) (`tests/scene.py:110`, an assignment); `._collections._require_room` → `._collections._cascade.require_room` (`test_collaboration_collections.py:642`); `iris._reserved` → `iris._templates.reserved` (`test_iris_policy.py:250`) |
| a patch target | `iris_module.draw_id` → `iri_checks.draw_id` (`test_iris_application_adversarial.py:258`, `:324`, `:359`). Stage 1, done: `fakes.prepare_update` → `fake_store` (`test_fakes.py:260`); `queue.admit`, `queue.RESERVED_SLOTS` qualifiers; the tools' `HAND_WRITTEN` rows and `test_test_control_imports.py` `ALLOWED` rows |
| a structure pin | `CEILINGS`, `PACKAGES`, `layout_table.py` rows, `HEAVY` (`test_lazy_exports.py:25`, the `migrations.services.migrations` row gains `migration_stamps`, `migration_chains`, `grant_operations`), `HAND_WRITTEN` (`test_model_guard.py`: no row moves in stages 2 to 4b; `_Head` is at `tenant_archive.py:_Head` and `CollectionCheck` at `collection_check.py:CollectionCheck` already, `:78`, `:102`), `test_private_transaction_pieces.py` (`reference_collections.py` → `collection_cascade.py` or `collection_reads.py`, wherever `_require_match`, `_rely_on` are used after the move, `:24`, `:28`), `test_term_models.py:270` (gains `grant_operations`, `migration_stamps`), `public-surface.json` module rows of moved public names (`IdSource` → `iri_policy`, `load_caller_access` → `caller_access`, `load_role_definitions` → `policy_file`, `service_view` → `service_views`, `state_iri`, `state_name` → `workflow_states`, `Work` → `bus_work`, `AggregateReader`, `AggregateValidator`, `DeleteValidator`, `WriteTransformer` → `rule_types`). `test_log_calls.py` needs no edit (D-1.6, met) |

Never an expected value, message, logger name or span. A redesign PR changes, beyond these, only
what its D names (D-7's three call sites; D-8's importers; D-9's construction sites and the
`removals=` page) and adds its tests.

### D-11

**Contracts and lists** (`.importlinter`, the tools). Each stage adds one `layers` contract,
not exhaustive, per face, its layers the order of D-2 to D-6 (B4's `session-parts` form):
`testkit-fakes-parts` (and, after `.importlinter`'s `root_packages` gains
`rdf_persistence_test_control`, `test-control-parts` for the three tools); `tenancy-parts`,
`tenant-dump-parts`, `runner-parts`, `migrations-parts`; `iris-parts`, `schema-structure-parts`,
`sparql-parts`, `access-parts`; `collaboration-rule-parts`; `workflow-parts`, `bus-parts`
(stage 1's two exist: `.importlinter:371`, `:385`; none of the others does on `43228c953`). Each
new collaboration or messaging module joins `collaboration-layers` (`.importlinter:296-324`) on a
row of its own directly below its face (a module on its face's `|` row would be independent of
it, and the face could not import it); `tenancy-without-the-runner` (`:394`) gains the tenancy parts as sources
and `database_migration` as forbidden; `works-without-the-generate-extra` (`:139`, its source list at `:145-159`) and its pin
`test_technical_split.py:590` gain the new `schema_*` modules. No `TYPE_CHECKING` edge is
needed by D-2 to D-6; a builder who finds one moves the symbol down (D-1.4), never adds an ignore.
`tests/unit/package/test_theme_contracts.py` pins each new contract's layer list.

`PACKAGES` in `test_module_size.py` holds `test-control/rdf_persistence_test_control` (DEC-9,
done by B14, DD-1). `setup.cfg:21` (mutation testing) names `iris/services/iris.py`: it gains the
iris parts. `.github/workflows/generator.yaml:18-24` (path triggers, which list `schema.py`,
`schema_structure.py`, `vocabulary.py`) gains the new `schema_*` files.

### D-12

**The proofs** (DEC-13).

- **Face test** per face, taken on the stage's `develop` before its move, as B4's D-8: for every
  public member its name, kind and parameters `(name, kind, default)`, a callable default by
  `__qualname__`; annotations not compared. One file per stage,
  `tests/unit/<theme>/test_<stage>_faces.py`, parametrised over its faces: `FakeStore`, `fakes`
  module functions, the three tools' `__all__` and `main`; `Tenancy`, `tenant_dump`,
  `migration_runner`, `migrations` functions; `Iris`, `AccessRules`, the `schema_structure`,
  `schema`, `vocabulary`, `sparql` module functions; `AggregateValidators`, `DeleteValidators`,
  `WriteTransformers`, `WriteGuards`, `ReferenceCollections`; `Workflows`, `Assignments`,
  `Discussion`, `Collaboration`, `MessageBus`. It changes only by D-7's added `applies_to` and
  `model_class`, D-9's constructor and DEC-17's `records`, each in its redesign PR. `face_of` also
  records a face module's `__all__`, where it has one, and the test fails if it lists a name the
  module does not define, but for DEC-16's two tool faces (the `rp-package-boundaries` scenario
  "a face does not list a moved name").
- **Registry equivalence** (D-7): the existing registry tests pass with no expected value
  changed; a new table test builds each `RuleKind` over one mapping and asserts the selected rules
  and their order equal the literal recorded from today's three classes.
- **Mint-site test** (D-8): `tests/unit/provenance/test_activity_mint.py` parses
  `rdf_persistence/` with `ast`, `generated/` and `testkit/` excluded, and fails, naming module and
  line, on (a) a call of `uuid4` or `uuid.uuid4` in a module not in the allowed table, a literal
  of module and reason: `provenance/services/activity_ids.py` (activity ids), the iris module
  holding `draw_id` (resource ids), `iris/domain/layout.py` (`:69`, blank-node skolem ids),
  `persistence/services/stored_triples.py` (commit markers), and the module that draws aggregate
  versions (on `43228c953` `persistence/services/transaction.py:130`, `:185`; after #914 and
  `fix/reference-classes`, which both edit `transaction.py`, named at stage start, D-14); (b) a string
  constant (`ast.Constant`, or the first part of an f-string) that is `"urn:uuid:"` or starts with
  it, outside `iris/domain/layout.py`, docstrings excluded. Activity ids are held by (a)'s table
  having one activity row; each other row names a different kind of id.
- **Bundle equivalence** (D-9): a test records, before the redesign, the keyword arguments
  `Tenancy` passes to `open_session` for a fixture built with every session keyword; after it, the
  same `Tenancy` built with `invariants=` and `sessions=` passes the same arguments (a recording
  `open_session` patched in `tenant_sessions`). Plus: old keyword → `TypeError`; invariants with
  keys → `ValueError` with D-9's message.
- **Guard and contracts**: `test_module_size.py` g4 green with the stage's entries gone;
  `make check-architecture`; the face tests; `test_public_surface.py` and `test_public_api.py`
  unchanged but for D-10's and D-9's rows.

### D-13

**Manifest inputs** (stage 3). The generator reads the library through
`library_interface.READING` (B10, delivered; `library_interface.py:21-29`);
`tests/generator/unit/test_library_interface.py` fails on a generator import of an unlisted
module. Every new `schema_*` module the generator imports joins `READING` in the task that makes
it; `service_views`, `template_terms`, `sparql_patterns`, `sparql_check` do not (the generator
imports none of them). `LOADERS` (`:36-41`) already lists `access.services.access` and
`access.services.policy_file`; the generator imports no name stage 3 moves out of `access`
(`AccessRules` stays; `load_policy` is `policy_file`'s), so `LOADERS` does not change.
`READING` makes `schema/services/vocabulary.py`, `core/domain/sparql.py` and
`iris/domain/layout.py` inputs of every manifest. So every task that edits one of them
(3.3, 3.4, and 5.5, which adds `URN_UUID` to `layout.py`) works in its own worktree and runs
`make generate` there; the lead's stage close runs it once more on the stage branch; stage 4b
waits for B10 for this reason.

### D-14

**Stage start and drift** (DEC-8, DEC-10). The lead, at each stage's start: confirm each wait
merged (its merge commit in the brief); `make reindex-graph`; re-read the stage's map lines on that
`develop` (a symbol per row, `find_symbol`), and `grep -rn` `tests/` for the stage's module paths
as text (pins not in D-10). **Drift** is: a mapped symbol gone or renamed; a new public symbol in a
mapped module; a module measured more than 15 % over the line count its in-flight PLAN implies.
On drift the stage goes back to the planner: the D row is re-drawn by D-1's rule, the change is
re-gated on that D and its tasks only, and the brief waits.

**Other changes on the same files** (the attack's finding 6). Besides the named waits, these
changes name a module of stages 2 to 4b in their `tasks.md` (re-read 2026-12-09; `react-layer`,
in the 2026-12-05 list, is archived): `mcp-surface` (`tenancy.py`, `provenance.py`),
`gated-sparql-graphql` (`schema.py`, `sparql.py`), `model-extension` stages 2 and 3
(`discussion.py`, `collaboration.py`, `aggregate_activities.py`, `iris.py`,
`schema_structure.py`), `search` (`schema_structure.py`), `fine-grained-access` (`tenancy.py`,
`write_guards.py`, `reference_collections.py`), `collaboration-for-clients` (`access.py`,
`assignments.py`, `collaboration.py`, `discussion.py`, `iris.py`), `file-routes-per-class`
(`aggregate_validators.py`, `write_guards.py`), `delete-with-referenced` (`schema_structure.py`),
and the refactors #914 to #924 (Context). In delivery on 2026-12-09, two branches:

- `fix/reference-classes` (no PR yet) edits, against `develop`: `collaboration/services/write_guards.py`
  (461 → 533, +15.6 %, past D-14's drift line), `reference_collections.py` (561 → 565);
  `persistence/services/commit_state.py` (300 → 318, with a new `CEILINGS` entry),
  `transaction.py` (322 → 344; D-12's mint-site table names it), `commit_request.py`,
  `guard_port.py`, `commit_types.py` (new); `api/services/aggregates.py` (a D-5 importer),
  `body_parsing.py`, `document_scope.py`, `documents.py`, `file_upload.py`, `reference_check.py`
  (new). It reaches stage 4a (`write_guards.py`, `reference_collections.py`, `aggregates.py`),
  stage 3 (`commit_state.py`, a `v.` qualifier site) and stage 4b (`commit_state.py`,
  `transaction.py`, D-8 and D-12). The `write_guards.py` face is re-drawn at stage 4a's start
  (as `access.py` and `discussion.py` at theirs), on the code that branch leaves.
- `feat/file-routes-per-class-1` edits the generator's checks (`checks/boundary.py`,
  `checks/hard.py`, whose `AGGREGATE_ROOT` import task 3.3 also edits), `model/rp_core.yaml`, the
  OpenAPI golden and test files; it touches no module of stages 2 to 4b.

DEC-8 reads "in flight"
as *in delivery*: at a stage's start, any change with an open delivery branch that edits the
stage's files is a wait like the named ones; a change that is only planned is not, and its own
stage start re-reads the moved code (each of those PLANs re-reads its line numbers at stage
start). The lead names, in each stage's brief, which of them were in delivery and how each
was treated.

## Algorithm / approach

Each move task: the face test (stage's first task) green on `develop`; move the symbols of one D
row by symbol (Serena), bodies unchanged but D-10's receivers; fix importers; edited test files
and `make lint`; the task gate. Redesign task: tests first (D-12), then the change.

**Worked example, two collaborators that do not know each other** (stage 2). Today
`Tenancy._records` (`:760`) fills the store-name cache, and `store_name_of` (`:398-408`) reads
the cache, else the record. After, `tenant_routing.py`:

```python
class TenantRouting:
    """Which wired store holds each tenant's database, cached by tenant IRI."""
    def __init__(self, stores: Mapping[str, Store]) -> None:
        self._stores, self._names = stores, {}
    def remember(self, tenant_iri: str, name: str) -> None: ...
    def known_name(self, tenant_iri: str) -> str | None: ...
```

`Tenancy.__init__` builds `self._routing = TenantRouting(checked_stores(...))`, then
`self._records = AccessRecords(..., remember=self._routing.remember)`. `Tenancy.store_name_of`
stays on the face with its body, its two reads now `self._routing.known_name(iri)` and
`await self._records.get(iri)` (D-10, receivers). `tests/unit/tenancy/test_tenancy_stores.py` is
untouched and green; the logger it pins at `:369`, `:386` is the face's `log`, injected into
`TenantResources` (D-1.6).

**Worked example, a value and two collaborators** (stage 3, `Iris`). `Iris(policy)` builds
`IriTemplates.of(policy)`, runs `require_policy_holds(templates, ...)`, then
`IriMinter(templates, draw_id)` and `IriReader(templates)`; `iris.aggregate(tenant, cls, id)`
returns `self._minter.aggregate(tenant, cls, id)`. The minter's body is the old method's, with
`self._template(...)` read as `self._templates.template(...)` (D-10, a receiver).

**Worked example, the registry** (stage 4a). Before: `WriteTransformers(view, mapping, folder,
decode=d, written=w, tenant_root=t).select("Book")`. After: the same call (a subtype of
`RuleRegistry` built with `kind=RuleKind.WRITE_TRANSFORMER`) returns the same tuple in the same
order, now gathered by the base's `gather`; `AggregateValidators(...).select(root_iri, types)`
likewise, through `RootRuleRegistry`; a key naming a mixin still fails with `"Shelf: a mixin"`.

**Worked example, the bundle** (stage 2). Before:
`Tenancy(store, files, settings, mapper=m, root_class=R, access_class=A, rules=r, clock=c,
removals=x)`. After: `Tenancy(store, files, settings, mapper=m, root_class=R, access_class=A,
rules=r, invariants=SessionInvariants(removals=x), sessions=TenantSessionOptions(clock=c))`; the
old form raises `TypeError: ... unexpected keyword argument 'clock'`.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Cut a class into base classes to fit 300 lines | Collaborators the face composes (D-1.2) | DEC-15; inheritance as a file splitter hides the responsibilities |
| Hand a part the whole face | Hand it the callables and values it uses (D-1.4) | No part imports its face; the `Cascade` precedent |
| Make a 30-line module for one helper | Join it to its nearest responsibility (D-1.3) | AP-OVER-FRAGMENTATION |
| Name a part `helpers`, `utils`, `support` | Name it for what it holds | AP-GENERIC-MODULE-NAMES |
| Re-export a moved name from a face | Change the importer (D-10); only DEC-16's two tool faces list theirs | DEC-4, D-26 |
| Rewrite a body during a move | Move it; a todo for the smell | DEC-4: the diff reads as a move |
| Change an expected value to make a test pass | Restore the moved behaviour | DEC-13 |
| Rename a logger or span, or give a part its own module logger | Inject the face's `log` (D-1.6) | Pinned tests; operators' filters; `test_log_calls.py` |
| Add a `TYPE_CHECKING` ignore to pass a contract | Move the symbol down | D-11 |
| Start a stage whose wait is open | Wait (DEC-8) | Two changes on one file |
| Redraw a drifted map in the brief | Back to the planner (D-14) | DEC-10 |
| Keep a second `urn:uuid:` literal | Import `URN_UUID` | AP-DUP-CONST, D-8 |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A moved body changes behaviour | the unchanged suite: edited test files per task, `make check-all` at stage close | restore the body; the stage does not merge red |
| A public member's signature drifts | the stage's face test (D-12) | fails naming the member; restore |
| A root name moves or changes object | `test_public_surface.py`, `test_public_api.py` | fails; only D-9's and D-10's rows may change |
| A part imports its face | `make check-architecture` (the stage's parts contract) | move the symbol down (D-1.4) |
| An import cycle at load time | the first test importing the package | move the shared name down |
| A new module has no `LAYOUT` row | `test_the_tree_matches_the_layout_rows` | add its `created=` row (D-10) |
| A module over 300 | `test_module_size.py` g4 | the named fallback of D-1, else back to the planner |
| A ceiling left after its split | g4 ("drop it from CEILINGS") | remove the entry in the task |
| The three tools leave the guard | g4 after `PACKAGES` gains the test-control package (D-11) | their entries listed there until stage 1 splits them |
| A logger name changes | `test_tenancy_stores.py:369`, `:386`, `test_tenant_dump.py:616`, `:722`, `:1021` (`tenant_dump`), `:1295` (`tenancy`), `test_messagebus.py:461` | the face's `log`, injected into the parts that log (D-1.6) |
| A patch by name stops acting | `test_selection_data.py:289`, `test_changed_tests.py:399` (stage 1), `test_migration_files.py:233`, `test_aggregate_validators.py:798`, `test_toolkit_wiring_adversarial.py:93` | the named symbol stays where D-2 to D-5 keep it |
| A stale deep import keeps working because the face imports the name for itself | not detected by tests | the builder's `ast-grep` importer list (D-10) is the check; the checker reads it |
| A manifest input changes without `make generate` | `testkit/freshness.py` stops every pytest session | the stage-3 builder's own worktree and `make generate` (D-13) |
| The generator imports a part not in `READING` | B10's `test_library_interface` | add it to `READING` in the task (D-13) |
| A public method vanishes from `python-api.adoc` | `make check-docs` (`reference.py --check`) | it stays on the face as a delegate (D-1.2) |
| The registry changes rule order or a message | the existing registry tests; D-12's table test | restore the order of `gather`; the messages come from `RuleKind` |
| A second activity-id mint or `urn:uuid:` literal | the mint-site test (D-12) | route it through `new_activity` / `URN_UUID` |
| Provenance imports persistence | `themes-ordered` | the Protocols of D-8 |
| A caller passes invariants with keys other than the schema's | `ValueError` (D-9) | pass invariants without keys or `schema_invariants`' own |
| A part names the face's logger at module level | `test_log_calls.py` | the face's `log` injected (D-1.6) |
| Two parts need each other (routing and records) | an import or construction cycle | the joining method stays on the face (D-3, `store_name_of`) |
| A subtype overrides a base method with another signature | `make typecheck` (mypy) | the method stays on the subtype only (D-7) |
| A mint-site allow-list row is missing | the mint-site test names the module | add the row with its kind of id, if it is not an activity id (D-12) |
| A consumer calls `Tenancy` with an old keyword | `TypeError` at upgrade | the CHANGELOG migration note (DEC-12) |
| A consumer imports a moved deep path | not detectable here | the CHANGELOG list; RISK-1 |
| A wait's PLAN changed after this PLAN | D-14's drift check at stage start | back to the planner |

## Risks / Trade-offs

- **RISK-1** The first consumer imports a moved name by deep path or builds `Tenancy` with
  session keywords. Likelihood medium (its imports are unverified); impact low: an `ImportError`
  or `TypeError` at upgrade, one line each. Mitigation: the CHANGELOG lists (DEC-4, DEC-12); the
  owner tells the consumer after each stage (D-12 of the repository, consent first).
- **RISK-2** The waits hold the change for weeks. On 2026-12-09, B4, B5, B6 and B10 have
  merged; B14 stage 2 is delivered on its branch with no PR yet; stage 3 waits for six refactors (owner, 2026-12-09).
  Likelihood high; impact delay only. Accepted (DEC-8).
- **RISK-3** An in-flight PLAN lands differently from its stated result, and the map of DEC-10
  drifts. It happened: the 2026-12-09 re-check found B14's `tenant_archive.py`, B5's
  `store_wiring.py`, `collection_check.py`, `collection_rules.py`, `binding.py`, two faces
  over 300 by estimate (`access.py`, `discussion.py`), and `fix/reference-classes` growing
  `write_guards.py` past the drift line. Likelihood high for every stage still to
  start; impact a re-plan and re-gate of that stage. Mitigation: D-14's drift check before any
  brief; the maps name what they assume and, since the re-check, what was measured.
- **RISK-4** A move changes behaviour no test covers. Likelihood low (pure moves, the suites of
  each theme); impact high. Mitigation: DEC-4, the face tests, review of each move PR as a move.
- **RISK-5** Stage 3 regenerates every target and stops every pytest session until
  `make generate` runs. Likelihood certain; impact a blocked machine if done in a shared worktree.
  Mitigation: D-13 (own worktree), AGENTS.md's guard in the brief.
- **RISK-6** `themes-follow-features` later moves the same modules again. Accepted (DEC-6): each
  moves once more, whole, at its final size.
- **RISK-7** Composition adds one hop per delegated call (a face method calls a part). Impact
  negligible against store round trips; accepted for DEC-15.
- **RISK-8** After D-9, `persistence/services/session_scope.py` holds `SessionInvariants` and B4's
  `CommitRules`, whose fields include the same four (`keys`, `removals`, `dependent_records`,
  `dependence`). Two types for one concept, in one module. Likelihood certain; impact low (a
  reader's confusion). Mitigation: a todo (Open issues) to build `CommitRules` from a
  `SessionInvariants`; not here, since it changes B4's code after B4.
- **RISK-9** A planned change (D-14's list) starts delivery before a stage here and edits the same
  file. Likelihood medium; impact a wait or a rebase. Mitigation: D-14 (the in-delivery rule), the
  coordinator's view of what is in delivery.
- **RISK-10** `test_log_calls.py` is edited by whichever of B4 (`SESSION_LOGGER`), B6
  (`KIT_LOGGER`) and this change runs first; their PLANs prescribe a module-level logger constant
  that the test refuses today. Closed on `43228c953`: the test checks `self._log` calls
  (`INJECTED_LOGGER`), the form D-1.6 needs.

## Delivery decisions

- **DD-1 Stage 1's map, re-read on `develop` at `b2c13b1b5`** (D-14; after B14 stage 3, #841).
  No drift by D-14's definition: every mapped symbol of D-2 is present, line numbers shifted by
  at most a few lines. What changes in the stage, not in the map:
  - B14 already did three of task 1.3's edits: the three tools live in
    `test-control/rdf_persistence_test_control/`; `PACKAGES` holds that package (DEC-9);
    `CEILINGS` names the three at their new path; `.importlinter` `root_packages` holds
    `rdf_persistence_test_control`. Task 1.3 keeps the split, `test-control-parts` and the
    ceilings' removal.
  - The FutureWarning shims at `rdf_persistence/testkit/{run_queue,selection_data,changed_tests}.py`
    star-import their face; DEC-16 keeps each face's `__all__`, so the shims stay untouched and
    keep working (`test_test_control_shims.py` proves it). They are not split and not listed.
  - D-1.5 also makes public the two names of `fake_instruments` its siblings import:
    `_Instrumented` → `Instrumented`, `_PROLOGUE` → `PROLOGUE` (lead-fixed after task 1.2).
    In `FakeStore.update` the local `operations` became `parts`, since it would shadow the now
    public function `operations` (the one body change beyond D-10's, forced by D-1.5).
  - `HAND_WRITTEN` also lists `run_queue.py:_Settings`, which stays on the face.
  - `test_test_control_imports.py` checks only the modules in `ALLOWED`, so each new tool module
    gets a row (as D-10 says); TC-1.3a adds the test-control rows to g1's table.
  - B4's `test_session_face.py` keeps its own `face_of`; task 1.1's `tests/face_helpers.py` is
    the helper from this stage on. Moving B4's test onto it is a todo, not this stage.
  - D-14's five planned changes: none in delivery (no branch, no open PR) on this day.
- **DD-2 Task 1.3 as built.**
  - D-1.5 renames: `queue_slots`: `_holder_line` → `holder_line`, `_collect` → `collect`;
    `selection_files`: `_delete` → `delete`, `_fold_into_one_file` → `fold_into_one_file`,
    `_seed_commit` → `seed_commit`; `seed_cache`: `_store_or_warn` → `store_or_warn`;
    `changed_git`: `_git` → `git`. Kept private for `HAND_WRITTEN` and the patch: `_Admission`,
    `_Plan`, `_delete_seed_files`.
  - Deviation from D-2 forced by the quality gate: `_say_waiting` and `_write_commit` stay private
    on the `selection_data` face (moving them raised xenon's average for the face to B; the gate
    requires A).
  - `test-control-parts` is one `layers` contract with `|` rows: the three faces; the four parts
    (`queue_slots`, `seed_cache`, `changed_selection`, `changed_git`); then `queue_rule` and
    `selection_files`. Simpler than three chains, but `|` rows are independent siblings, so it does
    not catch a part importing another tool's lower part (for example `queue_slots` importing
    `selection_files`).
  - `test_test_control_imports.py`'s "testmon at top" planted case now plants into
    `selection_files`, which owns the `testmon` import.
- **DD-3 Stage 1's review: three Warnings fixed, four Notes under the floor** (one L2+L3 pass,
  P-0005; `review L2+L3: critical=0 warning=3 note=4`). The lead takes the three Warnings into
  the fix pass, though below Critical: the face test is the stage's proof (DEC-13) and every
  later stage reuses `face_of`. Fixed: `face_of` records a class's public members over its MRO
  (the fakes inherit `on` and `sent` from `Instrumented`); `run_queue`'s `__all__` is pinned;
  `InMemoryBroker` joins the face test. Under the floor:
  - N1: the scenario "a face does not list a moved name" has no test yet; no face of this stage
    has an `__all__` it applies to (stage 2 onwards).
  - N2: `FAKE_DATABASE`, `FAKE_TENANT`, `FAKE_PRINCIPAL` are not in the face literals; their
    values are pinned by their many importers.
  - N3: `seed_commit` has two homes with two meanings (todo under task 1.4).
  - N4: some old deep paths still import, because a face imports the name for its own use
    (D-12's error-matrix row): `fakes.FakeStore` (for `fake_session`), and, outside the tools'
    `__all__`, `run_queue.Demand`, `run_queue.mem_available_mb`, `selection_data.DATA`, `SEED`,
    `SIDE_FILES`, `RED_SEED_MESSAGE`, `changed_tests.TESTMON` (the checker's list). Nothing in
    the repository imports them there, and the CHANGELOG names each new home.
- **DD-4 Stage 2's move PR (tasks 2.1 to 2.4), on `develop` at `243652739`** (D-14). No drift:
  the four modules measure as D-3 says (1,058, 340, 338, 543) and every mapped symbol of
  `tenancy.py` is at its row's line. In delivery: none of the stage's files but
  `tenant_routes.py` (U2's B14 stage 2, an importer of `DEFAULT_STORE`); task 2.5's
  `session_scope.py` is #922's, so 2.5 waits for it. GitNexus impact: `Tenancy` HIGH,
  `store_name_in`, `tenant_dump.py`, `migrations.py` MEDIUM, `migration_runner.py` LOW, all in
  the plan (DEC-14, P-0064). The lead's decisions:
  - **Every public name stays importable from its present module** (the stage's done criterion,
    stronger than stage 1's N4). The face test of task 2.1 pins `Tenancy`'s members and every
    public module-level name of the four modules, constants and logger names included; each face
    re-exports what moved with `from x import NAME as NAME`. Importers are repointed to the new
    homes (D-10) but for `tenant_routes.py`, left on the face so the PR does not touch U2's file.
  - **`migrations.py`: `step_operations` instead of `migration_chains`.** D-3's order
    `migration_chains > migrations` and the re-export of the chain names from the face make a
    cycle. So the chain code stays on the face, and the request's step operations (`_operations`
    … `_step_problem`, now `operations`, `step_problem`) move down to `step_operations.py`;
    `migration_request` and `_request_problem` stay together for the X3 patch at
    `test_migration_files.py:233`. Order: `migrations > step_operations | migration_stamps >
    grant_operations`. The face measures 250 and leaves `CEILINGS`.
  - **The `Tenancy` face measures 461** (D-3's A-1 estimated 290 to 340): the constructor that
    builds eight parts (about 125 lines) and the re-exports (about 30). Its `CEILINGS` entry is
    lowered to 461 and task 2.5 carries DEC-17 as A-1 says. DEC-17's eight delegates are about
    35 lines, so 2.5 alone will not bring the face to 300: an open question for the owner
    (tasks.md, todo under 2.5), not this PR.
    **Answered (the owner, 2026-12-09): option (a).** The face reaches 300 by moving the
    constructor's part-building into one function in a sibling wiring module beside
    `store_wiring.py`; the public imports stay unchanged. It is task 2.5's work, not the move
    PR's.
  - Beyond D-3's rows, as built: `TenantRoots.new_root` (builds and vets a new root, so the
    lifecycle needs neither the root class nor the validators); `AccessRecords` takes a
    `check_grants` callable built on the face (`run_validators` lives in `tenant_roots`, above
    it); no `TenantRouting.store_of_name` (it would repeat `wired`); plain imports, not
    `TYPE_CHECKING`; `_read`, `_records`, `_has_record` left the face (no outside caller).
    `database_migration`'s `_name` became `migration_label`, `_not_forward` `not_forward` (the
    face's in-memory migration uses both). `_nquads` and `_moved` stay private in
    `tenant_restore` (a test patches `_nquads`).
  - D-10 receivers beyond its rows: `test_tenancy.py:1191` (`made._roots._internal`),
    `test_tenant_dump.py`'s patch of `rewrite` and `_nquads` on `tenant_restore`.
  - `ruff.toml` carries the `PLR0913` debt of `tenancy.py` and `migration_runner.py` into the
    seven parts that took their long signatures (coordinator told; D-9's bundle is the fix).
  - Builders worked in two sub-worktrees without Serena (it serves one project; agents.adoc
    `#serena-worktree`), with absolute paths, Read, Edit and `ast-grep`.
- **DD-5 Stage 2's review** (one L2+L3 pass, P-0005; `review L2+L3: critical=0 warning=3
  note=6`). Taken into the fix pass, though below Critical, because it is D-10 work left
  undone: W2, three library modules still imported moved names through the old faces
  (`tenant_dump.py` `DEFAULT_STORE`, `tenant_resources.py` `stamp_if_none`, `tenant_restore.py`
  `stamp_problems`); and N5, `migration_label`'s docstring. Under the floor:
  - W1: `architecture/index.adoc`'s layer table does not name the new modules (nor
    `store_wiring`, `tenant_archive` before them): task 6.1's docs pass.
  - W3: the face's delegates keep only their first sentence (D-1.2), so `Raises:` sections live
    on the parts; weighed with the 2.5 todo on the face's size.
  - N1 (the face at 461, DD-4), N2 (`_add_root`, `_replace_root` have test callers only; D-3
    keeps them), N3 (`GrantValidator`, `RootValidator` pinned as `Callable` only), N4 (the
    second contract pin's lighter form; `tenancy-without-the-runner`'s source list unpinned),
    N6 (tasks ticked at the close).
  - Unexpected: an override of `get`, `store_of` or `tenant_session` on a `Tenancy` subclass no
    longer reaches the parts' internal calls; none exists in the repository.
- **DD-6 Stage 2's bundle PR (task 2.5), on `develop` at `62ab2bcef`** (D-14). No drift; #922
  (`SessionScope.rows`) is merged, so `session_scope.py` is free. GitNexus impact: `Tenancy`
  HIGH (18 direct, 74 impacted: the 52 construction sites and their readers, all D-9's list),
  `SessionInvariants` MEDIUM (2 direct, 52 impacted); `detect_changes` critical on 76 files, 19
  flows, all in the constructor and the repointed delegate callers. The owner decided the break
  (Q-10a, DEC-12) and DD-4's option (a); no new gate. The lead's decisions:
  - **Built as D-9 and DD-4 say:** `SessionInvariants` in `session_scope.py`; `TenantSessionOptions`
    a new root name; `Tenancy`'s signature of 14 parameters; the part-building moved to
    `tenancy_wiring.py` (191 lines); the `Tenancy` face measures 300 and left `CEILINGS`; DEC-17's
    eight delegates dropped, callers repointed to `tenancy.records`.
  - **Deviation 1:** `_add_root` and `_replace_root` (D-3 kept them for test callers, DD-5 N2) went
    with the delegates; their two test callers now call `records`. Accepted: they were private and
    had no library caller. Undo: restore them on the face.
  - **Deviation 2:** `ruff.toml` keeps the `PLR0913` debt of `tenancy.py` (the constructor still
    has 14 parameters) and adds `B008` there, for the `SessionInvariants()` /
    `TenantSessionOptions()` defaults D-9 prescribes, and `PLR0913` for `tenancy_wiring.py`. Undo: none needed;
    the debt shrinks only if a later change cuts the parameters.
  - `Tenancy._access` became the public `records` (DEC-17).
- **DD-7 Stage 2's bundle review** (one L2+L3 pass, P-0005; `review L2+L3: critical=0 warning=4
  note=2`) and the checker (`verdict=pass`, one nit). No Critical, so no fix pass; all under the
  floor:
  - W1 (also the checker's nit): TC-2.5a's recorded literal sits in the same commit as the
    constructor change, so history cannot show it came from the old constructor. The builder
    recorded it from the old code and ran the test green first; the lead accepts that.
  - W2: only the create path of `open_session` is checked, not the other session openers.
  - W3: `B008` is off for the whole of `tenancy.py`; ruff's `extend-immutable-calls` would
    scope it to the two bundle types. A later tidy of `ruff.toml`.
  - W4: the PLANs of `mcp-surface` and `collaboration-for-clients` still name the dropped
    delegates (`tenancy.visible_tenants` and its kin); each repoints them to `tenancy.records`
    when its stage starts (D-14's drift check).
  - Gate: five full runs of `make check-all` on the way (each found a caller of a dropped
    delegate or a marker the builder's file-by-file runs missed); the last on `0b07ad754`,
    13,071 unit and 539 feature tests passed, quality and the strict `check-map` green.
    `make test-containers` not run: no adapter or store call moved.
- **DD-8 Stage 3's start** (D-14). The `access.py` row was re-drawn by the planner (D-4's drift;
  the face about 290 lines, four public reads become delegates). The clarity gate scored it
  8.5 then 8 of 10 in its two runs; the four gaps of run 2 (a system-only `has_system_role`, the
  `access-parts` and `sparql-parts` contracts, the `with_iris` body, a statement count) were
  fixed by the planner and not re-run, the gate allowing two runs; the lead takes the
  recommendation. Undo: re-gate the row by hand. Tasks 3.2 to 3.4 run one after another in the
  stage worktree (not in task worktrees), each builder running `make generate` there when a
  manifest input changes; the lead runs the stage's full gates once.
- **DD-9 Stage 3's review** (one L2+L3 pass, P-0005; `review L2+L3: critical=0 warning=0
  note=6`) and the checker (`verdict=pass`, no finding). No Critical, so no fix pass; all six
  Notes under the floor: N1 `held_classes` and `concrete_iris` are public without a sibling
  importer; N2 `check_template` and `canonical_spec` likewise; N3 a docs sweep beyond task 6.1
  (stale module paths in prose); N4 stale paths in docstrings; N5 a face-test case sits in the
  wrong file; N6 the `aggregate_at` probe path. Builders' deviations accepted: ceilings raised
  for import lines only (`hard.py` 688, `pydantic_split.py` 798, `components.py` 350); the
  ceilings of `schema`, `schema_structure`, `vocabulary`, `access` and `sparql` dropped (the
  faces are under 300: `access` 265, `sparql` 194); the face test widened to the part modules;
  `layout_table.py` rows added. Gate: one full run of `make check-all` on `54d1d27dd`, PASS;
  `make test-containers` not run (no adapter or store call moved).
- **DD-10 Stage 4a's start** (D-14). The D-5 rows of `write_guards.py` (535 lines, face about 195,
  `collection_guard` 220, `nesting_walk` 190) and `reference_collections.py` (562, face about 130,
  `collection_shape` 100, `collection_reads` 260 to 275, `collection_cascade` 190) were re-drawn
  on `0ab9aa1f0` by the planner; `_decoded` moves to `NestingWalk.decoded`, `nested` to
  `NestingWalk`, `members_outside_types` to `collection_shape`, and `collection_shape` is the
  lowest row of both chains. The clarity gate scored 8 then 8.5 of 10 in its two runs
  (gate-runner, independent reader); the eight gaps of run 2 (the pin test
  `test_theme_contracts.py`, the `ruff.toml` entries, swapped importer lines, the cascade's
  argument count, the faces' attribute names, the `.importlinter` placement, the stale stage
  text, the smaller test and docstring importers) were fixed by the planner and not re-run, the
  gate allowing two runs; the lead takes the recommendation. Task 4.3's Files line grew by the
  files they named. Undo: re-gate the rows by hand.
- **DD-11 Stage 4a's review** (one L2+L3 pass; `review L2+L3: critical=0 warning=1 note=2`) and
  the checker (`verdict=pass`). The warning (the `:page-checked:` dates of `data-flows.adoc` and
  `architecture/index.adoc`) fixed. Notes under the floor: the `kit_wiring.py` ceiling 306 to 308
  for two import lines (a D-10 pin edit, accepted); the face test covers classes only (no
  `__all__` here).
- **DD-12 Task 4.5's review** (one L2+L3 pass; `review L2+L3: critical=0 warning=2 note=2`) and the
  checker (`verdict=pass`). One fix pass of the gate (`RuleKind` added to `HAND_WRITTEN`, found by
  the whole-lane run). Under the floor: W1 `RuleRegistry` builds chains and `_rules` that
  `WriteTransformers` does not use (move them into `RootRuleRegistry`, or accept); W2 no test pins
  the "not callable" message per kind; N1 `_files` set in both `RootRuleRegistry` and
  `WriteTransformers`; N2 the face spec marker and two docstrings saying "write or removal" for
  both kinds. GitNexus `detect_changes` and `impact` were not run (no call site changed).
  Undo: revert the two commits of the PR.
- **DD-13 Stage 4b's move PR** (tasks 5.1 to 5.3; one L2+L3 pass,
  `review L2+L3: critical=0 warning=1 note=4`; checker `verdict=pass`, two nits). The `discussion.py`
  row was re-drawn at the stage start (gate 9.1 after two runs, DD-1 to DD-12 unchanged). Under the
  floor: W1 `Collaboration`'s public docstrings were cut to "The Raises are those of X" (D-1.2
  allows the cut; `referrers` lost its `hidden_count` sentence in `python-api.adoc`; restore or
  accept); N1 the moved root names (`state_iri`, `state_name`, `current_state`, `assignees_of`,
  `with_root_values`, `visible`, `moment_of`) are not pinned by the face test, and the CHANGELOG
  must name each new home (task 5.6 or 6.1 checks it); N2 `_handler_of`, `_work_of` and `_observe`
  are extractions in `messagebus.py` that D-6 does not name; N3 the `bus-parts` and `workflow-parts`
  contracts repeat orderings of `collaboration-layers`; N4 `public-surface.json` keeps legacy paths
  for `Workflows`, `Collaboration` and `MessageBus` (pre-existing). Undo: revert the PR.
- **DD-14 Stage 4b's provenance PR** (task 5.5; one L2+L3 pass,
  `review L2+L3: critical=0 warning=0 note=5`; checker `verdict=pass`). D-8 put `assignment_record`
  in `provenance/services/activity_reads.py`; the builder put it in
  `collaboration/services/assignee_release.py` because `Assignment` is a collaboration class and
  TC-5.5d forbids provenance importing it; `activity_record` stays the shared mint, and
  `activities_about` and `decode_activity` take the `GraphDecoder` and `ActivitySource` Protocols.
  Accepted by recommendation: the deviation keeps D-8's aim (one mint, one reads home) and the
  layer rule. Under the floor: N2 the mint test sees `uuid4` by name only (an aliased import,
  `uuid1`, `rdf_persistence_generation/` and `examples/` slip through); N3 `ID_PREFIX` in
  `activity_ids.py` is a second name by D-8's design; N4 `new_activity_id`, `is_activity_id`,
  `decode_activity`, `moment_of` and `PROVISIONAL_PREFIX` are dropped without an alias (D-8 orders
  it; a consumer importing them breaks, and the CHANGELOG says so); N5 `commit_state.py` is 245
  lines. `design.md` D-8 and `tasks.md` 5.5 still name `activity_reads` for `assignment_record`:
  this entry is the correction. Undo: revert the PR.

## Open Questions

- **OQ-1 answered (the owner, 2026-12-09, about 20:30): (a), task 5.5 waits for #914.** #914 is
  merged (#1060), so the wait is met; task 5.5 edits `commit_state.py` as #914 left it.
- **OQ-1 (owner, from the 2026-12-09 re-check): does task 5.5 also wait for #914?** Context: the
  owner put #914 before stage 3 only; task 5.5 (D-8, stage 4b's second PR) edits
  `Ledger.placed_activity` in `commit_state.py`, which measures 300 (the limit; 318 with a
  ceiling once `fix/reference-classes` merges) and which #914 reworks and may split. Options: (a) task 5.5 waits for #914, so it edits the module once #914
  has shaped it; (b) no new wait: D-14's in-delivery rule orders them, and if 5.5 runs first it
  applies B4's fallback (`commit_intake.py`), which #914 then works around. Recommended: (a),
  because it is one line in the Waits and avoids two different splits of one module.

The four rounds and the gate's question of [inputs/qa.md](inputs/qa.md) settle DEC-1
to DEC-17 (A-1 by DEC-17). The planner's
own choices, overrulable at sign-off: D-1.6's injected logger; D-7's named subtypes and
`RootRuleRegistry`; D-8's two Protocols; `iris` outside the bundle and the keys rule (D-9); D-14's
reading of "in flight"; the module names of D-2 to D-6. From the 2026-12-09 re-check: the
rows re-drawn here for code that moved (D-3's `tenant_dump`, D-6's dropped `bus_handlers`), and
the three faces left for their stage start (D-4's `access.py`, D-5's `write_guards.py`, D-6's
`discussion.py`); D-8's `commit_state.py` size rule.
