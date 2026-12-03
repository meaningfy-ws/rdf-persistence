# P1 (code), API and generator, blind (M2, task 2.2)

Pass question: what can the code do, and what requirements does it imply? Read as if no spec
existed (DEC-3). Scope: `rdf_persistence/api/` and `rdf_persistence_generation/` (templates and
`model/rp_generation.yaml` included), plus the library symbols an endpoint reaches. All `path:line`
are at the pin `1431881bb`, read in the worktree. Requirement rows: `catalogue-rows-p1b.md`.

## Summary

**What the code is.** The API package is a *service kit*: `install_service`
(`rdf_persistence/api/entrypoints/service.py:52`) mounts on a consumer's FastAPI app a router that
is built at start-up from the LinkML schema (`build_router`, `rdf_persistence/api/entrypoints/router.py:1134`):
tenant routes, one set of CRUD routes per aggregate root class, a batch transaction route, an SSE
event stream, a cross-type lookup, a tenant prefix registry, collection, referrer and workflow
routes, the JSON-LD context and an OpenAPI document. `ServiceKit`
(`rdf_persistence/api/entrypoints/kit.py:159`) is both the composition root and the consumer's
façade for what has no route (dump, restore, sweep, files, application data, assignee release).
The generator ships two commands: `rp-generate` (LinkML to Pydantic, SHACL, JSON-LD context and
frames, OpenAPI components, TypeScript types, Mermaid diagrams, AsciiDoc reference, a schema lock
and a drafted migration; `rdf_persistence_generation/steps.py:303-317`) and `rp-uml2linkml`
(Enterprise Architect `.qea` to LinkML, roles and workflow files;
`rdf_persistence_generation/uml/entrypoints/cli.py:192`).

**Top five findings by severity**

1. F-P1B-013 (high): the EA-first path is one-way. The `.qea` is opened read-only and nothing writes
   back to it, so a change made in LinkML is lost at the next conversion or the two drift.
2. F-P1B-001 (high): `ServiceKit` holds the composition root and about thirty consumer-facing
   operations in one 840-line class.
3. F-P1B-002 (high): `Documents` holds parsing, framing, expansion, SHACL validation, rendering and
   summaries in one class of about sixty methods.
4. F-P1B-005 (medium, security): any caller with a valid token can create a tenant through
   `POST /{tenant_segment}`; no action is checked, only a consumer root validator can refuse.
5. F-P1B-006 (medium): discussions, assignments, files, tenant dump/restore/sweep and application
   data are library or kit capabilities with no generic route; every consumer writes those routes.

**Unexpected**

- The read side negotiates seven representations (JSON, JSON-LD, Turtle, N-Triples, N-Quads, TriG,
  RDF/XML; `rdf_persistence/core/domain/media.py:15`), the write side two (JSON, JSON-LD;
  `router.py:519`).
- The generator models itself in LinkML: `rp_generation.yaml` is 3,001 lines with 79 classes and
  enums (F-P1B-016), including the UML records the converter reads.
- A `testkit/conformance.py` in the generator imports the API's `Documents` and the SHACL runner
  (`rdf_persistence_generation/testkit/conformance.py:29-30`): the generator reaches into the API
  package, not only into the schema services.
- A generic `PUT` can open up to three tenant sessions and read the aggregate graph up to three
  times before writing (F-P1B-004).

**Limits of this pass**

- Accepted leaks: the auto-loaded `AGENTS.md`/`CLAUDE.md` (it names the layers, the generator and
  MWBv2), and docstrings citing `PD-`, `D-`, `DEC-`, `rp-` ids, read as part of the code.
- GitNexus: the worktree index (`.worktrees/toolkit-critical-review`, commit `f944e3c24`) was not
  listed during the whole pass (`list_repos` checked four times; `route_map` with that path answered
  "Repository not found"). No GitNexus flow is cited. The endpoint-to-library map below comes from
  reading the route closures and the symbols they call (Serena `find_symbol` with bodies,
  `find_referencing_symbols`). Capability evidence names a test instead, taken only from Serena
  results (`find_symbol` over `tests/`, `get_symbols_overview` of one test file); no test file was
  opened.
- No forbidden path was read. `pyproject.toml` (not forbidden) was read for the console scripts and
  `[tool.rp-generate]` rows.
- Metrics are from `grep`/`wc` over the worktree; the commands are given with each.

## Capabilities by feature area (D-8)

Each line: capability, symbol(s), and the evidence (test named as Serena listed it).

### 1. Modelling (EA-first and LinkML-first)

- **Generate every artefact from a LinkML schema**, per `[[tool.rp-generate]]` row:
  `rdf_persistence_generation/cli.py:148` `main`, `pipeline.py:245` `generate`, `steps.py:303-317`
  `STEPS` (lint, boundary, hard, rules, lock check, python, shapes, context, OpenAPI components,
  TypeScript, diagrams, docs, lock). Test: `tests/generator/unit/test_generate_cli.py`
  `test_a_run_writes_the_classes_to_the_package_folder`.
- **Check without writing** (`--check`): steps that write are skipped, freshness compared with the
  manifest, written code imported and type-checked (`cli.py:83-91`, `cli.py:109-134`;
  `checks/importable.py`). Test: `tests/generator/integration/test_generated_code_imports.py`
  `test_classes_named_after_the_names_a_generated_module_imports_import_validate_and_type_check`.
- **All-or-nothing publication**: staging folder, move on success, per-target manifest with hashes,
  stale files deleted only when unchanged (`pipeline.py:163-205`, `manifest.py`). Test:
  `tests/generator/unit/test_freshness.py` `test_a_fresh_run_passes_the_check`.
- **Schema rules enforced before generation**: hard check (IRIs, titles, paths, mixins;
  `checks/hard.py`), boundary check (ownership and imports; `checks/boundary.py`), unsupported
  LinkML rules (`checks/rules.py`), dependence, application classes, project-wide IRI uniqueness
  (`checks/project_iris.py`), LinkML lint with the toolkit's raised rules (`steps.py:108-126`).
  Tests: `tests/generator/unit/test_hard_check.py` `test_the_toy_library_passes`;
  `tests/generator/unit/test_project_iris.py`
  `test_project_iri_check_refuses_a_clash_once_and_passes_the_rest`.
- **Schema lock and drafted migration**: the stored shape is summarised by IRI, changes are
  classified, a migration is drafted for review (`lock.py:1-6`, `lock_step.py` `lock_problems`,
  `write_lock`; `--reset-lock`, `cli.py:137-145`). Test: `tests/generator/unit/test_lock_adversarial.py`
  `test_a_slot_moved_between_classes_is_destructive_where_it_left`.
- **Generated Pydantic with validators the stock generator lacks** (`extensions/pydantic_split.py`,
  `extensions/pydantic_validators.py`), **SHACL with `sh:xone`/`sh:or`**
  (`extensions/shacl.py`, `extensions/shacl_constraints.py`), **JSON-LD context and one frame per
  aggregate** (`extensions/jsonld_context.py`). Tests: `tests/generator/unit/test_ext_shacl.py`
  `test_two_classes_sharing_a_class_uri_get_two_shapes`;
  `tests/generator/unit/test_ext_pydantic_validators.py`.
- **Review artefacts**: one Mermaid class diagram per module (`extensions/mermaid.py:110`), one
  AsciiDoc reference fragment per module with workflows and roles as tables
  (`extensions/asciidoc.py:403`, `templates/asciidoc/module.adoc.jinja:72-81,107-116`). Tests:
  `tests/generator/unit/test_ext_mermaid.py` (file); `tests/generator/unit/test_ext_asciidoc.py`
  `test_t7_the_workflow_of_book`.
- **Consumer test kit**: classes-versus-shapes conformance (`testkit/conformance.py`), JSON/RDF/frame
  round trip (`testkit/roundtrip.py`), Hypothesis strategies from a schema
  (`testkit/strategies.py`), a pytest plugin stopping a session on stale generated code
  (`testkit/freshness.py`). Test: `tests/generator/unit/test_conformance.py`
  `test_every_case_row_is_accepted_and_refused_alike_by_classes_and_shapes`.
- **EA `.qea` to LinkML** (`rp-uml2linkml`): read-only SQLite reader with schema check
  (`uml/adapters/qea/database.py:95-132`), pure conversion (`uml/services/convert.py:196-234`:
  classes, aggregates from compositions, slots, shared slots, toolkit slots, modules and imports,
  roles from Objects, workflows from Statechart diagrams), `--check` for conventions only
  (`uml/entrypoints/cli.py:183-189`), staged atomic write with the library's loaders checking roles
  and workflow files (`uml/adapters/write.py:143-201`). Tests:
  `tests/generator/unit/test_uml_qea.py`
  `test_state_machine_rows_leave_the_classes_and_links_as_they_were`;
  `tests/generator/unit/test_uml_write.py` `test_a_staged_workflow_the_loader_refuses_moves_nothing`;
  `tests/generator/unit/test_uml_workflows.py` `test_the_design_example_is_the_workflow_it_yields`.

### 2. CRUD and queries

- **Routes per aggregate type, derived from the schema at start-up**: list, create, read, replace,
  delete (`router.py:1008-1107` `add_aggregate_routes`); a class added needs only a restart
  (`router.py:3-4`). Service-written classes get read routes only (`router.py:1102-1104`). Test:
  `tests/integration/api/test_router.py`
  `test_a_new_class_in_the_model_is_served_after_a_restart_with_no_code_added`.
- **Listing with filters, sort, paging** through `Listings.plan` and `Session.page`
  (`router.py:335-357`); **summary projection** with `fields` and a keyset cursor
  (`catalogue_routes.py:105-134`); **NDJSON stream of every match** by keyset pages, stopping when
  the client leaves (`catalogue_routes.py:137-204`). Test: `tests/unit/api/test_catalogue_routes.py`
  `test_an_aggregate_listing_is_served_as_json_json_ld_or_ndjson_and_a_summary_one_not_as_json_ld`.
- **Read in seven representations** (`negotiation.py:96-102` `accepted_media_type`,
  `core/domain/media.py:15`). Test: `tests/unit/api/test_router.py`
  `test_a_book_is_served_in_each_representation_asked_for`.
- **Referrers of an aggregate**, with optional labels (`router.py:410-446`), **members of a
  collection**, optionally deep (`router.py:359-408`), **collections that hold an aggregate**
  (`router.py:448-476`). Tests: `tests/integration/api/test_router.py`
  `test_referrers_hide_what_the_reader_may_not_read_and_count_it`,
  `test_a_deep_read_pages_after_the_walk_and_hides_what_the_reader_may_not_read`;
  `tests/unit/api/test_collections_route.py` (file).
- **Kit read by slot value** for consumer code (`kit.py:774-805` `aggregates_with`, over
  `Session.find_graphs`). Evidence: symbol only; no test name found in this pass (unverified).

### 3. Transactions and concurrency

- **Optimistic concurrency on every write**: `If-Match` required (428 without, 409 stale;
  `negotiation.py` `matched_version`, `router.py:548-570`, `router.py:599-632`). Tests:
  `tests/unit/api/test_negotiation.py` `test_an_update_without_if_match_is_a_precondition_required`;
  `tests/integration/api/test_router.py`
  `test_a_stale_replace_is_a_409_problem_and_the_book_is_unchanged`,
  `test_two_replaces_in_flight_leave_exactly_one_winner`.
- **Batch of creates, replaces and deletes in one transaction**, all or none, each operation checked
  as its own route checks it, refusals carrying `Operation-Index` (`router.py:678-756`,
  `api/services/aggregates.py:311-358` `write_all`, library `Session.transaction`). Tests:
  `tests/integration/api/test_router.py` `test_a_book_moves_between_two_shelves_in_one_transaction`,
  `test_a_stale_second_operation_leaves_both_shelves_as_they_were`.
- **Collection delete with its members** (`?cascade=members`; `router.py:634-644`, library
  `Collaboration.delete_cascade` `rdf_persistence/collaboration/services/collaboration.py:292`).
  Test: `tests/integration/api/test_router.py`
  `test_a_cascade_refused_in_use_leaves_the_shelf_the_author_and_the_book_as_they_were`.

### 4. Validation

- **Every write body validated by the generated SHACL shapes** before anything is stored
  (`api/services/aggregates.py:454-470` `_triples`, `api/services/documents.py:705-713`
  `Documents.validate`, `api/services/shacl.py:87-118` warm-up then lock-free validation). Test:
  `tests/unit/api/test_router.py` `test_a_book_that_fails_its_shape_is_a_422_and_writes_nothing`.
- **Consumer rules plugged in by class**: aggregate validators, delete validators, write
  transformers deriving fields, grant and root validators, refusal problem classes
  (`service.py:52-78`, `kit.py:340-363`). Test: `tests/unit/api/test_tenant_write_validators_adversarial.py`
  `test_a_refusal_on_rename_is_a_422_and_the_label_stays`.
- **Body round trip**: a read body put back is accepted unchanged (`aggregates.py:154-169`). Test:
  `tests/unit/api/test_read_body_round_trip.py`
  `test_a_read_body_put_back_is_accepted_and_stores_the_same_triples`.
- **Body size limit** before reading (`router.py:179-199` `limited_body`).

### 5. Identity and tenancy

- **Tenants over HTTP**: list visible tenants, create, read and replace the root object, delete,
  rename (`router.py:647-923`; library `Tenancy.visible_tenants`, `create`, `rename`, `delete` in
  `rdf_persistence/tenancy/services/tenancy.py:878,443,757,920`). Test:
  `tests/unit/api/test_record_etag_adversarial.py` `test_the_record_etag_moves_after_a_rename`.
- **IRIs minted by policy** for tenants, aggregates and parts (`aggregates.py:419-421` `_new_iri`,
  `aggregates.py:63-69` `iri_of`); a policy change refuses start-up (`service.py:293`
  `guard_iri_policy`). Test: `tests/unit/api/test_iri_policy_checks.py`
  `test_an_iri_the_policy_would_not_mint_is_refused_and_nothing_is_sent`.
- **Several stores** (`stores=`), tenant dump to a tar archive, restore as a new tenant, sweep of
  orphan graphs and blobs (`kit.py:614-700`), **application (non-tenant) data**
  (`kit.py:967-1001`). Test: `tests/unit/api/test_toolkit_wiring_adversarial.py`
  `test_the_restore_gets_the_limits_group_of_the_kit`.
- **Start-up**: system and application databases created, shared and tenant migrations run, a
  failing tenant set aside (503 `tenant-behind`), shadowed consumer routes refused
  (`service.py:285-315`). Test: `tests/unit/api/test_service_shadowed_routes.py`
  `test_the_consumers_move_on_a_declined_class_lets_the_service_start`.

### 6. Access control

- **Bearer token, then the route's action on its target**, before the route runs (`auth.py:26-103`
  `Gate`; library `load_caller_access`, `AccessRules.require`). Test: `tests/unit/api/test_router.py`
  `test_each_route_asks_for_its_action`, `test_a_prohibition_beats_a_role`.
- **Allowed actions and held roles in response headers** of a read (`router.py:321-333`). Test:
  `test_the_aggregate_read_lists_what_the_caller_may_do`.
- **Grants read and replaced over HTTP**, then assignees who lost `read` released
  (`router.py:833-848`, `kit.py:860-893`). Test: `tests/unit/api/test_record_etag_adversarial.py`
  `test_the_record_etag_moves_when_the_grants_are_replaced`.
- **Hidden aggregates left out of listings and counts**, slot-level reading in summaries
  (`router.py:342`, `catalogue_routes.py:87-93` `readable_slots`).
- **Consumer routes reuse the checks**: `require`, `require_aggregate`, `require_principal`,
  `authorise`, `require_application` (`kit.py:502-594`, `kit.py:967-983`). Test:
  `tests/unit/api/test_kit_require_principal.py`
  `test_a_grant_removed_between_two_calls_is_refused_at_the_second`.

### 7. Discussions and annotations

- No generic route. The library's `Collaboration.comment` and `thread`
  (`collaboration.py:197`, `collaboration.py:222`) are reachable from a consumer through
  `kit.collaboration` (`kit.py:807-820`); the only non-test caller found is
  `rdf_persistence/messaging/services/messagebus.py:262` (Serena `find_referencing_symbols`). A move
  may carry a comment that lands in the thread (`router.py:593-595`). Test:
  `tests/unit/api/test_transition_route.py` `test_the_comment_of_a_move_lands_in_the_thread`.

### 8. Workflow and state

- **Move an aggregate to a state** and **list its moves** (`router.py:572-597`, `router.py:478-499`,
  `router.py:942-976`; library `Collaboration.transition`, `transitions`,
  `collaboration.py:229,248`); a consumer may decline the generic move (`declined_moves`,
  `router.py:1134-1146`). Tests: `tests/unit/api/test_transition_route.py`
  `test_a_reader_moves_where_the_edge_gives_it_a_role_but_cannot_put`,
  `test_a_declined_move_answers_405_and_keeps_the_history`; `tests/unit/api/test_transitions_route.py`
  `test_two_moves_are_listed_oldest_first_with_their_states_and_agents`.
- Assignment (`Collaboration.assign`, `collaboration.py:255`) has no route.

### 9. Events and change feeds

- **SSE stream of a tenant's activities** with `Last-Event-ID` resume, keep-alive, access re-read
  by TTL and a maximum lifetime (`sse.py:53-115`; library `event_stream`, `EventHub`,
  `decode_activity`). Tests: `tests/unit/api/test_events_route.py`
  `test_a_stream_whose_queue_filled_is_ended_and_a_resume_returns_each_missed_activity_once`,
  `test_a_grant_removed_while_following_ends_the_stream_at_the_next_event`.
- **Cross-deployment relay**: commits published to an event bus and received from other deployments
  (`kit.py:365-492` `_publish`, `receive`, `_hand_over`; `service.py:301-303`). Test:
  `tests/unit/api/test_receive.py` `test_the_envelope_links_the_context_under_the_mount_prefix`.

### 10. Provenance and tracing

- Each commit is an `Activity` handed to the message bus and the relay (`kit.py:365-369`); move
  history carries states and agents (see area 8). Structured log context on every failure path
  (`kit.py` `log_extra(LogContext(...))`). No route reads provenance beyond the move history and the
  event stream.

### 11. Files

- No upload or download route. The kit removes a file aggregate with the blobs only it names
  (`kit.py:702-741` → `api/services/file_removal.py`), sweeps unowned blobs (`kit.py:614-641`), and
  answers a tenant's bucket (`kit.py:596-603`). Test: `tests/unit/api/test_remove_with_files.py`
  `test_a_failing_blob_delete_still_removes_the_aggregate_and_logs`.

### 12. Search

- **Lookup across types by text**: exact IRI, labels and slots marked for lookup, contained text,
  case ignored, best match first, at most 200 (`catalogue_routes.py:227-262`, `kit.py:748-772`,
  `api/services/lookup.py:131-157` `Lookups.find`, library `Catalogue.lookup`). Tests:
  `tests/unit/api/test_kit_lookup.py` `test_exact_then_prefix_then_the_rest_and_each_group_alphabetical`,
  `test_a_lookup_narrowed_to_a_type_answers_that_type_only`. No full-text index, no ranking beyond
  the three groups the test names.

### 13. API surfaces

- REST with RFC 9457 problems (`problems.py`), an OpenAPI document built from the generated
  component schemas and the schema (`openapi.py:939-979` `install_openapi`), the public JSON-LD
  context (`router.py:1116-1131`), SSE (area 9). Test: `tests/unit/api/test_openapi.py`
  `test_the_lookup_takes_text_type_and_limit_and_answers_items_as_json_only`.
- No SPARQL, GraphQL or MCP endpoint: `build_router` (`router.py:1134-1171`) adds none.

### 14. LLM exposure

- None in scope (no MCP tool, no LLM-oriented export).

### 15. Client types and SDK

- **TypeScript types** per module plus an index, with one owner of the toolkit's own types across
  targets (`extensions/typescript.py` `render`; `config.py:136-177`). Types only: interfaces, enums,
  unions (`templates/typescript/module.ts.jinja:1-27`). Test:
  `tests/generator/integration/test_generated_artefacts.py` `test_the_fresh_typescript_compiles_strictly`.
- **OpenAPI component schemas** per served schema (`components.py`). Test:
  `tests/generator/unit/test_openapi_components.py`
  `test_a_served_schema_leaves_the_classes_of_another_served_schema_to_its_file`.
- No HTTP client, no React hooks.

### 16. Operations

- **Settings from the environment** for every generated settings model (`environment.py`
  `settings_from_env`). Test: `tests/unit/api/test_environment.py`
  `test_tc40_a_nested_value_is_read_and_every_other_value_keeps_its_default`.
- **Migrations at start-up** (toolkit chain then consumer chain), tenant set aside on failure
  (`service.py:295-298`, `kit.py:242-245`). Test: `tests/unit/api/test_service_migrations.py`
  `test_install_service_without_migrations_is_a_type_error`.
- **Traced, guarded store** (`kit.py:128-130` `toolkit_store`).

### 17. Developer experience

- `--list-python-folders` for make targets (`cli.py:102-106`), problems one line each with a fix
  hint (`problems.py`, `manifest.py` `fix_hint`), golden tests per extension (Serena:
  `tests/generator/unit/test_extension_register.py`
  `test_every_extension_golden_test_asserts_against_a_golden`), and the e2e serving of a generated
  library (`tests/generator/e2e/test_generated_library_served.py`).

## Endpoint-to-library map

Paths: `{seg}` is `settings.tenant_segment`, `{p}` an aggregate's `rp_path`, `{id}` its id. Gate is
the action the route's dependency checks (`auth.py:83-103`). Library symbols are those the route
closure calls, read from the bodies; no GitNexus flow was available (Summary, limits).

| Method and path | Gate | API symbol | Library symbols reached |
|---|---|---|---|
| GET `/context.jsonld` | public | `add_context_route` `router.py:1116` | `Documents.context` (generated context) |
| GET `/{seg}` | token only | `TenantApi.listing` `router.py:800` | `Tenancy.visible_tenants` `tenancy.py:878`, `AccessRules` |
| POST `/{seg}` | token only | `TenantApi.create` `router.py:654` | `Tenancy.create` `tenancy.py:443` (root validators, store, bucket) |
| GET `/{seg}/{t}` | read | `TenantApi.read_root` `router.py:664` | `Aggregates.read` → `Tenancy.tenant_session`, `Session.get_graph`; `Tenancy.get`; `AccessRules.allowed_actions`, `roles` |
| PUT `/{seg}/{t}` | modify | `TenantApi.replace_root` `router.py:673` | `Aggregates.replace` → `Tenancy.vet_root` `tenancy.py:800`, `Session.replace_graph` |
| DELETE `/{seg}/{t}` | administer | `TenantApi.delete` `router.py:826` | `Tenancy.delete` `tenancy.py:920` |
| GET, PUT `/{seg}/{t}/grants` | administer | `TenantApi.grants`, `set_grants` `router.py:833,838` | `Tenancy.get`; `ServiceKit.set_grants` `kit.py:860` → `Tenancy.set_grants` `tenancy.py:830`, `Assignments.release_unreadable` |
| PUT `/{seg}/{t}/label` | modify | `TenantApi.set_label` `router.py:850` | `Tenancy.rename` `tenancy.py:757` |
| POST `/{seg}/{t}/rp-transactions` | read, then each operation's own action | `TenantApi.transactions` `router.py:678` | `AccessRules.require`; `Aggregates.write_all` `aggregates.py:311` → `Session.transaction`, `Transaction.add_graph`/`replace_graph`/`remove`; `Collaboration.readable_referrers` |
| GET, POST `/{seg}/{t}/{prefix path}`; PUT, DELETE `…/{prefix_id}` | read / modify | `add_prefix_routes` `prefix_routes.py:121` | `Collaboration.prefixes` `collaboration.py:119` (`entries`, `declare`, `replace`, `remove`, `version_of`) |
| GET `/{seg}/{t}/rp-events` | read | `add_events_route` `sse.py:53` | `event_stream`, `EventHub`, `decode_activity`, `Gate.check` (refresh) |
| GET `/{seg}/{t}/rp-lookup` | read (in the kit) | `lookup_page` `catalogue_routes.py:243` | `ServiceKit.lookup` `kit.py:748` → `Lookups.find` `lookup.py:131` → `Catalogue.lookup` |
| GET `/{seg}/{t}/{p}` | read on tenant | `DocumentApi.listing` `router.py:335` | `AccessRules.hidden_graphs`; `Listings.plan`; `Session.page`; or `Catalogue.page` + `Documents.summaries` (summary, NDJSON) |
| POST `/{seg}/{t}/{p}` | modify on tenant | `DocumentApi.create` `router.py:522` | `Aggregates.create` `aggregates.py:196` → `Iris.mint_aggregate`, `run_write_transformers`, `Documents.parse`/`validate` (pyshacl), `Session.add_graph` |
| GET `/{seg}/{t}/{p}/{id}` | read on aggregate | `DocumentApi.read` `router.py:321` | `Aggregates.read`; `AccessRules.allowed_actions`, `roles` |
| PUT `/{seg}/{t}/{p}/{id}` | modify on aggregate | `DocumentApi.replace` `router.py:548` | `Aggregates.replace` `aggregates.py:230` → `Session.get_graph`, `WriteTransformers`, `Documents.internal_values`, `Session.replace_graph` |
| DELETE `/{seg}/{t}/{p}/{id}` | delete on aggregate | `DocumentApi.remove` `router.py:599` | `Aggregates.remove` → `Session.remove` (referrer check, `InUse`); with `cascade=members`: `Collaboration.delete_cascade` `collaboration.py:292` |
| GET `…/{id}/members` | read on aggregate | `DocumentApi.members` `router.py:359` | `Collaboration.members` `collaboration.py:175`, `Session.heads`, `members_plan`, `Catalogue.page` |
| GET `…/{id}/referrers` | read on aggregate | `DocumentApi.referrers` `router.py:410` | `Collaboration.referrers` `collaboration.py:127`, `Session.root_texts` |
| GET `…/{id}/collections` | read on aggregate | `DocumentApi.collections` `router.py:448` | `Collaboration.collections_of` `collaboration.py:187`, `Session.heads`, `located` |
| POST `…/{id}/transitions` | read (edge roles inside) | `DocumentApi.transition` `router.py:572` | `Collaboration.transition` `collaboration.py:229`, then `Aggregates.read` |
| GET `…/{id}/transitions` | read on aggregate | `DocumentApi.transitions` `router.py:478` | `Collaboration.transitions` `collaboration.py:248` |

Library capabilities no route reaches (cross-package, RISK-5): `Collaboration.comment`, `thread`,
`assign`, `assignments`, `roles_held` (`collaboration.py:197-290`); `ServiceKit.dump_tenant`,
`restore_tenant`, `sweep_tenant`, `remove_with_files`, `aggregates_with`, `require_application`,
`application_session` (`kit.py:614-1001`).

## The two modelling paths (DEC-18)

| | EA-first (`.qea` → LinkML) | LinkML-first (write LinkML, review generated) |
|---|---|---|
| Entry | `rp-uml2linkml` `uml/entrypoints/cli.py:192` | `rp-generate` `cli.py:148` |
| Author's input | a `.qea` package subtree plus a prefixes YAML (`cli.py:141-170`) | LinkML YAML files beside a `[[tool.rp-generate]]` row |
| What it yields | root schema plus one module per package, `<root>.roles.yaml` from role Objects, `workflows/*.workflow.yaml` from Statechart diagrams, a `.uml-report.txt` (`convert.py:196-234`, `write.py:143-201`) | everything in `STEPS` (`steps.py:303-317`) |
| Checks | read-only open with table and column check (`database.py:95-132`); conventions report, `--check` fails on a convention line (`cli.py:183-189`); staged roles and workflows loaded by the library before anything moves (`write.py:71-96`) | lint, hard, boundary, rules, lock (`steps.py:287-291`); workflow and roles files read by the docs step (`config.py:67-81`) and at service start-up |
| Review | the EA diagrams themselves | Mermaid class diagram per module (`mermaid.py:85-116`); AsciiDoc reference with workflow and roles tables (`module.adoc.jinja:72-116`) |
| Lacks | any write back to `.qea` (no insert or update in either package: the grep of F-P1B-013 finds nothing); a drift check between the `.qea` and the LinkML it produced; the converter does not run `rp-generate` | a generator for roles and workflow files (hand-written; only the EA path derives them); diagrams of enums, mixins, workflows (state diagrams) and module imports (`mermaid.py:87`, `module.mmd.jinja`); a way to hand a LinkML change back to an EA author |

The two paths meet at the LinkML files: EA-first ends where LinkML-first begins. Today a team must
choose one master; editing both loses work (F-P1B-013).

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P1B-001 | `ServiceKit` is both the composition root and a façade of about thirty consumer operations (auth helpers, tenant dump/restore/sweep, files, lookup, event receive, assignee release, application data) | `rdf_persistence/api/entrypoints/kit.py:159-1001` (Serena `find_symbol` depth 1: 30 methods, 31 attributes) | high | split the wiring from per-concern façades (tenancy admin, files, events, access) in a follow-up EPIC | medium: MWBv2 calls `kit.*` methods; names would move | open |
| F-P1B-002 | `Documents` holds body parsing, JSON-LD framing and expansion, part IRIs, SHACL validation, rendering in seven formats and summaries in one class | `rdf_persistence/api/services/documents.py` (949 lines, `wc -l`); Serena `get_symbols_overview`: about 60 methods on `Documents` | high | split into parse, validate, render and summary services behind the same façade | low: internal to the API package | open |
| F-P1B-003 | `install_service` takes 23 keyword parameters and `ServiceKit.__init__` repeats 20 of them; the docstring that explains them is about 150 lines | `rdf_persistence/api/entrypoints/service.py:52-200`; `kit.py:170-194` | medium | group the consumer's hooks and ports in one generated settings or wiring model | medium: every consumer's composition root changes | open |
| F-P1B-004 | A generic `PUT` can open up to three tenant sessions and read the aggregate graph up to three times before writing, then reads it again to answer | `rdf_persistence/api/services/aggregates.py:96-102` (`_replace_class`), `137-143` (`_transformed`), `275-279`; `router.py:269-277` (`_version_reader`, when `If-Match` is not one strong tag) | medium | carry one session and one read through the whole request | low: no API change | open |
| F-P1B-005 | Any caller with a valid token can create a tenant: `POST /{tenant_segment}` checks no action, and only a consumer root validator can refuse | `router.py:878-879`, `router.py:913`; `rdf_persistence/tenancy/services/tenancy.py:443-503` (`_run_validators(self._root_validators, None, tenant_root, creator)`) | high (V1 re-graded from medium: a new database and bucket per caller; the owner kept it high, 2026-12-03) | make tenant creation a policy the consumer sets (a global role or a hook), closed by default | low: MWBv2 sets a policy; it may already refuse by validator (unverified) | open |
| F-P1B-006 | Discussions, assignments, files, tenant dump/restore/sweep and application data have no generic route; each consumer writes them | `router.py:1134-1171` (`build_router` adds no such route); Serena `find_referencing_symbols` on `Collaboration.comment` and `Collaboration.assign`: no caller under `rdf_persistence/api/` | medium | decide per capability whether the toolkit serves a generic route | medium: MWBv2 holds these routes today (unverified) | open |
| F-P1B-007 | The service exposes REST and SSE only: no SPARQL, GraphQL or MCP endpoint, no LLM-oriented surface | `router.py:1134-1171` | info | none | none: observation | open |
| F-P1B-008 | The entrypoints reach deep into library services instead of one application-service port: 39 imports from `persistence.services`, 20 from `collaboration.services`, 17 each from `schema.services` and `access.services` | `grep -hoE '^from rdf_persistence\.[a-z_]+\.[a-z_]+' rdf_persistence/api/entrypoints/*.py rdf_persistence/api/services/*.py \| sort \| uniq -c`; e.g. `router.py:97-111` (`members_plan`, `Session`, `Listings`) | medium | route the entrypoints through `api/services` use cases only, and contract it in import-linter | low: internal | open |
| F-P1B-009 | `prefix_routes` imports ten private names of `openapi` and breaks an import cycle with a function-local import of `router.read_model` | `rdf_persistence/api/entrypoints/prefix_routes.py:30-44`, `131-132` | low | move the shared OpenAPI helpers and `read_model` to a public module | none | open |
| F-P1B-010 | Objects are rebuilt per call: `ServiceKit.lookups` builds a new `Lookups` per request, and `_written_class` recomputes `stored_file_class` per batch operation | `kit.py:743-746`; `router.py:767-769` | low | build them once in the kit | none | open |
| F-P1B-011 | Two route gates are weaker than the operation: the move route asks `read` (the edge's roles are checked in the library) and the transaction route asks `read` on the tenant (each operation is checked in `_plan`) | `router.py:954-962`; `router.py:930-936`, `router.py:734`, `router.py:746` | low | document the real check in the OpenAPI operation, and test that no path skips the inner check (M1 to confirm in `Collaboration.transition`) | none | open |
| F-P1B-012 | Reads negotiate seven representations; writes take JSON and JSON-LD only, so a Turtle read cannot be written back as Turtle | `rdf_persistence/core/domain/media.py:15`; `router.py:517-520` | info | none | none | open |
| F-P1B-013 | The EA-first path is one-way: the `.qea` is opened read-only and no code writes to it, so a LinkML edit is lost at the next conversion or the model and the schema drift | `rdf_persistence_generation/uml/adapters/qea/database.py:95-114` (`immutable=1` or `mode=ro`, `query_only=ON`); `grep -rniE "insert into\|update t_\|linkml2uml\|to_qea\|write_qea" rdf_persistence_generation rdf_persistence --include=*.py`: no match | high | owner decision: which artefact is the master per project; at least add a drift check (LinkML against a fresh conversion) | medium: depends on whether MWBv2 authors in EA (unverified) | open |
| F-P1B-014 | LinkML-first review diagrams cover classes only: one Mermaid class diagram per module, with no enum, no mixin, no workflow state diagram and no module import diagram; workflows appear as AsciiDoc tables | `rdf_persistence_generation/extensions/mermaid.py:85-97` (only `schema.classes`, mixins skipped); `templates/mermaid/module.mmd.jinja:1-17`; `templates/asciidoc/module.adoc.jinja:72-81` | medium | add enum boxes, a `stateDiagram` per workflow and a module import diagram | none | open |
| F-P1B-015 | On the LinkML-first path the roles file and the workflow files are hand-written; only the EA converter derives them, and `rp-generate` only reads them (docs step, start-up) | `uml/services/convert.py:225-233`; `rdf_persistence_generation/config.py:67-81`; Serena: `tests/generator/unit/test_ext_asciidoc.py` `test_t9_an_invalid_workflow_file_fails_the_step_naming_it_and_stages_nothing` | medium | decide whether roles and workflows belong in the LinkML model (annotations) so one path generates them | low | open |
| F-P1B-016 | The generator models its own data in LinkML: configuration, problems, UML records, lock, manifest and template models | `rdf_persistence_generation/model/rp_generation.yaml` (3,001 lines; `grep -cE '^  [A-Z][A-Za-z]+:$'`: 79 classes and enums) | info | none | none | open |
| F-P1B-017 | The generator depends on library internals for schema meaning: 28 imports of `schema_structure` (a 901-line module), listing internals in the hard check, and the API's `Documents` in the conformance test kit | `grep -rhoE 'from rdf_persistence\.[a-z_.]+ import' rdf_persistence_generation`; `checks/hard.py:31-32`; `testkit/conformance.py:29-32`; `wc -l rdf_persistence/schema/services/schema_structure.py` | medium | give the generator a narrow, documented schema-interpretation API and keep the test kit off `api` | low | open |
| F-P1B-018 | The lint step patches LinkML's `Linter` at run time with `unittest.mock.patch` to make it use the metamodel import map | `rdf_persistence_generation/steps.py:91-99` | low | upstream a `SchemaView` argument to LinkML's `Linter`, then drop the patch | none | open |
| F-P1B-019 | Generation is all-or-nothing per run: staging folder, move on success, manifest with hashes, a stale file deleted only if unchanged since generated | `rdf_persistence_generation/pipeline.py:163-205`, `245-285` | info | none | none | open |
| F-P1B-020 | The client output is TypeScript types only: no HTTP client, no generated fetch functions, no React hooks | `rdf_persistence_generation/templates/typescript/module.ts.jinja:1-27`; `extensions/typescript.py` (Serena overview: no client symbol) | medium | decide whether a typed client (from the OpenAPI document) is in scope (area 15) | medium: MWBv2's front end writes its own client (unverified) | open |
| F-P1B-021 | The package description does not say what the package is: "Serialisation and triple store persistence (incl. transactions)", with no generator or service kit | `pyproject.toml:14` | low | rewrite the description | none | open |
| F-P1B-022 | A failed assignee release after a grant change is logged and left: the grants change, the principal who lost `read` stays assignee until the next grant change | `rdf_persistence/api/entrypoints/kit.py:876-893` | medium | retry the release (a queued job), or report it to the caller | low | open |
| F-P1B-023 | The event stream re-reads the caller's access only after `access_ttl_seconds`; a revoked grant keeps the stream open until then | `rdf_persistence/api/entrypoints/sse.py:89-108`; Serena: `tests/unit/api/test_events_route.py` `test_a_grant_removed_while_following_ends_the_stream_at_the_next_event` | info | none | none | open |
| F-P1B-024 | Every write runs pyshacl on the body in a worker thread; thread safety rests on a warm-up of rdflib's parser per shapes digest | `rdf_persistence/api/services/documents.py:705-713`; `rdf_persistence/api/services/shacl.py:1-19`, `98-118`; cost per write unverified | medium | measure write latency against body size (P0 baseline) before deciding | none | open |
| F-P1B-025 | The routes are fixed at start-up from the schema; a schema change needs a restart | `router.py:3-4`; `service.py:239` | info | none | none | open |
| F-P1B-026 | A tenant created over HTTP is always on the default store; another store needs consumer code (`kit.tenancy.create(..., store=name)`) | `service.py:136-140`; `router.py:658-660` (no store argument) | low | accept a store name in `TenantCreate`, checked against the wired stores | none | open |
| F-P1B-027 | The API layer is 7,227 lines of hand-written Python, four modules of them over 900 lines | `git ls-files 'rdf_persistence/api/*.py' \| grep -v /generated/ \| xargs wc -l`: 7,227 total; `router.py` 1,172, `kit.py` 1,002, `openapi.py` 980, `documents.py` 949 | info | input to P7 (maintainability) | none | open |
