> Derives from: EPIC `split-the-themes` (proposal.md); `module-size-and-layers` DEC-7, follow-ups
> F4 #819, F5 #820, F6 #821, F7 #822. Decisions DEC-1 to DEC-17 are the EPIC's
> ([proposal.md#key-decisions](proposal.md#key-decisions)); D-1 to D-14 below are the PLAN's. The
> owner's answers: [inputs/qa.md](inputs/qa.md) (four rounds and the gate's question, 2026-12-05). Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Read on `develop` at `e15eea4bd` (2026-12-05), five readers, one per stage, read-only; line numbers
below are of that commit. Each stage's first task re-reads them (D-14).

- The 22 modules of [inputs/seed.md](inputs/seed.md) hold 11,130 lines. None of them is split
  today; `split-the-session` (B4) stage 1 has landed (`persistence/services/write_request.py`,
  `stored_triples.py`); its stages 2 to 4 move `Clock`, `utc_now`, `OnCommit` (to
  `session_scope`), `GuardContext`, `WriteGuard` (to `guard_port`), `Stored`, `READ_GRAPH` (to
  `aggregate_reads`) and `Transaction`, which these modules import.
- The in-flight PLANs that reshape a module here, and the result this PLAN assumes (DEC-10):

  | Change | Module | The result assumed |
  |---|---|---|
  | B10 `generator-boundary` D-2, D-4 | `schema_structure.py` | 23 names to `rdf_persistence_generation/schema_reading.py`, 18 to `schema/services/served_structure.py`; `listable_slots`, `family_kinds`, `family_listable_slots` in from `listing.py`; a `__getattr__` shim for `iri_types`, `aggregate_keys`; about 690 lines. The manifest's `schema*.py` glob becomes the list `library_interface.READING` |
  | B14 `robustness-at-run-time` DEC-9, tasks 1.4, 1.5 | `run_queue`, `selection_data`, `changed_tests` | moved to `test-control/rdf_persistence_test_control/` (distribution `rdf-persistence-test-control`), shims at the old paths for one release; `tenant_dump.py` gains `_open_writer`, `_Head`, `_head`, `_blobs_async` (about 90 lines); `Tenancy.restore` gains `_moved`, `_nquads` (about 20) |
  | B5 `enforcement-in-the-core` tasks 1.4, 2.3, 2.4, 3.1 | `access.py`, `tenancy.py`, the collaboration modules, `messagebus.py` | `load_role_definitions` returns `load_policy(path).roles` from a new `policy_file.py` that holds `_definition`; `readable_slots` removed; `relations` on `require`, `may`, `roles`, `allowed_actions`; `guard: ScopeGuard | None` on the tenancy session openers and an `assignees` reader (about 30 lines); the `AccessRules` calls of `reference_collections`, `assignments`, `collaboration`, `discussion` on the policy; `publish` inside `trusted("observe")` |
  | B6 `split-the-api-kit` | `tenant_dump.py`, the kit | the kit's `Tenancy(...)` call moves from `kit.py:289` to `kit_wiring.wire()`; the patch target becomes `kit_tenants.tenant_dump.restore` |

  B10 does not edit `workflows.py`; B6 does not edit `collaboration.py`, `assignments.py` or
  `discussion.py` (readers' findings, checked in their PLANs).
- Seven structure pins name modules by path and follow every move: `test_module_size.py`
  (`CEILINGS`, `PACKAGES`), `tests/unit/layout_table.py` (a `created=` row per new module, else
  "has no row in LAYOUT", `:521-525`), `test_lazy_exports.py` (`HEAVY`), `test_model_guard.py`
  (`HAND_WRITTEN`), `test_private_transaction_pieces.py`, `test_term_models.py` (the placeholder
  scan's module list, `:248`) and `tests/fixtures/public-surface.json`.
- `docs/tools/reference.py:224` lists the public members defined on a class itself (`vars(cls)`),
  so a public method that stays on a face as a delegate stays in `python-api.adoc`.
- The manifest records `rdf_persistence/schema/services/schema*.py` as generation inputs
  (`rdf_persistence_generation/manifest.py:40`, `:86`); B10 replaces the glob by a list.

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
   `tenant_resources`, `database_migration`, `assignee_release`.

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

**Stage 2, tenancy and migrations** (waits: B4; B14 stage 1; B5 stage 2; B6 merged). Move PR.

| Module (`tenancy/services/`) | Holds (from `tenancy.py`) | Est. |
|---|---|---|
| `tenant_sessions.py` | `TenantSessions`, built with the session options and `keys` (`:189`): `open` (was `_session` `:203-235`), `add_root` `:311`, `replace_root` `:320`; B5's `guard` and `assignees` | 110 |
| `tenant_routing.py` | `DEFAULT_STORE` `:102`, `store_name_in` `:106`, `checked_stores` `:970`, `refuse_bad_store_name` `:993`; `TenantRouting` (owns the store-name cache of `:184`, takes no record reader): `stores` `:378`, `known_name` (the cache read of `store_name_of`), `store_of_name`, `wired` `:402`, `remember`, `forget` | 100 |
| `access_records.py` | `ASK_RECORDS`, `CONSTRUCT_RECORDS`, `RECORD_DESCRIPTION` `:95-99`; `AccessRecords` (holds `rules`, the grant validators and the routing's `remember` callable, which `records` `:745-746` calls): `has_access_records` `:412`, `new_record` `:546`, `has_record` `:702`, `get` `:709`, `read`, `decoded`, `records` `:736`, `tenant_of`, `access_records`, `set_grants` `:830`, `replaced`, `tenants` `:864`, `visible_tenants`, `caller_access` `:907`, `database_names` `:965` | 215 |
| `application_database.py` | `other_database_types` `:119`; `ApplicationDatabase` (the types and listings `:190-194`): `session` `:274`, `iri` `:296`, `name` `:343`, `refuse_objects` `:644` | 90 |
| `tenant_roots.py` | `ID_SLOT` `:103`, `plain` `:1006`, `run_validators` `:1017`; `TenantRoots` (the root validators; a `tenant_session` callable): `with_part_iris` `:506`, `part_with_iri` `:531`, `vet_restored_root` `:671`, `rename` `:757`, `relabel_root` `:787`, `vet_root` `:800` | 215 |
| `tenant_resources.py` | `MAX_TENANT_CLASH_DRAWS` `:100`, `log_step` `:1042` (takes the injected `log`); `TenantResources` (built with the face's `log`): `stamp` `:407`, `ensure_dataset`, `ensure_system_database`, `free_tenant` `:685`, `drop_made` `:650` | 100 |
| `tenant_lifecycle.py` | `TenantLifecycle`: `create` `:443`, `delete` `:920`, `finish_deletion` `:938` | 145 |
| `tenant_restore.py` | `TenantRestore`: `restore` `:562`, `refuse_other_stamps` `:631`; B14's `_moved`, `_nquads` | 135 |
| `tenancy.py` (face) | `log`, `GrantValidator`, `RootValidator` `:113-116`; `Tenancy`: the constructor builds the parts (routing first, then records with `remember=routing.remember`); `behind`, `set_aside`, `system_database`, `toolkit`, `application`, `stamps_graph`, `database_of`, `tenant_session` keep their bodies; `store_name_of` `:382` and `store_of` `:393` stay on the face (they join the routing cache and the record reader, so neither part needs the other); every other public member a delegate; `_add_root`, `_replace_root` private delegates (D-10). Annotation-only imports under `TYPE_CHECKING` with `from __future__ import annotations` | 290 to 340: see A-1 |

Order: `tenancy > tenant_lifecycle | tenant_restore > tenant_resources > tenant_roots >
access_records | application_database > tenant_routing | tenant_sessions`.

Not in a row above: `ensure_application_database` (`:432`) goes to `TenantResources`;
`_routed_session` (`:259`) stays on the face (`tenant_session` calls it). A name another module
now imports loses its underscore (D-1.5), as in D-2: `_stamp` → `stamp`, `_free_tenant` →
`free_tenant`, `_with_part_iris` → `with_part_iris`, and so for every row of this table.

**A-1, the `Tenancy` face** (DEC-17; the attack's finding 8). `Tenancy` has 31 public members; its
face with one-line delegates (four lines each), the constructor (about 70 lines) and its kept
bodies measures about 290 to 340 lines. If it measures over 300 at task 2.2, its `CEILINGS` entry
is lowered to the measured size, and the bundle PR (task 2.5, already `feat!`) makes the access
records one public part, `tenancy.records` (`AccessRecords`: `get`, `read`, `records`, `tenants`,
`visible_tenants`, `tenant_of`, `access_records`, `has_record`, `caller_access`,
`database_names`, `set_grants`), and drops those eleven delegates, so callers use the narrow
interface they need (`cosmic-python` CC-ISP) and the face leaves `CEILINGS`.

| Module | Holds | Est. |
|---|---|---|
| `tenancy/services/dump_checks.py` | `FORMAT_VERSION` `:57`, `check_schema` `:344`, `check_stamp_agrees` `:359`, `check_manifest` `:375` | 75 |
| `tenancy/services/dump_reading.py` | `MANIFEST` … `_DAMAGED` `:58-63`, `_Budget` `:159`, `_block_cost`, `_Counted` `:182`, `opened` `:267`, `_readable`, `_member`, `_read`, `_manifest` `:323`, `_parsed`, `_blobs` `:404`, `_check_key`, `_finish` `:445`; B14's `_Head`, `_head`, `_blobs_async` | 250 |
| `tenancy/services/tenant_dump.py` (face) | `dump` `:69`, `_recorded_version`, `_toolkit_version`, `_add`, `restore` `:202`; B14's `_open_writer`; both log calls | 230 |
| `tenancy/services/database_migration.py` | `DatabaseMigration` (built with the face's `log`): `migrate_schema` `:222`, `_stamp_of`, `_read_stamp`, `_apply` `:281`, `_not_forward`, `_name`, `_failed` `:327` | 145 |
| `tenancy/services/migration_runner.py` (face) | `migrate_database` `:46`, `migrate_shared` `:76`, `migrate_tenants` `:117`, `migrate_dataset` `:162`, `_migrate_in_memory`, `_held`, `_refused`, `_shared_databases` | 210 |
| `migrations/services/migration_stamps.py` | `stamp_problems` `:451` … `stamp_if_none` `:532` | 110 |
| `migrations/services/grant_operations.py` | the grant templates `:75-85`, `grant_steps` `:296`, `rename_steps`, `drop_step`, `grant_problem` `:403`, `name_problem`, `overlap_problem`, `named` `:431` | 105 |
| `migrations/services/migration_chains.py` | `Chain` `:127`, `load_chain`, `SchemaChain` `:180`, `chain_of`, `versions`, `first_version`, `current_version`, `pending_from`, `_file_problem`, `_one_per` | 115 |
| `migrations/services/migrations.py` (stays) | `load_migration` `:88`, `migration_file_name`, `migration_request` `:267` and their helpers (`load_migration` and `migration_request` stay together: `test_migration_files.py:224` patches one and the other must see it) | 265 |

Orders: `tenant_dump > dump_reading > dump_checks`; `migration_runner > database_migration`;
`migration_chains > migrations > grant_operations | migration_stamps`.

### D-4

**Stage 3, iris, schema, core, access** (waits: B4; B10 merged; B5 merged). One builder in its
own worktree runs `make generate` (AGENTS.md: a manifest input changes).

`iris/services/iris.py` (785; the class `Iris` 573 lines):

| Module | Holds | Est. |
|---|---|---|
| `iri_policy.py` | the pure policy functions: `:44-50` constants, `resource_name_of` (was `_resource_name`), `templates_of` (`_templates`), `check_iri_policy` `:62`, `check_template` `:84`, `DEFAULT_ALPHABET` … `_PROBE_UUID` `:92-107`, `canonical_spec`, `iri_template_variables` `:116`, `effective_policy` `:125`, `policy_differences` `:144`, `IdSource` `:159`, `draw_id` `:162`, `id_pattern`, `alternation`, `compile_template` (was `_compile`), `parts` | 185 |
| `iri_templates.py` | `IriTemplates`, built from the policy and frozen: the effective policy, the template of each resource, `nested_parts`, `part_needs_type`, the tenant and object specs, `application`, the reserved patterns and the seven patterns (`:215-362`), each still a `cached_property` compiled on first use, as today (`:207-209`), so no error moves to construction time | 150 |
| `iri_minter.py` | `IriMinter(templates, id_source)`: `_id_of` `:285`, `_new_id` `:535`, `mint_tenant`, `tenant`, `tenant_id_of`, `access`, `meta`, `registry`, `provenance`, `mint_aggregate`, `aggregate`, `mint_part`, `mint_loaded_graph`, `activity`, `principal`, `resource_name` (`:542-658`) | 150 |
| `iri_reader.py` | `IriReader(templates)`: the reads of an IRI, `_reads_reserved` `:662` … `tenant_of_access` `:751` | 130 |
| `iri_checks.py` | `require_policy_holds(templates, ...)`: the constructor checks `_require_*` `:364-465`, `require_roots_apart` `:466`, the probes `:495-531` (they call `draw_id`: the three patches of `test_iris_application_adversarial.py:250-353` target this module, D-10) | 175 |
| `iris.py` (face) | `Iris`: `__init__` builds the templates, runs the checks, builds the minter and the reader; `__setattr__` (frozen); each public member a delegate; `DEFAULT_IRIS` `:777` | 230 |

Order: `iris > iri_checks > iri_minter | iri_reader > iri_templates > iri_policy`.

`schema/services/schema_structure.py`, on B10's result (about 690 lines). Every new module is a
`schema_*` name and joins B10's `READING` list if the generator imports it (D-13):

| Module | Holds | Est. |
|---|---|---|
| `schema_annotations.py` | `ACTIVITY`, `FIELD_NAME_SLOT`, `FIELD_NAME`, `TRUE_TEXT`; `annotation_text`, `annotation`, `workflow_name_of`, `refuses_deletion`, `flag`, `is_owned`, `json_name`, `field_name`, `is_python_name`, `slot_field`, `is_internal`, `is_bookkeeping`, `is_unlabelled`, `is_tenant_root` | 120 |
| `schema_slots.py` | `URI_TYPES`, `LABEL_PREDICATES`; `holds_owned_part`, `holds_iri`, `datatype_of`, `is_lang_range`, `holds_lang_string`, `holds_text`, `label_slots`; and the schema-module reads `is_toolkit_schema`, `own_schemas`, `own_classes`, `declared_slot_names`, `declared_slots` (60 lines alone, a splinter, D-1.3) | 145 |
| `schema_roots.py` | `STORED_FILE_CLASS_URI`, `KEBAB_BOUNDARY`; `stored_file_class`, `_Unset`, `_UNSET`, `is_stored_file`, `is_service_written`, `is_toolkit_written`, `aggregate_roots`, `root_classes`, `_DATABASES`, `database_of`, `database_roots`, `served_roots`, `owned_slots`, `owned_classes`, `kebab_case`, `iri_type_of`, `is_scoped`, `unique_keys_of`, `in_system_database`, `keyed_roots` | 185 |
| `schema_families.py` | `WRITE_SUFFIX`, `ANY_CLASS_URI`; `family`, `concrete_members`, `concrete_class_names`, `own_pointer`, `inherited_pointer`, `write_form`, `derived_slots`, `is_held`, `client_written_roots`, `held_members`, `held_classes`, `write_set`, `concrete_iris`, `dependence_links`; B10's `listable_slots`, `family_kinds`, `family_listable_slots` | 250 |
| `schema_structure.py` (face) | `LABEL`, the `AGGREGATE_ROOT` import its importers use (`checks/boundary.py`, `checks/hard.py`, `listing.py` change to import it from `schema`, D-10), `_set_required`, `apply_defaults`, `generation_view`; B10's `__getattr__` shim | 70 |

Order: `schema_structure > schema_families > schema_roots > schema_slots > schema_annotations >
schema`.

| Module | Holds | Est. |
|---|---|---|
| `schema/services/service_views.py` | `SERVICE_VIEWS` `:105`, `_SERVICE_STORE`, `_SERVICE_LOCK`, `_content_key`, `service_view` `:122`, `_free_dropped_views`, `clear_service_views` `:173` (the cache of service views; the generator imports none, so it is not a reading input) | 90 |
| `schema/services/schema.py` (face) | `:16-50`, `metamodel_importmap`, `generated_folder`, `load_schema` `:90`, the view fixes `:182-335` | 255 |
| `schema/services/template_terms.py` | `registry_terms` `:223`, `key_held_terms`, `key_branch_terms`, `owner_terms`, `listing_terms`, `stamp_guard_terms` `:298` | 105 |
| `schema/services/vocabulary.py` (face) | `:37-217`; its module docstring loses "the factories at the end" | 215 |
| `core/domain/sparql_patterns.py` | `_VARIABLE`, `match_patterns` `:192`, `contains_patterns`, `hop_patterns`, `no_value_patterns`, `value_patterns`, `absent_patterns`, `optional_value_patterns`, `value_variables`, `order_by` `:335` | 150 |
| `core/domain/sparql_check.py` | `CODEPOINT_ESCAPE` `:346` … `MAX_TRIPLE_PATTERNS` `:357`, `checked_group` `:360`, `_parsed`, `_triple_patterns`, `_nodes`, `_node_problem`, `_any_node_problem`, `_template_node_problem` (the only module importing `pyparsing`) | 125 |
| `core/domain/sparql.py` (face) | `SparqlTerm` (generated code imports it here, `rp_schema_templates.yaml:35`), `term`, `fill`, `fragment`, `fill_terms`, `fragment_terms`, `join`, `union`, `Triple`, `triples_block`, `term_list`, `count` `:328` | 190 |

`schema_structure`'s, `service_views`', `template_terms`' and `sparql`'s orders: each part below
its face; `service_views > schema`; `template_terms > vocabulary`; `sparql_patterns | sparql_check
> sparql`.

`access/services/access.py` on B5's result:

| Module | Holds | Est. |
|---|---|---|
| `policy_file.py` (B5's) | `_ROLE_KEY`, `load_role_definitions`, `_definition` (B5 creates the module; this stage moves what is left of the loader into it) | 60 to 90 |
| `caller_access.py` | `CONSTRUCT_CALLER_ACCESS` `:57`, `access_mapper` (was `_access_mapper` `:129`), `load_caller_access` `:134`, `_caller_access` `:164` (the only access module importing the mapper) | 90 |
| `role_permissions.py` | `RolePermissions(definitions)`: what a role permits, `_IMPLY_READ`, `level` `:119`, `validate_ends` `:242`, `scope` `:394`, `permitted_actions`, `system_actions`, `allows`, `prohibited`, `granted` `:439` | 110 |
| `access.py` (face) | `CREATOR_ANY`, `ACTIONS`, `_gate`, `AccessRules` (builds its `RolePermissions`; every public method kept, each body unchanged but the receiver of a moved helper) | 240 |

Order: `access > role_permissions`; `caller_access`, `policy_file` beside it, imported by no face.

### D-5

**Stage 4a, the commit-side rules** (waits: B4; B5; B6 stages 2 and 3, which move
`kit.py`'s `_write_transformers` into `kit_wiring.py` and split `router.py`, `openapi.py`; B14
stage 2, which edits `aggregates.py`). Move PR.

| Module (`collaboration/services/`) | Holds | Est. |
|---|---|---|
| `rule_types.py` | the rule types every part names: `AggregateReader` `:53`, `Decode` `:107`, `AggregateValidator`, `Selection`, `DeleteValidator`, `DeleteSelection`, `WriteTransformer` `:488` (root names; their `public-surface.json` module rows change, D-10) | 110 |
| `aggregate_validators.py` (face) | `AggregateValidators` `:119`, `aggregate_rules` `:184`, `delete_rules`, `DeleteValidators` `:211` | 150 |
| `aggregate_reader.py` | `Reader` (was `_Reader` `:301`), `root_types` `:408`, `ignore` (was `_ignore` `:494`, the snapshot reader's no-op) | 145 |
| `rule_keys.py` | `named_types` `:263`, `model_class`, `select`, `checked_roots` `:645`, `iri`, `chain`, `gather`, `check_callable`, `check_key` `:679` | 100 |
| `rule_runs.py` | `run_aggregate_validators` `:414`, `run_delete_validators` `:457` | 90 |
| `write_transformers.py` | `WriteTransformers` `:498`, `check_served` `:565`, `run_write_transformers` `:583`, `_call_transformer`, `_checked_result` | 175 |
| `write_guards.py` (face) | `WriteGuards`: `__init__` builds `CollectionGuard` and `NestingWalk`; `prepare` `:117`, `prepare_remove` `:155`, `_run_aggregate_validators` `:197`, `_decode`, `_decoded_new`, `_decoded_stored` (keeps `root_types` imported: the patch `write_guards.root_types`, `test_aggregate_validators.py:764`) | 195 |
| `collection_guard.py` | `CollectionGuard`: `check_collection` `:254`, `check_held_member_class`, `holders`, `check_members` `:329`, `unlike_nested` `:440` | 150 |
| `nesting_walk.py` | `CollectionCheck` (was `_CollectionCheck` `:85`; `check_no_cycle` `:355-356` takes one, and `collection_guard` above builds it); `walk_from` `:55`, `exact_heads`; `NestingWalk`: `decoded`, `graph_of`, `decoded_of_class`, `decoded_if_nesting`, `check_no_cycle` `:355`, `rely_on_walked`, `stored_members`, `skeleton`, `members_if_alike`, `collected_or_stored` `:462` | 185 |
| `collection_shape.py` | `COLLECTION_MIXIN` `:55`, `collection_classes`, `collection_class`, `member_class_iris`, `accepted_members`, `outside_member_class`, `decode_collection`, `rule_filters`, `rule_plan`, `Held` `:154` (pure reads of the collection shape) | 130 |
| `collection_reads.py` | `CollectionReads` (the constructor of `:160`, its `PLR0913` entry `ruff.toml:70` moves with it): `require_aggregate`, `require_collections`, `require_served`, `collection_classes`, `listed`, `gather`, `descend`, `sub_collections`, `nested`, `direct`, `collection`, `decoded`, `stored_valid`, `rule_holders`, `meets`, `plan` | 245 |
| `collection_cascade.py` | `CollectionCascade(reads, ...)`: `delete_cascade` `:236`, `service_written_classes`, `require_not_service_written`, `require_of_member_class`, `alike_nested_versions`, `require_room` `:365`, `require_deletable` | 180 |
| `reference_collections.py` (face) | `ReferenceCollections`: builds the reads and the cascade; `members` `:183`, `collections_of` `:207`, `delete_cascade` delegate | 90 |

Order (a new contract `collaboration-rule-parts`, D-11): `write_guards > write_transformers |
rule_runs | aggregate_validators > aggregate_reader | rule_keys > rule_types`; `write_guards >
collection_guard > nesting_walk`. No part imports a face: `rule_runs` and `write_transformers`
name the rule types through `rule_types`. The builder composes these orders into the
contract's one layer list, each part on a row of its own directly below its face (a `|` row makes
its modules independent); an import the composed order forbids is fixed by moving the symbol down
(D-11). Then: `reference_collections > collection_cascade > collection_reads >
collection_shape`. The `find_checks` names `aggregate_validators.py:23-31` re-exports today
(`checked_find_values`, `find_items`, `_adapter`, `refuse_values_not_of_the_slot`) are imported
from `find_checks` by their two test importers; the re-export goes (no shim).

### D-6

**Stage 4b, collaboration and the bus** (waits: B4; B5; B6 stage 3, which edits
`api/entrypoints/sse.py`, a D-8 importer; B10, which makes `iris/domain/layout.py` a manifest
input, D-13). Move PR.

| Module | Holds | Est. |
|---|---|---|
| `collaboration/services/workflow_states.py` | `state_iri` `:87`, `current_state`, `assignees_of`, `with_root_values`, `state_name` `:131` (a concept `assignments`, `transitions` and the root package import on their own) | 55 |
| `collaboration/services/workflow_guard.py` | `Object` and the messages `:32-38`; `values`, `added`, `taking_a_class`, `replaced`, `kept_state`, `kept_assignees` `:298-369` | 110 |
| `collaboration/services/workflow_checks.py` | `name_or_none`, `require_same_workflows` `:149`, `by_name`, `check` `:401`, `by_class`, `by_iri` `:444` | 100 |
| `collaboration/services/workflows.py` (face) | `load_workflow` `:41`, `workflow_file_problem`, `_transition_problem`, `workflow_of` `:114`, `Workflows` `:162-295` | 250 |
| `collaboration/services/assignee_release.py` | `_ROOT_REFUSALS` `:61-69`; `AssigneeRelease` (built with the session, rules, access, workflows, the bound store call and the face's `log`): `run` (the body of `release_unreadable` `:171`), `unreadable` `:209`, `release_root` `:222` | 135 |
| `collaboration/services/assignments.py` (face) | `ASSIGNMENT_CLASS`, `AccessOf`, `Assignments`: `assign`, `assignments`, `_require_*`, `_store`, `_record` `:306`, `_assigned` `:317`, `release_unreadable` a delegate (the pin of `test_private_transaction_pieces.py:55-60` holds) | 250 |
| `collaboration/services/comment_visibility.py` | `visible` `:90`, `climb`, `moment_of` `:131`, `oldest_first` | 60 |
| `collaboration/services/discussion.py` (face) | `COMMENT`, `dependent_records` `:57`, `mint_iri`, `decode_typed`, `Discussion` `:141-320` | 270 |
| `collaboration/services/referrer_reads.py` | `ReferrerReads` (built with the session, view, rules, iris, caller, access and the `Discussion`): `referrers` `:127`, `readable_referrers` `:158`, `require_readable`, `require_names`, `listed` | 120 |
| `collaboration/services/collaboration.py` (face) | `Collaboration`: wiring, `session`, `tenant`, `prefixes`, every other method as today; `referrers`, `readable_referrers` delegates (the router passes `readable_referrers` as `readable=`, `router.py:629`, `:716`) | 270 |
| `messaging/services/bus_work.py` | `_Run` `:37`, `_run`, `_depth`, `Work` `:56-88` | 70 |
| `messaging/services/bus_handlers.py` | the toolkit handlers `transition` `:240`, `comment` `:259` and their binding `handler_name` (was `_name` `:106`), `bind` `:273` | 85 |
| `messaging/services/messagebus.py` (face) | `log` (the pinned name, `test_messagebus.py:434`), `Handler`, `Observer`, `command` `:91`, `_refuse_filled`, `MessageBus` `:110-237`, `bootstrap` `:299` | 210 |

Orders: `workflows > workflow_guard | workflow_checks > workflow_states`; `assignments >
assignee_release`; `discussion > comment_visibility`; `collaboration > referrer_reads`;
`messagebus > bus_handlers > bus_work`. `Work`'s root name stays (`__init__.py:341` lazy map
points at `bus_work`).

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

### D-8

**The provenance and activity-id home** (stage 4b, second PR; DEC-11; F-P1A-011, F-P1A-029).

- `iris/domain/layout.py` gains `URN_UUID: Final = "urn:uuid:"` beside `is_canonical_uuid`
  (`:102`). `_PROVISIONAL_PREFIX` (`iris.py:105`, in `iri_policy` after stage 3, D-4's `:92-107`
  range) is removed and its users read `URN_UUID`; `stored_triples.new_marker` (`:90`) uses it;
  `ID_PREFIX` (`provenance.py:31`, imported by `tests/integration/store/test_activity_cost.py:26`)
  stays a public name of `activity_ids`, defined as `ID_PREFIX: Final = URN_UUID` (one literal,
  two names, the second kept for its importers); its importer
  `tests/integration/store/test_activity_cost.py:26` imports it from `activity_ids`.
- `provenance/services/activity_ids.py` (new, about 50): `new_activity_id`, `is_activity_id` (from
  `provenance.py:31-44`) and `new_activity(cls, **slots)`, the one mint. Its callers:
  `discussion.py:295`, `:297`; `activity_record`; `messagebus.command` (its public name stays, its
  body calls `new_activity`); `api/services/file_removal.py:53`; B4's `Ledger.placed_activity`
  (today `session.py:1641-1646`, a bare `uuid4` it fills into the policy's activity template),
  which draws it as `iris.activity_uuid(new_activity_id())` (`iris.py:688-702` strips the
  prefix). If `commit_state.py` measures over 300 with the edit, B4's named fallback applies
  (`commit_intake.py`).
- `provenance/services/activity_reads.py` (new, about 120): `activities_about`, `activity_record`,
  `decode_activity` and their helpers (from `collaboration/services/aggregate_activities.py` and
  `persistence/services/decoding.py:15`), `moment_of` (from `comment_visibility`, which keeps
  `visible`, `climb`, `oldest_first`, about 45 lines: a concept the tests import on their own,
  `test_discussion_visible.py:7`, so not a splinter by D-1.3), and two
  Protocols that keep provenance below persistence (`themes-ordered`): `GraphDecoder`
  (`from_graph`, which `Mapper` satisfies, `mapper.py:285`) and `ActivitySource` (`activities`,
  which `Session` satisfies, `session.py:682`).
- `persistence/services/decoding.py` keeps `error_text` only (a log formatter, not provenance);
  `collaboration/services/aggregate_activities.py` is removed. Importers repointed:
  `transitions.py:24-26`, `assignments.py`, `assignee_release.py`, `events/services/relay.py:26`,
  `api/entrypoints/sse.py:32`, `tests/unit/persistence/test_decode_activity.py:14`.
- The mint-site test (D-12) holds it.

### D-9

**The `Tenancy` bundle** (stage 2, second PR; DEC-12; F-P1A-020).

- `SessionInvariants` moves from `collaboration/services/schema_sessions.py:39` to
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
- `keys`: `Tenancy` derives them from its mapper as today (`aggregate_keys(mapper.view)`, `:189`).
  Invariants whose `keys` are empty or equal to the derived keys are accepted (the kit builds its
  invariants with `schema_invariants(view, limits)`, which carries `keys=aggregate_keys(view)`,
  `kit.py:283`, `schema_sessions.py:67-72`, and passes them on); any other keys raise
  `ValueError("Tenancy derives the unique keys from its mapper: pass invariants without keys or
  with the schema's own")`.
- The 52 construction sites: `kit_wiring.wire()` (after B6) and 51 in 30 test files; only nine
  pass a session keyword (the kit's seven; `test_tenancy.py:105`, `:321`, `:833`;
  `test_messagebus_adversarial.py:897`) or forward `**kwargs` (four files). The others are
  unchanged.
- Docs: `howto/store-and-read.adoc:554` ("unless you pass `removals=`") names `invariants=`; the
  CHANGELOG `feat!` entry and a migration note (before and after); `make docs-reference`
  regenerates `python-api.adoc`.

### D-10

**What a test or a library body may change** (DEC-4). In a move PR, nothing but:

| Allowed edit | Rows found by the readers (each stage's first task greps again, D-14) |
|---|---|
| an import line | every importer of a moved name (the readers' lists; a builder lists them with `ast-grep` on `from <face module> import $$$`) |
| a qualifier: `module.name` → `new_module.name` | `vocabulary` callers `v.<factory>` (`migrations.py:285`, `listing.py:577`, `write_request.py:216`, `:236`, `:240`, `unique_keys.py:139`, `:149`, `:172`, `test_term_models.py:64-71`); `schema_structure.stored_file_class` (`test_schema_imports_no_upper_module.py:11`), `schema_structure.refusing_classes` (`test_referenced_removals.py:48`); `queue.admit`, `queue.RESERVED_SLOTS` (`test_run_queue.py:258`, `:143`) |
| a receiver: `self._helper(...)` → `self._part.helper(...)` | each face's calls into its parts; `kit.tenancy._rules` → the part holding `rules` after B5 (`_records._rules` today; named at stage start, D-14) (`tests/scene.py:91`, an assignment); `._collections._require_room` → `._collections._cascade.require_room` (`test_collaboration_collections.py:541`); `iris._reserved` → `iris._templates.reserved` (`test_iris_policy.py:216`) |
| a patch target | `"rdf_persistence.testkit.fakes.prepare_update"` → `fake_store` (`test_fakes.py:257`); `iris_module.draw_id` → `iri_checks.draw_id` (`test_iris_application_adversarial.py:250-353`) |
| a structure pin | `test_log_calls.py` (checks `self._log.<level>` calls too, D-1.6; one edit, in the first stage that runs, by whichever of B4, B6 or this change lands it first), `CEILINGS`, `PACKAGES`, `layout_table.py` rows, `HEAVY` (`migrations.services.migrations` row gains `migration_stamps`, `migration_chains`, `grant_operations`), `HAND_WRITTEN` (`write_guards.py:_CollectionCheck` → `nesting_walk.py:CollectionCheck`; `run_queue.py:Demand` → `queue_rule.py`, `_Admission`, `_Plan` → `queue_slots.py`; B14's `_Head` → `dump_reading.py`), `test_private_transaction_pieces.py` (`reference_collections.py` → `collection_cascade.py`, `:22`, `:26`), `test_term_models.py:248` (gains `grant_operations`, `migration_stamps`), `test_test_control_imports.py` `ALLOWED` (a row per new tool module), `test_removed_keywords_adversarial.py:52-53` (`tenant_dump` → `dump_reading`), `public-surface.json` module rows of moved public names (`IdSource` → `iri_policy`, `load_caller_access` → `caller_access`, `load_role_definitions` → `policy_file`, `service_view` → `service_views`, `state_iri`, `state_name` → `workflow_states`, `Work` → `bus_work`, `AggregateReader`, `AggregateValidator`, `DeleteValidator`, `WriteTransformer` → `rule_types`) |

Never an expected value, message, logger name or span. A redesign PR changes, beyond these, only
what its D names (D-7's three call sites; D-8's importers; D-9's construction sites and the
`removals=` page) and adds its tests.

### D-11

**Contracts and lists** (`.importlinter`, the tools). Each stage adds one `layers` contract,
not exhaustive, per face, its layers the order of D-2 to D-6 (B4's `session-parts` form):
`testkit-fakes-parts` (and, after `.importlinter`'s `root_packages` gains
`rdf_persistence_test_control`, `test-control-parts` for the three tools); `tenancy-parts`,
`tenant-dump-parts`, `runner-parts`, `migrations-parts`; `iris-parts`, `schema-structure-parts`,
`sparql-parts`, `access-parts`; `collaboration-rule-parts`; `workflow-parts`, `bus-parts`. Each
new collaboration or messaging module joins `collaboration-layers` (`.importlinter:277-289`) on a
row of its own directly below its face (a module on its face's `|` row would be independent of
it, and the face could not import it); `tenancy-without-the-runner` (`:311`) gains the tenancy parts as sources
and `database_migration` as forbidden; `works-without-the-generate-extra` (`:138`, its source list at `:156-157`) and its pin
`test_technical_split.py:465-469` gain the new `schema_*` modules. No `TYPE_CHECKING` edge is
needed by D-2 to D-6; a builder who finds one moves the symbol down (D-1.4), never adds an ignore.
`tests/unit/package/test_theme_contracts.py` pins each new contract's layer list.

`PACKAGES` in `test_module_size.py` gains `test-control/rdf_persistence_test_control` (DEC-9);
`counted` reads it by path as the other two. `setup.cfg:21` (mutation testing) names
`iris/services/iris.py`: it gains the iris parts. `.github/workflows/generator.yaml:18-19` (path
triggers) gains the new `schema_*` files.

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
  versions after B4 (today `session.py:1336`, `:1394`; named at stage start, D-14); (b) a string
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

**Manifest inputs** (stage 3). After B10, the generator reads the library through
`library_interface.READING`; `test_library_interface` fails on a generator import of an unlisted
module. Every new `schema_*` module the generator imports joins `READING` in the task that makes
it; `service_views`, `template_terms`, `sparql_patterns`, `sparql_check` do not (the generator
imports none of them). If B10 keeps the glob instead, the `schema_*` names keep the parts inputs
and `service_views` (not `schema*`) leaves them, which is right. B10's `LOADERS` lists
`access.services.access`: it gains `policy_file` (`load_role_definitions` is imported by
`uml/adapters/write.py:18`, `extensions/asciidoc.py:22`). After B10's D-4, `READING` also makes
`schema/services/vocabulary.py`, `core/domain/sparql.py` and `iris/domain/layout.py` inputs of
every manifest (`generator-boundary/design.md:167-170`). So every task that edits one of them
(3.3, 3.4, and 5.5, which adds `URN_UUID` to `layout.py`) works in its own worktree and runs
`make generate` there; the lead's stage close runs it once more on the stage branch; stage 4b
waits for B10 for this reason.

### D-14

**Stage start and drift** (DEC-8, DEC-10). The lead, at each stage's start: confirm each wait
merged (its merge commit in the brief); `make reindex`; re-read the stage's map lines on that
`develop` (a symbol per row, `find_symbol`), and `grep -rn` `tests/` for the stage's module paths
as text (pins not in D-10). **Drift** is: a mapped symbol gone or renamed; a new public symbol in a
mapped module; a module measured more than 15 % over the line count its in-flight PLAN implies.
On drift the stage goes back to the planner: the D row is re-drawn by D-1's rule, the change is
re-gated on that D and its tasks only, and the brief waits.

**Other changes on the same files** (the attack's finding 6). Besides the named waits, five
planned EPICs edit modules here: `mcp-surface` (`tenancy.py`, `provenance.py`),
`gated-sparql-graphql` (`fakes.py`, `discussion.py`, `collaboration.py`, `sparql.py`),
`model-extension` (`discussion.py`, `collaboration.py`, `aggregate_activities.py`, `iris.py`,
`write_guards.py`), `search` (`fakes.py`), `react-layer` (`workflows.py`). DEC-8 reads "in flight"
as *in delivery*: at a stage's start, any change with an open delivery branch that edits the
stage's files is a wait like the named ones; a change that is only planned is not, and its own
stage start re-reads the moved code (each of those PLANs re-reads its line numbers at stage
start). The lead names, in each stage's brief, which of the five were in delivery and how each
was treated.

## Algorithm / approach

Each move task: the face test (stage's first task) green on `develop`; move the symbols of one D
row by symbol (Serena), bodies unchanged but D-10's receivers; fix importers; edited test files
and `make lint`; the task gate. Redesign task: tests first (D-12), then the change.

**Worked example, two collaborators that do not know each other** (stage 2). Today
`Tenancy._records` (`:745-746`) fills the store-name cache, and `store_name_of` (`:382-391`) reads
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
untouched and green; the logger it pins at `:322`, `:338` is the face's `log`, injected into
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
| A logger name changes | `test_tenancy_stores.py:322`, `:338`, `test_tenant_dump.py:515`, `:555`, `:809`, `test_messagebus.py:434` | the face's `log`, injected into the parts that log (D-1.6) |
| A patch by name stops acting | `test_selection_data.py:289`, `test_changed_tests.py:399`, `test_migration_files.py:224`, `test_aggregate_validators.py:764` | the named symbol stays where D-2 to D-5 keep it |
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
- **RISK-2** The waits hold the change for weeks (B5 is LARGE in three stages; B10 LARGE).
  Likelihood high; impact delay only. Accepted (DEC-8).
- **RISK-3** An in-flight PLAN lands differently from its stated result, and the map of DEC-10
  drifts. Likelihood high for stage 3 (B10, B5) and stage 2 (B14, B5); impact a re-plan and
  re-gate of that stage. Mitigation: D-14's drift check before any brief; the maps name what they
  assume.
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
- **RISK-9** A planned change (D-14's five) starts delivery before a stage here and edits the same
  file. Likelihood medium; impact a wait or a rebase. Mitigation: D-14 (the in-delivery rule), the
  coordinator's view of what is in delivery.
- **RISK-10** `test_log_calls.py` is edited by whichever of B4 (`SESSION_LOGGER`), B6
  (`KIT_LOGGER`) and this change runs first; their PLANs prescribe a module-level logger constant
  that the test refuses today. Likelihood certain; impact a red stage if two edit it differently.
  Mitigation: D-1.6's injected logger; the lead tells the coordinator, so B4 and B6 take the same
  form.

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

## Open Questions

None open. The four rounds and the gate's question of [inputs/qa.md](inputs/qa.md) settle DEC-1
to DEC-17 (A-1 by DEC-17). The planner's
own choices, overrulable at sign-off: D-1.6's injected logger; D-7's named subtypes and
`RootRuleRegistry`; D-8's two Protocols; `iris` outside the bundle and the keys rule (D-9); D-14's
reading of "in flight"; the module names of D-2 to D-6.
