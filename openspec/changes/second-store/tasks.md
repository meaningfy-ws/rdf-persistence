> Derives from: EPIC `second-store` (proposal.md), DEC-1 to DEC-15. Decisions D-1 to D-9, invariants INV-1 to INV-6, error matrix, risks and open questions: design.md.

Appetite LARGE: seven stages, each its own branch `feat/second-store-<n>` from `develop` and its
own PR; review set and checker per `epic-delivery` for LARGE. Starts after: `gated-sparql-graphql`
archived (DEC-13). Stage 1 is a spike: if any pass-or-fail point fails, the EPIC stops there and the
lead returns to the owner (DEC-5). **Every task after 1.2 depends on the spike's outcome, which is
unknown today**; a task that names a spike point (`S-n`) uses what task 1.2 recorded. Stages 3 and
4 (the streaming port, the streaming dump and restore) come before stage 5 so that the GraphDB
adapter is written once, against the streaming port (DEC-12).

Every builder task: the failing test first, in the tier named, seen red for the reason the test
names; narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task
gate `make lint check-quality`, once, in the background (P-0049). A task edits at most three
files, tests included, generated files aside. Builders never commit. Guards, word for word from
`AGENTS.md`: never run by hand `make test-fast`, `make test`, `make test-changed`, `make check-all`,
`make test-seed` or `pytest --testmon`; wait for a long command through its completion notice,
never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs
`make generate` or `uv sync` in a shared worktree; stop a process by PID only, never `pkill -f` or
any kill by pattern. A task that edits a file listed under `inputs` of an `rp-manifest.json` (the
generator package and the library modules in `rdf_persistence_generation/library_interface.py`
`READING`) stops every pytest session until `make generate` runs: its brief says so, and its
builder works in its own worktree and runs `make generate` there. Here that is tasks 2.1 and 5.2
(the LinkML schema), and any task whose file task 1.1 finds under `inputs` or in `READING`.
Commit body `Refs: second-store <task> <D-n>`.

**Integration and e2e tests** need containers; a builder runs only the files its task names, one
`uv run pytest <file>` each; the lead runs `make test-containers` once per stage close.

**Tests moved or rewritten** (D-6, D-8), each listed again in its task:
- `test_fuseki_conforms` in `tests/integration/store/test_store_conformance.py` becomes
  `test_conforms` on the parametrised `store` (6.1); `test_graphdb_conforms` of 5.6 is folded in.
- `tests/integration/store/test_listing_queries_fuseki.py` is renamed `test_listing_queries.py`
  (6.6).
- The own `FusekiStore` fixtures of seven integration files are replaced by the shared `store`
  (6.4 to 6.7); `RendezvousStore` becomes a forwarding wrapper (6.7).
- The test files that call `export_quads` or `import_quads` move onto `testkit/quads.py`
  (3.6 to 3.11); the `on(...)` gates and overrides of those members move in the stage 4 task that
  stops them firing (4.1, 4.7); the members' own tests go in 4.9 to 4.12. No assertion changes.
- The 343 rows of `tests/audit/scenario-map.csv` keyed under `tests/integration` change ids when
  `store` is parametrised; each task of stage 6 that changes a file's ids edits that file's rows
  (6.1, 6.4 to 6.7; 12 rows for the listing rename in 6.6).
The Fuseki cases keep running in `make test-containers` under the id `fuseki` (`-k fuseki`, also
the way out when the GraphDB container cannot start, D-6).

Lanes from the `Makefile` (markers by folder, `tests/conftest.py:104-117`): `test-unit` runs
`tests/unit` (also through `make test`); `test-containers` runs `-m "integration or e2e"`;
`test-perf` runs `tests/perf` and is not part of `check-all`.

| Test (task) | Lane | What it still proves |
|---|---|---|
| `tests/integration/api/test_listing.py` (3.6) | `make test-containers` | the listing outcomes, checked on the store's quads, now read with `read_quads` |
| `tests/unit/api/test_mcp_write_attacks.py`, and the unit tests importing `tests/toy_mcp.py` (3.6) | `make test-unit` | the MCP write refusals leave the store's quads unchanged |
| `tests/unit/api/test_write_all.py`, `test_batch_refactor_attack.py`, the tests importing `transition_scene.py` (3.7) | `make test-unit` | the write and transition outcomes, checked on the store's quads |
| `test_session_referenced_removal.py`, `test_application_session.py`, `test_restore_across_versions_adversarial.py` (3.8) | `make test-unit` | removal, session and older-dump restore outcomes, checked on the store's quads |
| `tests/unit/tenancy/test_tenant_dump.py`, `test_tenant_dump_adversarial.py` (3.9; gates 4.1, 4.7) | `make test-unit` | dump and restore outcomes and their failure paths, gated on the streamed members |
| `tests/perf/store/test_catalogue_budgets.py` and its helpers `catalogue_fixture.py`, `profile_support.py` (3.10) | `make test-perf` | the catalogue budgets, over data loaded with `write_quads` |
| `tests/perf/store/test_profile_listing.py`, `test_profile_referrers.py` (3.11) | `make test-perf` | the listing and referrer profiles, over data loaded with `write_quads` |
| `test_tenant_dump.py::test_tc15e` (4.5) | `make test-unit` | `Tenancy.restore` of a dump's data, now given as a source of one batch |
| `tests/e2e/test_library.py` through `tests/e2e/world.py` (7.3) | `make test-containers` | the toy library end to end, on Fuseki and on GraphDB |

**Scenario map.** Builders list their new test ids with the scenario each marks
(`@pytest.mark.spec`); the lead adds the rows to `tests/audit/scenario-map.csv` at each close.

GitNexus `impact`: index stale, not run. Task 1.1 runs it on a fresh index for `Store`,
`ToolkitStore`, `TracedStore`, `checked_stores`, `SparqlProtocolStore`, `FakeStore`, `FusekiStore`,
`Tenancy.restore`, `rewrite`, `check_graphs` and `read_graphs`; HIGH or CRITICAL goes to the owner.

## 1. Stage 1: the spike (DEC-5)

- [ ] 1.1 **Re-ground (lead).** Confirm `gated-sparql-graphql` is archived (DEC-13). `make
  reindex-graph` once the slot is granted, then `impact` on the symbols above. Re-read design.md's
  Context rows on the branch. Record: the file that tests `query_within` and whether it uses the
  shared `store`; for each SPARQL form of D-6 item 1, the integration test that runs it, or none;
  which public faces name `export_quads`, `import_quads` or `Tenancy.restore`; how
  `tests/audit/scenario-map.csv` keys a test (RISK-11); every file under `tests/integration/`
  that asks for `fuseki` directly. · D-6 · D-8
  - Done when: each anchor holds or its drift is back with the planner; the records are in
    `evidence/re-ground-1-1.md`; a SPARQL form no test runs is named to the owner.

- [ ] 1.2 **The spike on the GraphDB container (lead, or one builder in a scratch worktree whose
  code is never merged).** One container from the image the spike chooses, by hand. One row per
  point in `evidence/spike.md`: pass or fail, the request sent and the answer seen. Every point is
  pass or fail except S-8's measurements, which are recorded. · D-5 · D-7 · D-8 · DEC-5
  - S-1 Repository create, list and drop over REST, with ids of the toolkit's form
    (`{prefix}-t-{32 hex}`, `{prefix}-system`), from one fixed configuration document; the status
    of a create of an existing id and of a drop of a missing one; the shape of the list answer
    (JSON or SPARQL results).
  - S-2 A Graph Store `PUT` replaces one named graph and only it, with a graph IRI holding `?`,
    `&` and `#`.
  - S-3 Atomicity with evidence that the first operation ran. Send the suite's request
    (`store_conformance.py:192-194`: an `INSERT DATA`, then a `LOAD` of a missing file) and the
    same request with its second operation replaced by one that succeeds; pass only if the second
    request applies the first operation, the first request fails, its answer or GraphDB's log shows
    the failure was met while running (not at parse or permission time), and the first operation is
    undone. Do not assume a local `LOAD` is allowed: if it is refused before running, look for
    another second operation that fails at run time and record it (OQ-3).
  - S-4 Whole-repository N-Quads: export as a stream and import as one request with a chunked
    body; two named graphs, a language-tagged and a typed literal, one blank node in two triples
    placed in different chunks, the default graph empty; the blank node comes back as one node.
  - S-5 The status of a query, an update, a `PUT`, an export and an import on a dropped repository.
  - S-6 Evaluation, each answer compared with Fuseki's on the same data: the date filter of
    `store_conformance.py:95-105` answers only `2021-01-01`; the three escape texts of `:84-92` come
    back as sent; and one request as the service builds it for each form of D-6 item 1 (property
    paths and the sub-select ordering unbound values first, `outbox.py:41`; the dateTime
    comparison, `outbox.py:69`; `NOT EXISTS` in a `FILTER`, `tenant_sweep.py:57`; `STRUUID`,
    `step_operations.py:45`; `COALESCE`, `listing_query.py`; the language filter,
    `search_query.py`; `NOW()`).
  - S-7 `query_within`'s request (form fields `query`, `default-graph-uri`, `named-graph-uri`,
    `timeout`, the fields `query_within` sends): the protocol dataset is honoured; a query
    longer than its timeout is cut off with an error. Pass if GraphDB honours the `timeout` field,
    or another request parameter the adapter can send (recorded for task 5.5); fail otherwise.
  - S-8 The image: name, tag, digest; what its licence allows for local container test runs (the
    licence text, quoted, with its source; pass or fail); start time and memory on this machine.
  - S-9 Basic auth: with security switched on (how, recorded), an authenticated request is
    answered and an anonymous one refused with 401.
  - S-10 Two overlapping guarded updates (the form of a transaction's guarded commit, both on the
    same aggregate at the same version, sent at the same moment): exactly one applies, the other's
    guard finds the new version and changes nothing.
  - S-11 Inference and the default graph: the fixed configuration names its ruleset; after
    inserting data with `rdf:type` and `rdfs:subClassOf` statements in two named graphs, a
    `GRAPH ?g` select, the sweep's graph list request and the export hold only the inserted quads
    and graphs. Record what a query without `GRAPH` answers (the toolkit does not rely on it).
  - S-12 (recorded, not pass or fail; RISK-13) On GraphDB and on Fuseki: cut a chunked import
    half way, drop the database at once, and record whether the drop succeeds and the database
    stays gone.
  - Done when: `evidence/spike.md` has S-1 to S-12 with evidence; any fail of S-1 to S-11 stops
    the EPIC.

- [ ] 1.3 **Close (lead).** The owner reads `evidence/spike.md` (and OQ-3 if S-3 raised it); a line
  in `evidence/decisions-log.md` records go or stop. The PR holds `evidence/` only.
  - Done when: the go or stop line is logged and the PR is merged or the EPIC is parked.

## 2. Stage 2: the descriptor and the start-up refusal (after 1.3 says go)

- [ ] 2.1 **`StoreCapabilities` in the adapters' schema** (builder, own worktree, the generate
  guard). · D-1 · DEC-3 · DEC-7 · small 40
  - Test first (unit) `tests/unit/persistence/test_store_capabilities.py` (new): the model takes
    the four booleans; one missing is refused by validation.
  - Files: `rdf_persistence/model/technical/persistence/rp_persistence_adapters.yaml`, the test;
    generated files by `make generate` only.
  - Keep: `FusekiDatasetList` and `FusekiDataset` unchanged.
  - Done when: the test green; the `make generate` diff holds only the new class, its slots and the
    widened description.

- [ ] 2.2 **The fake declares its capabilities** (builder; after 2.1). · D-2 · DEC-8 · small 10
  - Test first (unit) `tests/unit/persistence/test_store_capabilities.py`: `FakeStore().capabilities`
    is all true.
  - Files: `rdf_persistence/testkit/fake_store.py`, the test,
    `tests/unit/testkit/test_testkit_faces.py` (the new attribute listed).
  - Done when: the three green.

- [ ] 2.3 **Fuseki declares its capabilities** (builder; after 2.1; parallel with 2.2). · D-2 ·
  small 10
  - Test first (unit) `tests/unit/persistence/test_store_capabilities.py`: `FusekiStore.capabilities`
    is all true.
  - Files: `rdf_persistence/persistence/adapters/fuseki.py`, the test,
    `tests/unit/persistence/test_fuseki_store_parity.py` (the new attribute listed).
  - Done when: both tests green.

- [ ] 2.4 **`capabilities` on the port and its wrappers** (builder; after 2.2 and 2.3). · D-2 ·
  small 15
  - Test first (unit) `tests/unit/persistence/test_store.py`: `toolkit_store(FakeStore()).capabilities`
    is the fake's.
  - Files: `rdf_persistence/persistence/services/store.py` (Protocol member, both wrappers, the
    docstring), the test.
  - Keep: every method's behaviour; `SparqlProtocolStore` unchanged.
  - Done when: the test green; `make check-architecture`.

- [ ] 2.5 **The start-up refusal** (builder; after 2.4). · D-3 · DEC-7 · DEC-11 · INV-1 · small 20
  - Test first (unit) `tests/unit/tenancy/test_tenancy_stores.py`: a default store declaring
    `atomic_update_request` false is refused naming `'default'` and `'atomic_update_request'`; a
    named store with no `capabilities` is refused naming it and `capabilities`; all true passes.
    `tests/unit/api/test_service_kit.py`: `install_service` over such a default store raises the
    same `ValueError`.
  - Files: `rdf_persistence/tenancy/services/store_wiring.py`, the two tests.
  - Keep: the existing name and twin refusals and their messages.
  - Done when: both tests green, and green with no edit (RISK-5):
    `tests/unit/api/test_service_migrations.py`, `test_service_grant_report.py`,
    `test_assignee_release.py`; `tests/unit/persistence/test_loading.py`, `test_store.py`,
    `test_session_scope_unit.py`, `test_sparql_protocol_store.py`, and the tests that import
    `dependent_helpers.py`; `tests/unit/tenancy/test_tenant_dump.py`,
    `test_migration_runner_adversarial.py`, `test_validators_adversarial.py`,
    `test_tenant_stores_adversarial.py`, `test_tenancy.py`, `test_iri_policy_guard.py`;
    `tests/feature/test_observability.py`; and the tests that import `tests/tenancy_world.py`.

- [ ] 2.6 **The suite checks the declaration** (builder; after 2.4; parallel with 2.5). · D-4 ·
  DEC-8 · small 10
  - Test first (unit) `tests/unit/testkit/test_fake_store.py`: the new case passes on the fake and
    fails, naming the field, on a fake subclass declaring `graph_store_put` false.
  - Files: `rdf_persistence/testkit/store_conformance.py`, the test.
  - Keep: the 22 existing cases.
  - Done when: the test green; `test_store_conformance.py` picks it up by `CASES` with no edit.

- [ ] 2.7 **Close (lead).** `CHANGELOG.md`: **BREAKING**, a consumer's own `Store` must declare
  `capabilities`. `make check-all`; `make test-containers` (Fuseki changed); review set.
  - Done when: the gates green; review findings fixed or logged.

## 3. Stage 3: the streaming port, expanded beside the old members (after stage 2)

- [ ] 3.1 **The fake streams** (builder). · D-8 · small 30
  - Test first (unit) `tests/unit/testkit/test_fake_store.py`: `export_quad_stream` yields more
    than one chunk for a dataset larger than `QUAD_CHUNK_BYTES` (64 KiB, D-8), and the chunks join to what
    `export_quads` answers; `import_quad_stream` of chunks cut inside a line adds the quads; each
    is gated by its own name; both raise `DatabaseGone` for a missing name.
  - Files: `rdf_persistence/testkit/fake_store.py`, the test.
  - Keep: `export_quads` and `import_quads`.
  - Done when: the test green.

- [ ] 3.2 **The protocol half sends streamed requests** (builder). · D-8 · small 40
  - Test first (unit) `tests/unit/persistence/test_sparql_protocol_store.py`, over an
    `httpx.MockTransport`: a streamed GET maps a 404 to `DatabaseGone` before any chunk and yields
    the body's chunks; a 400 is read in full, then raised as `BadQuery`; a transport error before
    the answer, and a `RemoteProtocolError` raised while iterating, are each `StoreUnavailable`; a
    streamed POST sends an async iterable as the body; neither is retried.
  - Files: `rdf_persistence/persistence/adapters/sparql_protocol.py`, the test.
  - Keep: `_send` and its retries for every other request.
  - Done when: the test green.

- [ ] 3.3 **Fuseki streams** (builder; after 3.2). · D-8 · small 20
  - Test first (unit) `tests/unit/persistence/test_fuseki_store.py`: `export_quad_stream` and
    `import_quad_stream` use the graph store path and the N-Quads media type, as the old members
    do.
  - Files: `rdf_persistence/persistence/adapters/fuseki.py`, the test.
  - Done when: the test green.

- [ ] 3.4 **The port and its wrappers stream** (builder; after 3.1 and 3.3). · D-8 · RISK-12 ·
  small 30
  - Test first (unit) `tests/unit/persistence/test_store.py`: `toolkit_store(FakeStore())` passes
    each chunk and each error through unchanged; the traced span ends when the iteration ends, when
    it is closed early, and when the reading task is cancelled by an anyio cancel scope.
  - Files: `rdf_persistence/persistence/services/store.py`, the test.
  - Done when: the test green; `make check-architecture`.

- [ ] 3.5 **Test helpers for whole quads** (builder; after 3.4). · D-8 · small 20
  - Test first (unit) `tests/unit/testkit/test_quads.py` (new): `read_quads` returns what the
    fake holds as N-Quads; `write_quads` adds them; both raise `DatabaseGone` for a missing name.
  - Files: `rdf_persistence/testkit/quads.py` (new, over the streamed members), the test.
  - Done when: the test green.

- [ ] 3.6 **Callers onto the helpers, part 1** (builder; after 3.5). · D-8 · small 10
  - Files: `tests/integration/api/test_listing.py`, `tests/toy_mcp.py`,
    `tests/unit/api/test_mcp_write_attacks.py`: each `export_quads` call becomes `read_quads`.
  - Done when: each file green unchanged in its assertions (the integration file with Fuseki up).

- [ ] 3.7 **Callers onto the helpers, part 2** (builder; after 3.5). · D-8 · small 10
  - Files: `tests/unit/api/test_write_all.py`, `test_batch_refactor_attack.py`,
    `transition_scene.py`.
  - Done when: the two test files and the tests importing `transition_scene.py` green.

- [ ] 3.8 **Callers onto the helpers, part 3** (builder; after 3.5). · D-8 · small 10
  - Files: `tests/unit/persistence/test_session_referenced_removal.py`,
    `tests/unit/tenancy/test_application_session.py`,
    `tests/unit/tenancy/test_restore_across_versions_adversarial.py`.
  - Done when: the three green.

- [ ] 3.9 **Callers onto the helpers, part 4** (builder; after 3.5). · D-8 · small 10
  - Files: `tests/unit/tenancy/test_tenant_dump.py` (`:976`, `:1031`, `:1034`),
    `tests/unit/tenancy/test_tenant_dump_adversarial.py` (`:276`, `:708`).
  - Keep: the overrides and `on(...)` gates; they move in 4.1 and 4.7.
  - Done when: both green.

- [ ] 3.10 **Callers onto the helpers, part 5** (builder; after 3.5). · D-8 · small 10
  - Files: `tests/perf/store/catalogue_fixture.py`, `profile_support.py`,
    `test_catalogue_budgets.py`: each `import_quads` becomes `write_quads`.
  - Done when: `test_catalogue_budgets.py` green with Fuseki up.

- [ ] 3.11 **Callers onto the helpers, part 6** (builder; after 3.5). · D-8 · small 10
  - Files: `tests/perf/store/test_profile_listing.py`, `test_profile_referrers.py`.
  - Done when: both green with Fuseki up.

- [ ] 3.12 **The suite streams** (builder; after 3.4). · D-8 · D-4 · small 30
  - Test first (unit) `tests/unit/testkit/test_fake_store.py`: the round trip and the two
    `DatabaseGone` cases use the streamed members; `a_blank_node_split_across_chunks_stays_one_node`
    passes on the fake.
  - Files: `rdf_persistence/testkit/store_conformance.py`, the test.
  - Done when: the test green; on Fuseki, `test_store_conformance.py` green with no edit.

- [ ] 3.13 **Close (lead).** `CHANGELOG.md`: the streamed members, added. `make check-all`;
  `make test-containers`; review set.
  - Done when: the gates green; review findings fixed or logged.

## 4. Stage 4: the dump and the restore stream; the old members go (after stage 3; `Closes #1051`)

- [ ] 4.1 **The dump spools the export** (builder). · D-9 · INV-5 · INV-6 · small 40
  - Test first (unit) `tests/unit/tenancy/test_tenant_dump_adversarial.py`: an export stream that
    fails after its first chunk raises and the sink received nothing; over a recording
    `TemporaryFile`, the dump's file is closed after a dump that succeeds and after one that fails.
    The `on("export_quads")` gate at `:528` moves to `export_quad_stream`.
  - Files: `rdf_persistence/tenancy/services/tenant_dump.py` (closes the file in `dump`'s
    `finally`), `rdf_persistence/tenancy/services/tenant_archive.py` (`add_member_file`), the test.
  - Keep: the order export, writer, manifest, graphs, blobs, `end`; the member names.
  - Done when: the test green; `tests/unit/tenancy/test_tenant_dump.py` green.

- [ ] 4.2 **Batches of quads with one blank-node scope** (builder). · D-9 · small 30
  - Test first (unit) `tests/unit/tenancy/test_tenant_archive.py` (new if absent): a file whose
    two triples on one blank node fall in different batches of `QUAD_BATCH_LINES` (D-9; the test
    sets it small) parses to one node (one
    `bnode_context` dict passed to each parse, D-9); an unparsable line is refused with an
    `InvalidBody` whose text begins `graphs.nq is not N-Quads:` (its line number counts from the
    batch's first line, error matrix).
  - Files: `rdf_persistence/tenancy/services/tenant_archive.py`, the test.
  - Done when: the test green.

- [ ] 4.3 **The smallest offending graph name** (builder; parallel with 4.2). · D-9 · small 15
  - Test first (unit) `tests/unit/tenancy/test_tenant_move.py`: `offending_graph` folds one
    batch's graph names into the smallest name `check_graphs` would refuse (the default graph, a
    foreign graph); `check_graphs` keeps its messages by calling it.
  - Files: `rdf_persistence/tenancy/services/tenant_move.py`, the test.
  - Done when: the test green.

- [ ] 4.4 **The restore spools the graphs member** (builder; after 4.2). · D-9 · INV-4 · INV-6 ·
  small 30
  - Test first (unit) `tests/unit/tenancy/test_tenant_dump.py`: a graphs member larger than
    `max_restore_bytes` is refused from its header as today; a full temporary directory (a writer
    that raises `OSError`) raises it and creates nothing; over a recording `TemporaryFile`, the
    file is closed after a restore and after a refusal; the older-version path still restores from
    the spooled file.
  - Files: `rdf_persistence/tenancy/services/tenant_dump.py` (`_head`),
    `rdf_persistence/tenancy/services/tenant_archive.py` (`Head` holds the file, `close_reader`
    closes it, shielded), the test.
  - Done when: the test green.

- [ ] 4.5 **`Tenancy.restore` takes a source of batches** (builder; after 4.4). · D-9 · OQ-5 ·
  small 20
  - Test first (unit) `tests/unit/tenancy/test_tenant_dump.py`: `test_tc15e` passes
    `lambda: iter([dataset])`; a source of two batches restores as their union does today.
  - Files: `rdf_persistence/tenancy/services/tenancy.py` (the facade joins the batches into one
    `Dataset` for now), `rdf_persistence/tenancy/services/tenant_dump.py` (passes
    `lambda: iter([parsed])`), the test.
  - Keep: every other restore test green with no edit. Under OQ-5 (b) the facade also accepts a
    `Dataset` and `test_tc15e` is not edited.
  - Done when: the test green.

- [ ] 4.6 **Pass 2 collects, then checks in today's order** (builder; after 4.3 and 4.5). · D-9 ·
  INV-4 · small 40
  - Test first (unit) `tests/unit/tenancy/test_tenant_dump.py`: a source of two batches, one with
    a foreign graph and one with an application-class object, is refused naming the graph, as
    today's order does; each refusal of "A restore refuses a dump it cannot trust" still creates
    nothing.
  - Files: `rdf_persistence/tenancy/services/tenant_restore.py`,
    `rdf_persistence/tenancy/services/tenancy.py` (the interim join goes), the test.
  - Done when: the test green; `tests/unit/tenancy/test_tenant_dump_adversarial.py` green.

- [ ] 4.7 **Pass 3 imports as a stream** (builder; after 4.6). · D-9 · INV-4 · small 30
  - Test first (unit) `tests/unit/tenancy/test_tenant_dump_adversarial.py`: an import stream that
    fails after its first chunk, and a cancellation during the import, each leave no record, no
    database and no bucket. The gates and overrides of `import_quads` follow
    `import_quad_stream`: `test_tenant_dump.py` `:1303`, `:1312`, `:1653-1654` (`VanishingStore`),
    `:1694`; `test_tenant_dump_adversarial.py` `:484-490`.
  - Files: `rdf_persistence/tenancy/services/tenant_restore.py`, the two tests.
  - Done when: both tests green.

- [ ] 4.8 **The restore at the running versions streams** (builder; after 4.7). · D-9 · small 30
  - Test first (unit) `tests/unit/tenancy/test_tenant_dump.py`: with `read_graphs` made to fail if
    called, a dump at the running versions restores and reads back as today, and the fake's import
    received more than one chunk; an older-version dump takes the in-memory path.
  - Files: `rdf_persistence/tenancy/services/tenant_dump.py` (pass 1, the stamps, and the switch),
    the test.
  - Done when: the test green; `test_restore_across_versions_adversarial.py` green.

- [ ] 4.9 **The port drops the old members** (builder; after 4.1 and 4.8). · D-8 · small 20
  - Files: `rdf_persistence/persistence/services/store.py`, `tests/unit/persistence/test_store.py`,
    `tests/unit/package/test_session_scope.py` (`:121`, `:141-142`, `:170`).
  - Done when: both tests green.

- [ ] 4.10 **The fake drops the old members** (builder; after 4.9). · D-8 · small 10
  - Files: `rdf_persistence/testkit/fake_store.py`, `tests/unit/testkit/test_fake_store.py`,
    `tests/unit/testkit/test_testkit_faces.py`.
  - Done when: the tests green.

- [ ] 4.11 **The protocol half drops the old members** (builder; after 4.9). · D-8 · small 10
  - Files: `rdf_persistence/persistence/adapters/sparql_protocol.py`,
    `tests/unit/persistence/test_sparql_protocol_store.py` (`ToyStore`).
  - Done when: the test green.

- [ ] 4.12 **Fuseki drops the old members** (builder; after 4.11). · D-8 · small 10
  - Files: `rdf_persistence/persistence/adapters/fuseki.py`,
    `tests/unit/persistence/test_fuseki_store_parity.py`.
  - Done when: the test green; Grep finds no `export_quads` or `import_quads` in the package.

- [ ] 4.13 **Close (lead).** `CHANGELOG.md`: **BREAKING**, `export_quads` and `import_quads`
  replaced; **BREAKING** under OQ-5 (a), `Tenancy.restore` takes a source of batches (a caller
  with a `Dataset` passes `lambda: iter([dataset])`); a dump and a restore need temporary disk in
  `TMPDIR` (RISK-14). PR body `Closes #1051`. `make check-all`;
  `make test-containers`; review set.
  - Done when: the gates green; review findings fixed or logged.

## 5. Stage 5: the GraphDB adapter and its container (after stage 4)

- [ ] 5.1 **The GraphDB container and fixture** (builder; uses S-8, S-9, S-11). · D-7 · small 40
  - Test first (integration) `tests/integration/store/test_graphdb_smoke.py` (new): the fixture
    answers an authenticated repository list; an anonymous call is refused.
  - Files: `rdf_persistence/testkit/containers/compose.yaml`,
    `rdf_persistence/testkit/containers/fixtures.py`, the test.
  - Keep: every other service and fixture; ports bound to 127.0.0.1.
  - Done when: the smoke test green, run alone.

- [ ] 5.2 **The repository list model** (builder, own worktree, the generate guard; only if S-1
  found a JSON answer, otherwise the lead marks it dropped). · D-5 · small 30
  - Test first (unit) `tests/unit/persistence/test_graphdb_list_model.py` (new): a recorded S-1
    answer validates into the model; a body without the id field is refused.
  - Files: `rdf_persistence/model/technical/persistence/rp_persistence_adapters.yaml` (after 2.1
    merged), the test; generated files by `make generate` only.
  - Done when: the test green; the `make generate` diff holds only the new classes.

- [ ] 5.3 **`GraphDbStore`: paths, admin and declaration** (builder; after 5.1, and after 5.2
  unless dropped; uses S-1, S-5, S-11). · D-5 · DEC-1 · DEC-14 · small 70
  - Test first (unit) `tests/unit/persistence/test_graphdb_store.py` (new), over an
    `httpx.MockTransport`: each path; create sends the fixed configuration naming the ruleset S-11
    recorded; create, list and drop send the requests S-1 recorded; an existing id is `Conflict`,
    a missing one `NotFound`; an unreadable list is `StoreUnavailable`; `capabilities` all true;
    `db_system_name` `graphdb`.
  - Files: `rdf_persistence/persistence/adapters/graphdb.py` (new), `rdf_persistence/__init__.py`
    (the export beside `FusekiStore`), the test.
  - Done when: the test green; `make check-architecture`; the public-import check green.

- [ ] 5.4 **`GraphDbStore`: streamed quads** (builder; after 5.3; uses S-4). · D-5 · D-8 · small 20
  - Test first (unit) `tests/unit/persistence/test_graphdb_store.py`: the streamed export and
    import use the path and media type S-4 recorded, through the protocol half's streamed requests.
  - Files: `rdf_persistence/persistence/adapters/graphdb.py`, the test.
  - Done when: the test green.

- [ ] 5.5 **`query_within`'s bound on GraphDB** (builder; after 5.3; only if S-7 recorded a
  parameter other than `timeout`, otherwise the lead marks it dropped). · D-5 · small 15
  - Test first (unit) `tests/unit/persistence/test_graphdb_store.py`: `query_within` sends the
    recorded parameter with the timeout given.
  - Files: `rdf_persistence/persistence/adapters/graphdb.py`, the test.
  - Done when: the test green.

- [ ] 5.6 **The suite on GraphDB** (builder; after 5.4 and 5.5). · D-6 · DEC-2 · INV-2 · INV-3 ·
  small 15
  - Test first (integration) `tests/integration/store/test_store_conformance.py`: a
    `test_graphdb_conforms` over `CASES` and the guard case, on a `graphdb_store` fixture added to
    `tests/integration/conftest.py`.
  - Files: those two.
  - Keep: `test_fuseki_conforms` and every case's expectations.
  - Done when: every case green on GraphDB. A failure that is not the adapter's stops the builder
    (error matrix; OQ-4).

- [ ] 5.7 **Close (lead).** `make check-all`; `make test-containers`; review set.
  - Done when: the gates green; review findings fixed or logged.

## 6. Stage 6: the services' SPARQL on GraphDB (after stage 5; DEC-15)

- [ ] 6.1 **The shared `store` runs on both stores** (builder). · D-6 · small 20
  - Test first (integration): `tests/integration/conftest.py`'s `store` is parametrised over
    `fuseki_store` and `graphdb_store` (ids `fuseki`, `graphdb`); `test_fuseki_conforms` becomes
    `test_conforms` on `store` and `test_graphdb_conforms` is removed.
  - Files: `tests/integration/conftest.py`, `tests/integration/store/test_store_conformance.py`,
    `tests/audit/scenario-map.csv` (the rows of the files that use `store` and keep their own
    code, whose ids gain `[fuseki]`).
  - Done when: `test_store_conformance.py` green under both ids. The other files on `store` may
    be red under `graphdb` until 6.2 and 6.3 make them green (their `fuseki` cases stay green);
    builders of 6.4 to 6.7 run only their own files; the lead runs `make test-containers` at 6.8
    only.

- [ ] 6.2 **The store files on GraphDB** (builder; after 6.1). · D-6 · RISK-2 · small 0
  - Run each with `uv run pytest <file> -k graphdb`: under `tests/integration/store/`
    `test_activity_cost.py`, `test_activity_iri_policy.py`, `test_collaboration.py`,
    `test_dependent_aggregates.py`, `test_history.py`, `test_loading.py`, `test_mapper.py`,
    `test_migration_requests.py`, `test_referenced_removal.py`, and the `query_within` file 1.1
    named.
  - Files: none, or `graphdb.py` and its unit test for an adapter matter; a Fuseki-only detail per
    D-6.
  - Done when: each green under `graphdb`; any evaluation difference is back with the lead.

- [ ] 6.3 **The tenancy and api files on GraphDB** (builder; after 6.1). · D-6 · RISK-2 · small 0
  - Run each with `uv run pytest <file> -k graphdb`: under `tests/integration/tenancy/`
    `test_access_loading.py`, `test_application_data.py`, `test_iri_policy_guard.py`,
    `test_sweep.py`, `test_tenancy.py`, `test_tenant_dump.py`, `test_tenant_sweep.py`; under
    `tests/integration/api/` `test_listing.py`, `test_router.py`.
  - Files and done when: as 6.2.

- [ ] 6.4 **The catalogue files onto the shared `store`** (builder; after 6.1). · D-6 · small 10
  - Files: `tests/integration/store/test_catalogue.py`, `test_catalogue_search.py`: the local
    `store` fixture is removed; `tests/audit/scenario-map.csv`, their rows.
  - Done when: both green under both ids.

- [ ] 6.5 **Lookup and transaction files onto the shared `store`** (builder; after 6.1). · D-6 ·
  small 10
  - Files: `tests/integration/store/test_catalogue_lookup.py`, `test_transaction.py`;
    `tests/audit/scenario-map.csv`, their rows.
  - Done when: both green under both ids.

- [ ] 6.6 **Key and listing files onto the shared `store`** (builder; after 6.1). · D-6 · small 10
  - Files: `tests/integration/store/test_unique_keys.py`, `test_listing_queries_fuseki.py`
    (renamed `test_listing_queries.py`); `tests/audit/scenario-map.csv`, their rows (12 for the
    rename).
  - Done when: both green under both ids.

- [ ] 6.7 **Concurrent writers on both stores** (builder; after 6.1). · D-6 · INV-3 · small 20
  - Test first (integration) `tests/integration/store/test_session.py`: `RendezvousStore` forwards
    to any store and holds `update` at its barrier; its local fixture wraps the shared `store`.
  - Files: the test, `tests/audit/scenario-map.csv` (its rows).
  - Keep: every case and its expectation.
  - Done when: the file green under both ids.

- [ ] 6.8 **Close (lead).** `make check-all`; `make test-containers` (both ids); review set,
  including each test moved onto `fuseki_store` and why.
  - Done when: the gates green; review findings fixed or logged.

## 7. Stage 7: tenancy and the toy library on GraphDB, and the docs (after stage 6)

- [ ] 7.1 **Tenants apart, deleted and swept on GraphDB as a named store** (builder). · D-6 ·
  INV-2 · small 0
  - Test first (integration) `tests/integration/tenancy/test_graphdb_tenants.py` (new), a world as
    in `test_tenant_stores.py` with Fuseki the default and `graphdb` a named store: two tenants on
    GraphDB each create, replace and load a graph, and neither session reads the other's
    aggregates, loaded graphs or registry; a deleted tenant's repository is gone; an orphan
    repository with the service's prefix is dropped at start-up and the active tenant keeps its
    book.
  - Files: the test.
  - Done when: the test green.

- [ ] 7.2 **Restores across stores, and a hostile one** (builder; after 7.1). · D-6 · INV-2 ·
  INV-4 · small 0
  - Test first (integration) the same file: a tenant on Fuseki dumped and restored with
    `store="graphdb"`, and a tenant on GraphDB dumped and restored on Fuseki, each read back the
    same books; a restore whose drawn id names a repository that already holds another tenant's
    data raises `Conflict`, leaves that repository's quads unchanged and writes no record.
  - Files: `tests/integration/tenancy/test_graphdb_tenants.py`.
  - Done when: the test green.

- [ ] 7.3 **The toy library end to end on GraphDB** (builder). · D-6 · DEC-4 · small 10
  - Test first (e2e) `tests/e2e/test_library.py`: its `world` fixture parametrised over `fuseki`
    and `graphdb`; `running_world` takes the store to build, defaulting to Fuseki.
  - Files: `tests/e2e/world.py`, `tests/e2e/test_library.py`.
  - Keep: Fuseki the default of `running_world`, so `tests/e2e/test_library_policy.py` and
    `tests/generator/e2e/test_generated_library_served.py` run unchanged.
  - Done when: every case of `test_library.py` green on both; the two other files green unedited.

- [ ] 7.4 **Docs: the building block and the data flows** (builder). · D-5 · D-9 · DEC-5 · small 0
  - Files: `docs/modules/ROOT/pages/architecture/index.adoc` (the building block row: built, the
    adapter, the descriptor, the streamed quads), `docs/modules/ROOT/pages/questions.adoc` (the
    future line at :806), `docs/modules/ROOT/pages/architecture/data-flows.adoc` (the dump and
    restore flows: the streamed members, the spool, the three passes). Each changed page's
    `:page-checked:` moves.
  - Done when: `make check-docs` green.

- [ ] 7.5 **Docs: serving, access and telemetry** (builder; parallel with 7.4). · D-3 · D-8 · D-9
  · small 0
  - Files: `docs/modules/ROOT/pages/howto/serve.adoc` (wiring `GraphDbStore`, the descriptor and
    the refusal, that a bare `Session` trusts its store (RISK-7), the temporary disk a dump and a
    restore need, and pointing `TMPDIR` at disk where `/tmp` is memory, RISK-14),
    `docs/modules/ROOT/pages/howto/access.adoc` (`:860`, the member names),
    `docs/modules/ROOT/pages/reference/telemetry.adoc` (`:39`, the span names). Each
    `:page-checked:` moves.
  - Done when: `make check-docs` green.

- [ ] 7.6 **The Python API reference** (builder; after 4.12). · D-8 · small 0
  - Run `make docs-reference`: `docs/modules/ROOT/partials/reference/python-api.adoc` is
    generated (its entries for the `Store` members and `Tenancy.restore` follow); no hand
    edit.
  - Done when: the regenerated page names no `export_quads` or `import_quads`; `make check-docs`
    green.

- [ ] 7.7 **Close (lead).** `CHANGELOG.md` entry; `make check-all`; `make test-containers`;
  `make check-docs`; review set; the acceptance demo of the EPIC with the owner.
  - Done when: the gates green and the owner accepts the demo.
