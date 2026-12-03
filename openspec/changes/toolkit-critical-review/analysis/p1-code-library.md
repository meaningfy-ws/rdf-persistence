# P1A: the library core and its testkit, read blind

Pass P1, member M1, task 2.1. Pinned commit `1431881bb`; paths are relative to the repository root and
line numbers are those of the worktree, whose code equals the pin.

## Summary

**What the pass asked.** What can the code of `rdf_persistence/` (without `api/`) do, and what
requirements does it imply? Read as if no specification existed (DEC-3).

**What the library is, from the code alone.** An async toolkit that stores *aggregates* (a root and
its owned parts, one named graph each) of a LinkML-described model in a SPARQL 1.1 store, one
database per tenant. Every write is one guarded SPARQL update request, all or nothing, confirmed by an
`ASK` for a fresh version token (optimistic concurrency). Around that core sit: unique keys across
aggregates, dependent aggregates with cascading delete, refusal of a delete while referenced, a
provenance (PROV-O) activity per commit that doubles as an outbox, a relay to an event bus (Redis)
and an in-process live hub, a message bus for commands, role-and-prohibition access rules (ODRL
classes), JWT verification over JWKS, a Zitadel identity adapter, tenants with access records,
multi-store routing, dump and restore, start-up sweeps, versioned SPARQL migrations, an IRI policy
with templates, comments (W3C Web Annotation), workflows with transitions and assignees, reference
collections, a prefix registry, and a testkit of fakes, conformance suites and container fixtures.

**Top five findings by severity.**

1. F-P1A-001 (high): `persistence/services/session.py` is 2,235 lines; `Session` and `Transaction`
   together hold reads, writes, guards, the outbox, loaded graphs, file keys and key reports.
2. F-P1A-002 (high): `open_session` takes 16 options whose defaults switch the invariants off
   (no unique keys, no write guards, no refusal of referenced deletes, no dependence); only the
   service kit in `api` wires them all, so the library has no safe composition root of its own.
3. F-P1A-003 (high): `Session`, `Transaction` and `UnitOfWork` check no access by design; the access
   check lives in `Collaboration` and in `api`; a message-bus handler is handed the session with its
   full reach.
4. F-P1A-005 (medium): generator-only schema functions (`write_set`, `generation_view`,
   `generated_schemas`, …) live in the library's `schema_structure.py` (901 lines).
5. F-P1A-006 (medium): the shipped `testkit` carries about 1,600 lines of this repository's own
   test-run tooling (run queue, test selection, stack reaper) beside the consumer test helpers.

**Unexpected.**

- SHACL validation is not in the library core: the only SHACL module is
  `rdf_persistence/api/services/shacl.py`, although `core/domain/sparql_parsing.py:12-13` speaks of
  `services.shacl` (F-P1A-008).
- Property-level read access is a stub: `AccessRules.readable_slots` always answers `None`
  (F-P1A-004).
- The `testkit` imports `api` (`testkit/access.py:10`, `testkit/streams.py:20`) and the package root
  re-exports `api` names, so the "library" public face cannot be installed or read apart from the API
  (F-P1A-007).
- Several docstrings declare their own shortcuts (in-memory tenant dump, owned-part subclasses read as
  the parent, unsigned cursors, a class leak through collection writes); they are listed as findings.
- No LLM, MCP or GraphQL code exists in the library core (`git grep`, F-P1A-027).

**Limits of the pass.**

- Accepted leaks (stated in the brief): the auto-loaded `AGENTS.md` and `CLAUDE.md`, which describe
  the project; docstrings citing `PD-`, `D-`, `DEC-`, `RISK-` and change names (for example
  `tenant-dump-restore`, `catalogue-port`). Capability names below come from the code; a docstring's
  change name is not used as a capability name.
- `openspec/changes/toolkit-critical-review/analysis/README.md` was read for the formats, as the lead
  allowed. No other path under `openspec/` or `docs/`, no `README*`, no `CHANGELOG*` and no test file
  was opened.
- Test names come only from Serena `find_referencing_symbols` results. Those results carry two or
  three lines around each reference, so short fragments of test code were seen (for example in
  `tests/unit/access/test_access_rules.py` and `tests/unit/tenancy/test_grant_report.py`). No finding
  rests on them; they are named, not read.
- The GitNexus index of the worktree was still being built during the whole pass (`.gitnexus/` held
  only a staging file), so no execution flow comes from GitNexus: every capability cites a symbol and
  a test found by Serena. A PreToolUse hook injected GitNexus hits from another index; they were not
  used.
- `rdf_persistence/api/` (M2's) was not read; where the library's behaviour depends on it, the finding
  says so from the library side only.

## Capabilities by feature area (D-8)

Each line: the capability, the symbol (`path:line`), and a test that exercises it (Serena reference).
Abbreviations: `P` = `rdf_persistence/`, `T` = `tests/`.

### 1. Modelling (LinkML-first; no EA input in the library)

- A metamodel of 11 LinkML modules (`P/model/rp_*.yaml`, `rp.yaml` version `"3"`) gives the base
  classes a consumer's schema imports: `AggregateRoot`, `Principal` (`prov:Agent`), `RegistryEntry`,
  `CommitMarker`, `AggregateKey`, `DependenceLink` (`rp_core.yaml:44-150`); `Activity`,
  `Generation`, `Invalidation` (`prov:` classes, `rp_provenance.yaml:33-79`); `Policy`, `Rule`,
  `Grant`, `Prohibition` (ODRL classes, `rp_access.yaml:24-79`); `Comment` (`oa:Annotation`,
  `rp_discussion.yaml:67`); `ReferenceCollection` (`dctypes:Collection`); `Workflow`, `Transition`,
  `Assignment`; `StoredFile`; `TenantAccess`; `PrefixDeclaration`.
- Schema annotations steer storage and behaviour: `owned`, `internal`, `bookkeeping`, `graph`,
  `database`, `rp_path`, `rp_iri_type`, `rp_writes`, `rp_on_referenced_delete`, `rp_dependent_on`,
  `rp_derived`, `rp_unique_scope`, `rp_summary`, `rp_lookup`, `workflow` (`P/model/rp_core.yaml`
  enum `RpAnnotation`; read by `P/schema/services/schema_structure.py:77-887`). Test:
  `T/unit/schema/test_schema_structure.py`.
- Open a consumer schema whose `rdf_persistence/model/<module>` imports resolve inside the installed
  package, and share one view per file content: `load_schema` (`P/schema/services/schema.py:89`),
  `service_view` (`:120`), `clear_service_views` (`:171`). Test: `T/unit/schema/test_service_view.py`.
- Map generated pydantic objects to and from an aggregate's triples, owned parts nested, enum values
  as their meaning IRIs, tracking slots kept off the object: `Mapper.to_graph`
  (`P/persistence/services/mapper.py:189`), `from_graph` (`:283`), `value_to_graph` (`:225`),
  `value_from_graph` (`:300`), `new_part` (`:120`). Tests: `T/unit/persistence/test_mapper.py`,
  `T/unit/persistence/test_mapper_values.py`, `T/unit/persistence/test_mapper_lang_string.py`.
- Language-tagged strings with a checked tag: `LangString` (`P/core/domain/lang_string.py`). Test:
  `T/unit/core/test_lang_string.py`.
- Every model class derives from one strict base with copy-on-change: `RpModel.replaced`
  (`P/core/domain/base.py:56`).
- The predicates and enum meanings the library writes are read from the metamodel, not restated:
  `vocabulary.predicate` (`P/schema/services/vocabulary.py:47`), `meanings` (`:75`).

### 2. CRUD and queries

- Read one aggregate as triples with its version: `Session.get_graph`
  (`P/persistence/services/session.py:803`); as an object: `UnitOfWork.get` (`mapper.py:472`).
  Tests: `T/unit/persistence/test_session.py`, `T/integration/store/test_mapper.py`.
- Create, replace (with `if_version`) and remove aggregates: `Session.add_graph` (`session.py:1203`),
  `replace_graph` (`:1225`), `remove` (`:1341`); object level: `UnitOfWork.add` / `remove` / `commit`
  (`mapper.py:489`, `:501`, `:546`). Test: `T/integration/store/test_session.py`.
- List the aggregates of a class from a query string: equality and contains (`name~`) filters typed
  by the slot's range, `absent`, sort by IRI or one slot, limit and offset, total count, a class and
  its subclasses: `list_request` (`P/persistence/services/listing.py:130`), `Listings.plan` (`:516`),
  `listing_query` (`:589`). Test: `T/unit/persistence/test_listing_query.py`.
- A `Catalogue` port for every many-aggregate read, with projections `body`, `summary`, `iri`,
  `graph`, keyset pages and a walk over all matches: `Catalogue` (`P/persistence/services/catalogue.py:61-79`),
  `SparqlCatalogue.page` / `walk` (`P/persistence/services/sparql_catalogue.py:107`, `:126`). Tests:
  `T/feature/test_catalogue_stream.py`, `T/unit/persistence/test_cursor_walk_attack.py`.
- Resume a summary listing with an opaque cursor bound to the listing that gave it:
  `next_cursor` / `position_after` (`P/persistence/services/cursor.py:137`, `:142`). Test:
  `T/unit/persistence/test_cursor.py`.
- Find aggregates of a class by slot equality (ignores access): `Session.find` (`session.py:1140`),
  `find_graphs` (`:1173`). Test: `T/unit/access/test_session_find.py`.
- Reverse references: who refers to an IRI: `Session.referrer_rows` (`session.py:830`). Test:
  `T/unit/persistence/test_session_referenced_removal.py`.
- Heads (IRI, types, version) and root values of many aggregates in one query: `Session.heads`
  (`:900`), `root_values` (`:849`), `root_texts` (`:871`).
- Load an RDF file (Turtle, JSON-LD, …) as an extra named graph of an aggregate, owned at the next
  commit: `Session.load_graph` (`session.py:1252`), `loaded_graphs` (`:1299`), `parse_graph`
  (`P/persistence/services/loading.py:61`). Test: `T/unit/persistence/test_loading.py`.
- One JSON-LD path that refuses remote contexts, named graphs and relative IRIs: `triples_of`
  (`P/persistence/services/jsonld.py:159`). Tests: `T/unit/persistence/test_jsonld.py`,
  `T/unit/persistence/test_jsonld_adversarial.py`.
- All SPARQL text built through one escaping renderer: `term` / `fill` (`P/core/domain/sparql.py:83`,
  `:103`).
- Store port with any SPARQL 1.1 Protocol server, Fuseki as the one adapter: `Store`
  (`P/persistence/services/store.py:24-67`), `SparqlProtocolStore` (`P/persistence/adapters/sparql_protocol.py:134-154`),
  `FusekiStore` (`P/persistence/adapters/fuseki.py:48-84`). Test:
  `T/integration/store/test_store_conformance.py`.

### 3. Transactions and concurrency

- Several aggregate writes in one update request, all or nothing, confirmed by an `ASK` for the new
  version: `Session.transaction` (`session.py:1363`), `Transaction.commit` (`:1793`). Test:
  `T/integration/store/test_transaction.py`.
- Optimistic concurrency: a write names the version it read; a stale one is a `Conflict` naming the
  roots: `Transaction.replace_graph` (`:1633`), `changed_text` (`:2136`). Test:
  `T/unit/persistence/test_session.py`.
- A cap on the roots one commit may hold (`CommitTooLarge`): `Session.max_roots` (`:687`),
  `UnitOfWork.max_roots` (`mapper.py:174`).
- Unique keys across the aggregates of a tenant, checked in the same request as the write
  (`KeyConflict`), and a read-only report of existing duplicates: `claims_of` / `guard`
  (`P/persistence/services/unique_keys.py:75`, `:137`), `Session.key_duplicates` (`session.py:1323`).
  Tests: `T/unit/persistence/test_session_unique_keys.py`, `T/integration/store/test_unique_keys.py`.
- Dependent aggregates: a part points to its whole; writing a part needs the whole; removing a whole
  cascades to its parts in the same request; late parts are refused: `Cascade`
  (`P/persistence/services/cascade.py:84-276`), `discovery_query` / `no_late_part_guard`
  (`P/persistence/services/dependence.py:121`, `:191`). Tests: `T/unit/persistence/test_cascade.py`,
  `T/unit/persistence/test_session_dependent_cascade.py`.
- Refuse the removal of a root of a refusing class while another aggregate refers to it (`InUse`,
  readable referrers named, others counted): `referrer_guards`
  (`P/persistence/services/referrers.py:107`), `ReferencedRemovals.in_use`
  (`P/collaboration/services/referenced_removals.py:31`). Test:
  `T/integration/store/test_referenced_removal.py`.
- Concurrent-write fault injection in the fake store: `FakeStore.hold` / `after_read` / `on`
  (`P/testkit/fakes.py:257`, `:305`, `:81`).

### 4. Validation

- Pydantic validation of every generated model (strict base `RpModel`, `P/core/domain/base.py`).
- Consumer rules on write and delete, per class and its descendants, with a reader that sees only
  what the writer may read: `aggregate_rules` / `delete_rules`
  (`P/collaboration/services/aggregate_validators.py:185`, `:200`), `AggregateReader.find` (`:68`),
  `any_hidden_referrer` (`P/collaboration/services/hidden_referrers.py:16`). Tests:
  `T/unit/collaboration/test_aggregate_validators.py`, `T/feature/test_consumer_write_rules.py`.
- Write transformers that fill derived slots before a write: `run_write_transformers`
  (`aggregate_validators.py:588`), `derived_slots` (`P/schema/services/schema_structure.py:756`).
- Write guards: collection members must exist, be minted for the tenant and be of the member class;
  workflow state may only change through a transition: `WriteGuards.prepare`
  (`P/collaboration/services/write_guards.py:110`), `Workflows.keep_state`
  (`P/collaboration/services/workflows.py:234`). Test: `T/unit/collaboration/test_write_guards.py`.
- Internal slots refused from clients; presence alternatives and unique keys read from the schema:
  `refuse_internal` (`schema_structure.py:260`), `presence_alternatives` (`:617`).
- Validated YAML configuration with duplicate-key refusal: `read_mapping`
  (`P/core/services/yaml_files.py:62`), `load_workflow` (`workflows.py:41`),
  `load_role_definitions` (`P/access/services/access.py:74`), `load_migration`
  (`P/migrations/services/migrations.py:88`).
- No SHACL validation in the library core (F-P1A-008).

### 5. Identity and tenancy

- IRI policy with templates for tenants, aggregates, parts, loaded graphs, activities, principals,
  access records, and database/bucket names; checked at start and fixed once data exists:
  `Iris` (`P/iris/services/iris.py:552-756`), `check_iri_policy` (`:62`), `guard_iri_policy`
  (`P/tenancy/services/iri_policy_guard.py:35`). Tests: `T/unit/iris/test_iris.py`,
  `T/unit/tenancy/test_iri_policy_guard.py`.
- Fixed IRI layout (aggregate graph, skolem IRIs, stamps graph, toolkit principal):
  `graph_iri` and siblings (`P/iris/domain/layout.py:54-115`).
- Tenants: create (access record written last), rename, delete (mark `deleting`, drop database and
  bucket, remove record), list, page the tenants a caller may read: `Tenancy.create` / `rename` /
  `delete` / `visible_tenants` (`P/tenancy/services/tenancy.py:443`, `:757`, `:920`, `:878`).
  Test: `T/unit/tenancy/test_tenancy.py`.
- One database and one bucket per tenant, on one of several wired stores named by the access record:
  `Tenancy.store_of` (`tenancy.py:393`), `store_name_in` (`:106`). Test:
  `T/unit/tenancy/test_tenancy_stores.py`.
- An application database for data that belongs to no tenant: `Tenancy.application_session`
  (`tenancy.py:274`), `application_iri` (`:296`). Test: `T/unit/tenancy/test_application_session.py`.
- Dump a tenant to one gzipped tar (manifest, N-Quads, blobs, end marker) and restore it as a new
  tenant, migrating across schema versions: `dump` / `restore`
  (`P/tenancy/services/tenant_dump.py:69`, `:202`), `Tenancy.restore` (`tenancy.py:562`), `rewrite`
  (`P/tenancy/services/tenant_move.py:22`). Tests: `T/unit/tenancy/test_tenant_dump.py`,
  `T/unit/tenancy/test_restore_across_versions.py`.
- Verify JWT access tokens over OIDC discovery and JWKS, mint the principal IRI:
  `JwksTokenVerifier.verify` (`P/access/adapters/jwks.py:127`). Test: `T/unit/access/test_jwks.py`.
- Administer identity-provider accounts (find by email, list, disable, enable, global roles), Zitadel
  adapter and a null adapter: `Identity` (`P/access/services/identity.py:17-52`), `ZitadelIdentity`
  (`P/access/adapters/zitadel.py:188-250`), `NoIdentity` (`identity.py:70-90`). Tests:
  `T/unit/access/test_zitadel.py`, `T/integration/identity/test_zitadel.py`.

### 6. Access control

- Role definitions from a YAML file, grants and prohibitions per tenant or per aggregate, global
  roles from the token; the check answers 404 or 403 in a fixed order: `AccessRules.require` /
  `may` / `roles` / `allowed_actions` (`P/access/services/access.py:252`, `:290`, `:300`, `:333`).
  Test: `T/unit/access/test_access_rules.py`.
- Load one caller's access to a tenant in one query: `load_caller_access` (`access.py:130`). Test:
  `T/unit/access/test_access_loading.py`.
- Hide the aggregates a read prohibition covers from listings before paging: `hidden_graphs`
  (`access.py:350`). Test: `T/unit/access/test_access_hidden.py`.
- Application-wide actions by global role: `require_application` (`access.py:276`).
- Grant sets checked before they are stored; undefined roles and unadministered tenants reported at
  start-up: `validate_grants` (`access.py:196`), `Tenancy.set_grants` (`tenancy.py:830`),
  `report_grants` (`P/tenancy/services/grant_report.py:22`). Tests:
  `T/unit/tenancy/test_set_grants_roles.py`, `T/unit/tenancy/test_grant_report.py`.
- Property-level read access: a seam only (F-P1A-004).

### 7. Discussions and annotations

- Comments and replies on any aggregate, stored as `oa:Annotation` aggregates written by the toolkit,
  with an audience of roles; a thread shows a caller what its roles allow; comments go with the
  aggregate they target: `Collaboration.comment` / `thread`
  (`P/collaboration/services/collaboration.py:197`, `:222`), `visible`
  (`P/collaboration/services/discussion.py:84`), `dependent_records` (`discussion.py:51`). Test:
  `T/unit/collaboration/test_collaboration_discussion.py`.
- Referrers a caller may read, named by class and slot, with their served address:
  `Collaboration.referrers` (`collaboration.py:127`), `readable_referrers` (`:158`). Test:
  `T/unit/collaboration/test_collaboration_readable_referrers.py`.
- Reference collections (by list or by rule), members a caller may read with a hidden count, the
  collections holding a resource, and a cascading delete: `Collaboration.members` /
  `collections_of` / `delete_cascade` (`collaboration.py:175`, `:187`, `:292`). Tests:
  `T/unit/collaboration/test_collaboration_collections.py`,
  `T/unit/collaboration/test_collaboration_cascade.py`.
- A per-tenant prefix registry (one prefix per tenant by unique key), with an access-checked face:
  `PrefixDeclarations.declare` (`P/collaboration/services/prefixes.py:109`), `PrefixRegistry`
  (`:218-245`). Tests: `T/feature/test_prefix_registry.py`,
  `T/unit/collaboration/test_prefix_registry_access.py`.

### 8. Workflow and state

- Workflows as validated YAML files, bound to schema classes by annotation and checked against roles
  and schema at start-up: `Workflows.from_files` (`workflows.py:215`), `require_consistent` (`:195`).
  Test: `T/unit/collaboration/test_workflows.py`.
- Transitions along a workflow edge, allowed by the edge's roles, written with an optional comment in
  one transaction, and the history of moves: `Collaboration.transition` / `transitions`
  (`collaboration.py:229`, `:248`), `Transitions.transition`
  (`P/collaboration/services/transitions.py:73`). Test:
  `T/unit/collaboration/test_collaboration_workflow_adversarial.py`.
- Assignees: replace the set, self-release, take work by edge role, history, and release assignees who
  can no longer read: `Collaboration.assign` / `assignments` (`collaboration.py:255`, `:272`),
  `Assignments.release_unreadable` (`P/collaboration/services/assignments.py:170`). Tests:
  `T/unit/collaboration/test_collaboration_assignees.py`,
  `T/unit/collaboration/test_assignee_release_service.py`.

### 9. Events and change feeds

- Each commit stores one PROV activity (types, times, principals, one generation or invalidation per
  entity version) that is also the outbox entry: `completed` / `activity_triples`
  (`P/provenance/services/provenance.py:139`, `:210`), `Session.pending_activities` (`session.py:1001`).
  Test: `T/unit/tenancy/test_session_activity.py`.
- A relay publishes every pending activity at least once, in store order per database, to the event
  bus and the live hub: `Relay.run_once` (`P/events/services/relay.py:126`), `chain_order` (`:38`),
  `Session.mark_relayed` (`session.py:1071`). Test: `T/unit/events/test_relay.py`.
- Event bus port with a Redis Streams adapter (consumer group per deployment, redelivery of failed
  receives): `EventBus` (`P/events/services/events.py:19-27`), `RedisEventBus`
  (`P/events/adapters/redis_events.py:68-117`). Test: `T/integration/adapters/test_redis_events.py`.
- A live per-tenant stream: history since an event id, then buffered and live activities, each cut to
  what the follower may read, the access re-read after a TTL: `event_stream`
  (`P/events/services/event_stream.py:43`), `EventHub` (`P/events/services/event_hub.py:37-56`),
  `visible_part` (`P/provenance/services/visible_part.py:20`). Tests:
  `T/unit/events/test_event_stream.py`, `T/unit/events/test_event_hub.py`,
  `T/unit/provenance/test_visible_part.py`.
- An in-process message bus: commands (an `Activity` subclass) to one handler, completed activities to
  observers of the class and its ancestors, commands queued by handlers run after: `MessageBus.handle`
  / `publish` (`P/messaging/services/messagebus.py:132`, `:192`), `command` (`:91`), `bootstrap`
  (`:299`). Test: `T/unit/messaging/test_messagebus.py`.

### 10. Provenance and tracing

- The activities of one kind about an aggregate, oldest first: `activities_about`
  (`P/collaboration/services/aggregate_activities.py:20`), decoded to their most specific class:
  `decode_activity` (`P/persistence/services/decoding.py:15`).
- Commit markers and tracking statements (created, modified, by whom) written about each graph:
  `payload_triples` (`session.py:367`), `commit_marker_triples` (`:398`).
- OpenTelemetry spans and structured log context for commits, store calls, relay rounds, sweeps and
  migrations: `traced` / `log_extra` (`P/core/services/telemetry.py:46`, `:32`), the tracing store
  wrapper (`P/persistence/services/store.py:139-167`). Tests: `T/unit/core/test_telemetry.py`,
  `T/unit/persistence/test_session_spans.py`.

### 11. Files

- A file-store port (buckets per tenant, blobs byte for byte, listing with modified time) and an S3
  adapter (Garage or S3, path style, worker threads): `FileStore` (`P/files/services/files.py:15-49`),
  `S3FileStore` (`P/files/adapters/s3.py:116-183`), one key rule `checked_blob_key`
  (`P/files/domain/blob_keys.py:7`). Tests: `T/unit/files/test_s3_file_store.py`,
  `T/integration/files/test_s3.py`.
- Stored-file aggregates (`StoredFile`, `rp:fileKey`) and the check of which keys a graph still
  names: `Session.named_file_keys` (`session.py:1312`), `stored_file_class`
  (`schema_structure.py:281`).
- Sweep of a live tenant: loaded graphs no commit owns and blobs no graph names, dry run by default:
  `sweep_tenant` (`P/tenancy/services/tenant_sweep.py:63`). Test: `T/unit/tenancy/test_tenant_sweep.py`.

### 12. Search

- Ranked lookup by text over IRIs, label slots and marked lookup slots (exact IRI, equals, starts
  with, contains; `LCASE`), limited to the classes in scope: `lookup_query`
  (`P/persistence/services/lookup_query.py:72`), `SparqlCatalogue.lookup` (`sparql_catalogue.py:120`).
  Test: `T/feature/test_catalogue_lookup.py`.
- Contains filters in listings (`name~`, case-insensitive): `contains_patterns`
  (`P/core/domain/sparql.py:199`).
- No index, no full-text engine (F-P1A-019).

### 13. API surfaces (REST, MCP, SPARQL, GraphQL)

- No HTTP surface in the library core; it lives in `api` (M2). The library's own surface is the
  Python API: the package root re-exports the domain eagerly and services lazily (`P/__init__.py:337`).
- Query-string parsing for listings sits in the library: `http_list_request`
  (`P/persistence/services/list_parameters.py:107`).

### 14. LLM exposure

- None in the library core (F-P1A-027).

### 15. Client types and SDK (TypeScript, React)

- None in the library core; generated client types are the generator's (M2).

### 16. Operations (migrations, observability, deploy)

- Versioned migrations: reviewed YAML files of SPARQL group patterns, chained by version, each sent as
  one request guarded by the database's stamp: `load_chain` / `migration_request` / `stamps`
  (`P/migrations/services/migrations.py:130`, `:267`, `:515`). Test:
  `T/unit/migrations/test_migration_files.py`.
- A start-up migration runner per database (system, application, every tenant), a failed tenant set
  aside (`TenantBehind`), and in-memory migration of a dump: `migrate_shared` / `migrate_tenants` /
  `migrate_dataset` (`P/tenancy/services/migration_runner.py:76`, `:117`, `:162`). Test:
  `T/unit/tenancy/test_migration_runner.py`.
- A start-up sweep that finishes interrupted deletes and drops orphan databases and buckets, never
  when records are missing: `sweep` (`P/tenancy/services/sweep.py:33`). Test:
  `T/unit/tenancy/test_sweep.py`.
- Telemetry (area 10). An explicit HTTP client with timeouts and no retry
  (`P/core/adapters/_http.py:1-4`).

### 17. Developer experience (testkit)

- In-memory fakes of every port (store, file store, identity, event bus, aggregate reader) and a fake
  session: `FakeStore` (`P/testkit/fakes.py:293-399`), `fake_session` (`:533`). Test:
  `T/unit/testkit/test_fake_store.py`.
- Conformance suites run against the fake and the real adapter: `store_conformance.run_case`
  (`P/testkit/store_conformance.py:284`), `file_store_conformance` (`:132`), `identity_conformance`
  (`:98`), `event_bus_conformance` (`:111`), `reader_conformance`. Tests:
  `T/integration/store/test_store_conformance.py`, `T/unit/testkit/test_reader_conformance.py`.
- Container fixtures (Fuseki, a second Fuseki, Garage, Zitadel, Redis) by pytest marker
  (`P/testkit/containers/fixtures.py:154-267`), an in-memory JWT signer with JWKS
  (`P/testkit/tokens.py:165`), Zitadel provisioning (`P/testkit/zitadel.py:195-215`), an SSE reader
  (`P/testkit/streams.py:168`), a recording observer (`P/testkit/messages.py:20`).
- Guards a consumer runs in its own tests: no hand-written models (`assert_models_generated`,
  `P/testkit/guards.py:60`), public imports only (`assert_public_imports`,
  `P/testkit/public_imports.py:90`), model shapes against the schema (`model_shape_diff`,
  `P/testkit/model_shape.py:15`; `class_shapes`, `P/testkit/shape_snapshot.py:17`), graph
  isomorphism (`P/testkit/graphs.py:11`). Test: `T/unit/testkit/test_guards.py`.
- Test-run tooling: machine-wide run queue (`P/testkit/run_queue.py:328`), changed-test selection
  (`P/testkit/changed_tests.py:327`), selection-data cache (`P/testkit/selection_data.py:385`),
  compose-stack reaper (`P/testkit/reaper.py:116`), wide-run stop (`P/testkit/wide_run.py:60`),
  memory release between tests (`P/testkit/memory.py:87`). Tests: `T/unit/testkit/test_run_queue.py`,
  `T/unit/testkit/test_changed_tests.py`.

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P1A-001 | `session.py` holds at least six concerns in two classes: reads, writes and guards, the outbox of the relay, loaded graphs, file keys and the key-duplicate report | `rdf_persistence/persistence/services/session.py:615-1397` (`Session`), `:1400-2130` (`Transaction`, 45 methods); outbox methods `:1001-1121`; file `wc -l`: 2,235 lines (Serena `get_symbols_overview`) | high | split by concern (reads, write request, outbox, loaded graphs) behind the same `Session` face in a follow-up EPIC | low: the public methods can stay where they are | open |
| F-P1A-002 | `open_session` defaults switch the invariants off: no unique keys, no write guards, no refusal of referenced removals, no dependence; only `Tenancy._session` passes keys, and dependence and removals must be handed to `Tenancy` by its caller (the `api` kit) | `rdf_persistence/persistence/services/session.py:2175-2215`; `rdf_persistence/tenancy/services/tenancy.py:132-201`, `:203-235` | high | give the library a schema-driven session factory that wires every invariant by default, opt-out by name | medium: MWBv2 code that opens sessions directly would change its call | open |
| F-P1A-003 | `Session`, `Transaction` and `UnitOfWork` check no access; the check lives in `Collaboration` and `api`; a message-bus handler receives the session with its full reach | `rdf_persistence/collaboration/services/collaboration.py:3-4`, `:108-113`; `rdf_persistence/messaging/services/messagebus.py:3-5`; Serena reference `tests/unit/access/test_session_find.py` `test_find_returns_an_aggregate_the_principal_may_not_read` | high | name the full-reach paths explicitly (a system session) and give handlers an access-checked face by default | medium: handlers that write through `work.session` would move to the checked face | open |
| F-P1A-004 | Property-level read access is a seam that always answers "every slot" | `rdf_persistence/access/services/access.py:363-373` (`readable_slots` returns `None`) | medium | plan fine-grained access as its own capability or remove the seam | none | open |
| F-P1A-005 | Generator-only schema functions live in the library's `schema_structure.py`: `write_set`, `generation_view`, `apply_defaults`, `generated_schemas`, `python_package_of`, `is_toolkit_schema` | `rdf_persistence/schema/services/schema_structure.py:329-372`, `:548-568`, `:795`; Serena `find_referencing_symbols`: `generated_schemas` used only by `rdf_persistence_generation/steps.py`, `checks/python_package.py`, `extensions/pydantic_split.py` | medium | move the generation-only helpers to `rdf_persistence_generation` or a shared schema package | none | open |
| F-P1A-006 | The shipped `testkit` holds this repository's test-run tooling (run queue, test selection, selection-data cache, stack reaper, wide-run stop, memory release), about 1,600 lines unrelated to persistence | `rdf_persistence/testkit/run_queue.py` (425 lines), `selection_data.py` (409), `changed_tests.py` (402), `reaper.py` (136), `wide_run.py` (82), `memory.py` + `memory_plugin.py` (149); `wc -l` | medium | ship the test-run tooling as its own package or dev dependency | low: MWBv2 may use the queue and selection; it would change an import | refuted (V1, stage A: the tooling is a documented consumer feature, module docstrings and `docs/modules/ROOT/pages/user-manual/test.adoc:376,465`; whether it belongs in the wheel stays a P7/P8 question) |
| F-P1A-007 | The library's public face cannot be separated from `api`: the package root lazily exports `ServiceKit`, `install_service`, `remove_with_files`, `settings_from_env`, and the testkit imports `api` | `rdf_persistence/__init__.py:143-165`, `:290-316`; `rdf_persistence/testkit/access.py:10`; `rdf_persistence/testkit/streams.py:20` | medium | separate a library facade from the service-kit facade | low: imports from the root keep working if both facades re-export | open |
| F-P1A-008 | The library core validates with pydantic and consumer rules only; SHACL validation exists only under `api`, and a core docstring points to a `services.shacl` that is not in the core | `git ls-files rdf_persistence \| grep -i shacl` → `rdf_persistence/api/services/shacl.py` only; `rdf_persistence/core/domain/sparql_parsing.py:12-13` | medium | decide whether shape validation is a library capability; fix the docstring path | none | open |
| F-P1A-009 | Three rule registries repeat one structure (`select`, `reader`, `model_class`, `has_rules`) in a 694-line module | `rdf_persistence/collaboration/services/aggregate_validators.py:144-185`, `:239-261`, `:531-554` | medium | one keyed-rule registry with three rule kinds | none | open |
| F-P1A-010 | Two functions named `served_root` answer different questions: one by family, `None` when absent; one by exact name, `ValueError` when absent | `rdf_persistence/schema/services/specificity.py:49-56`; `rdf_persistence/persistence/services/listing.py:368-378` | low | rename one of them | none | open |
| F-P1A-011 | An activity has two identities: a provisional `urn:uuid:` minted in three places, and the policy IRI placed at commit | `rdf_persistence/provenance/services/provenance.py:34`; `rdf_persistence/messaging/services/messagebus.py:91-96`; `rdf_persistence/iris/services/iris.py:634`; Serena references to `new_activity_id` from `discussion.py`, `aggregate_activities.py`, `messagebus.py`, `api/services/file_removal.py` | low | mint the activity id in one place | none | open |
| F-P1A-012 | Live events are single-process: the hub and the relay's lock are per process, and the Redis bus allows one consumer per deployment | `rdf_persistence/events/services/event_hub.py:1-5`; `rdf_persistence/events/services/relay.py:126`; `rdf_persistence/events/adapters/redis_events.py:6-9` | medium | state the scale-out model (one relay, hub fed from the bus) before a second instance is deployed | low: MWBv2 runs one instance today (unverified) | open |
| F-P1A-013 | The message bus delivers in process and at most once: an observer's work is lost if the process stops after the commit | `rdf_persistence/messaging/services/messagebus.py:5-6`, `:192` | medium | route durable reactions through the relay and event bus, and say which observers may be lost | low | open |
| F-P1A-014 | Tenant dump and restore hold each blob and all N-Quads in memory and do synchronous I/O on the caller's thread | `rdf_persistence/tenancy/services/tenant_dump.py:10-12` (declared shortcut) | medium | stream in chunks off the event loop before tenants grow | none | open |
| F-P1A-015 | The mapper reads an owned part as the slot's range class, so a subclass comes back as its parent; CURIEs in `uri` slots are not expanded | `rdf_persistence/persistence/services/mapper.py:22-24` (declared shortcut) | medium | support owned hierarchies when a schema needs one | low: only if MWBv2 owns a hierarchy (unverified) | open |
| F-P1A-016 | Whoever may modify a collection learns whether an IRI is a registered aggregate of a member class, and so the class of a hidden aggregate | `rdf_persistence/collaboration/services/write_guards.py:5-9` (accepted, RISK-8 in the docstring) | low | keep the acceptance visible in the security notes | none | open |
| F-P1A-017 | List cursors are not signed; a forged one moves only within what the caller may read | `rdf_persistence/persistence/services/cursor.py:4-6` | info | none | none: no change | open |
| F-P1A-018 | The HTTP base never retries; a transient store error reaches the caller as unavailable, while the S3 adapter retries through boto | `rdf_persistence/core/adapters/_http.py:4`; Serena reference `tests/unit/files/test_s3_file_store.py` `test_the_timeouts_default_to_five_seconds_to_connect_and_thirty_to_read_with_three_attempts` | medium | one retry policy for idempotent reads across adapters | low | open |
| F-P1A-019 | Lookup and contains filters are unindexed SPARQL substring matches over the tenant registry; cost grows with the tenant | `rdf_persistence/persistence/services/lookup_query.py:1-6`; `rdf_persistence/core/domain/sparql.py:199`; the `Catalogue` port allows an index adapter: `rdf_persistence/persistence/services/catalogue.py:4-6` | medium | measure lookup on a large tenant; an index adapter behind `Catalogue` when needed | low | open |
| F-P1A-020 | `Tenancy` takes 20 constructor parameters and its module (1,047 lines) mixes tenant lifecycle, store routing, access records, restore and the application database | `rdf_persistence/tenancy/services/tenancy.py:132-201`; `wc -l` | medium | split routing, lifecycle and restore | low | open |
| F-P1A-021 | A tenant never moves between stores, and a restore makes a new tenant id, so the tenant's IRIs change | `rdf_persistence/tenancy/services/tenancy.py:183-184`; `rdf_persistence/tenancy/services/tenant_move.py:22`; `rdf_persistence/tenancy/services/tenancy.py:562` | medium | decide whether same-id restore or store rebalancing is needed | medium: links that hold tenant IRIs break on restore (unverified for MWBv2) | open |
| F-P1A-022 | Migrations are hand-written SPARQL group patterns in YAML, not derived from a schema difference | `rdf_persistence/migrations/services/migrations.py:1-6`, `:267`; `rdf_persistence/model/migrations/1__2.yaml` | medium | evaluate generating migration skeletons from a schema diff | low | open |
| F-P1A-023 | There are three write paths with overlapping signatures: `Session.add_graph`/`replace_graph`/`remove`, the same on `Transaction`, and `UnitOfWork` | `rdf_persistence/persistence/services/session.py:1203-1363`, `:1591-1790`; `rdf_persistence/persistence/services/mapper.py:489-546` | low | document one write path as primary and keep the others thin | none | open |
| F-P1A-024 | Every commit costs a second round trip: an `ASK` confirms the version token after the update | `rdf_persistence/persistence/services/session.py:6`; `Transaction._send_and_confirm` `:1810` | low | measure; keep if the store gives no update result | none | open |
| F-P1A-025 | SPARQL parsing and JSON-LD processing run under process-wide locks, which serialise them across threads | `rdf_persistence/core/domain/sparql_parsing.py:1-13`; `rdf_persistence/persistence/services/jsonld.py:76-94` | low | measure under concurrent load | none | open |
| F-P1A-026 | Every port has a conformance suite run against both its fake and its real adapter | `rdf_persistence/testkit/store_conformance.py:1-6`; `file_store_conformance.py`; `identity_conformance.py`; `event_bus_conformance.py`; `reader_conformance.py`; Serena references `tests/integration/store/test_store_conformance.py`, `tests/unit/testkit/test_fake_store.py` | info | none | none: no change | open |
| F-P1A-027 | The library core holds no LLM, MCP or GraphQL code | `git grep -i -E '\bmcp\b\|llm\|graphql' -- rdf_persistence ':!rdf_persistence/api'`: no match outside generated text | info | none | none: no change | open |
| F-P1A-028 | One store adapter (Fuseki) over a generic SPARQL 1.1 Protocol base; one identity adapter (Zitadel); one token type (JWT) | `rdf_persistence/persistence/adapters/sparql_protocol.py:1-7`; `rdf_persistence/persistence/adapters/fuseki.py:1`; `rdf_persistence/access/services/tokens.py:3-4`; `rdf_persistence/access/adapters/zitadel.py:1-4` | info | none | none: no change | open |
| F-P1A-029 | The library's grouping does not follow the feature areas: discussions, workflows, collections and prefixes share one `collaboration` theme, and provenance is split across `provenance`, `persistence/decoding.py` and `collaboration/aggregate_activities.py` | `rdf_persistence/collaboration/__init__.py:1`; `rdf_persistence/persistence/services/decoding.py:1-4`; `rdf_persistence/collaboration/services/aggregate_activities.py:1-6` | low | align themes with the catalogue's capabilities when the catalogue is settled | none | open |
| F-P1A-030 | The access check answers 404 when the caller can see nothing, so a write refused for lack of read looks like absence | `rdf_persistence/access/services/access.py:3-6`, `:252-273` | info | none (a deliberate hiding rule) | none: no change | open |
