> Derives from: EPIC `second-store` (proposal.md), DEC-1 to DEC-15; the owner's answers of
> 2026-12-22 (`inputs/qa.md`); the plan attack of 2026-12-22 (`evidence/decisions-log.md`).

## Context

Read on `develop` at `fda2c4a26` on 2026-12-22; nothing was run. Task 1.1 re-reads each row on the
stage's branch, after `gated-sparql-graphql` is archived (DEC-13), before a builder starts.

| Part | As read | Anchor |
|---|---|---|
| the port | `Store` Protocol: `query`, `update`, `put_graph`, `export_quads -> bytes`, `import_quads(dataset, nquads: bytes)`, `create_dataset`, `drop_dataset`, `list_datasets`; the docstring says "a dataset is a Fuseki database" | `persistence/services/store.py:1-70` |
| the wrappers | `ToolkitStore` (turns `BadQuery` into `SparqlError`) over `TracedStore` (spans); `toolkit_store(raw)` builds both for the kit | `store.py:73-175`, `api/entrypoints/kit_arguments.py:42-44` |
| the protocol half | `SparqlProtocolStore` over `HttpAdapter`: query and update POST, Graph Store PUT, status mapping (404 and 405 to `on_missing`, 409 `Conflict`, 400 `BadQuery`, other non-2xx `StoreUnavailable`); a subclass names `service`, `db_system_name`, three paths, admin and quads; `HttpAdapter` retries a request (`_retrying_arguments`) | `persistence/adapters/sparql_protocol.py:39-161`, `core/adapters/_http.py:31-90` |
| Fuseki | admin through `/$/datasets`, its list read through the generated `FusekiDatasetList`; quads: one GET and one POST of the whole body on the dataset's graph store path | `persistence/adapters/fuseki.py:28-90` |
| the fake | `FakeStore`, one rdflib `Dataset` per name; `on(operation, error)` and holds gate each method by its name | `testkit/fake_store.py:46, 80-81, 121-125, 213-222` |
| the suite | 22 cases in `CASES`, run on the fake (`tests/unit/testkit/test_fake_store.py`) and on Fuseki (`tests/integration/store/test_store_conformance.py:41`, `test_fuseki_conforms` on the shared `store` fixture); atomicity at `:185-195`; the date filter at `:95` tests `xsd:date` `<`, which its docstring calls a Jena extension; the round trip and the `DatabaseGone` cases at `:225-256` | `testkit/store_conformance.py` |
| the wiring check | `checked_stores(default, others, access_class, default_name)` refuses a bad name and one object under two names with `ValueError`; called once per `Tenancy` | `tenancy/services/store_wiring.py:11-34`, `tenancy_wiring.py:98` |
| the dump | `export_quads` read whole (`:110`) before the archive is opened (`:128`); each member added from `bytes` (`tenant_archive.add_member`, `:70`) | `tenancy/services/tenant_dump.py:82-150` |
| the restore | `_head` (worker thread): gzip, a stream-mode tar (`r\|`) through `Counted`, the manifest read and checked, the graphs member read and parsed whole (`read_graphs`), `check_stamp_agrees`; then `_migrated`: `migrate_dataset` on the whole `Dataset`, then the relay plumbing dropped by predicate; then `Tenancy.restore`: draw a free id, `rewrite` and `check_graphs`, `refuse_other_stamps`, `refuse_objects`, `vet_restored_root` on the meta graph, all before `create_dataset`; then the bucket, `import_quads` of the serialised `Dataset`, the blobs one at a time, the vanished check, the record; any failure after the create drops the database and bucket | `tenant_dump.py:179-284`, `tenant_restore.py:65-168`, `tenant_archive.py:76-230` |
| the per-quad parts | `rewrite` copies quad by quad, moving IRIs under `base`; `check_graphs` checks the sorted set of graph names; `refuse_objects` looks at `rdf:type` quads; the plumbing drop is by predicate; `check_stamp_agrees` and `stamp_problems` read the stamps graph only | `tenant_move.py:22-87`, `application_database.py:106-110`, `dump_checks.py:39-52`, `migration_stamps.py:20-35` |
| what reads the whole dataset | `migrate_dataset` applies SPARQL Update steps to an rdflib `Dataset` | `migration_runner.py:164` |
| quads callers | library: `store.py`, `sparql_protocol.py`, `fuseki.py`, `fake_store.py`, `store_conformance.py`, `tenant_dump.py`, `tenant_restore.py`; tests: the 22 files listed in tasks 3.6 to 3.11 and 4.1, 4.5, 4.7, 4.9 to 4.12 | Grep, 2026-12-22 |
| `Tenancy.restore` | public, takes a `Dataset` (`tenancy.py:261-273`, `Tenancy.restore` in the generated `partials/reference/python-api.adoc`); `test_tenant_dump.py::test_tc15e` (`:974-978`) calls it with one | the reference is generated (`make docs-reference`) |
| streamed requests | `HttpAdapter.request` maps `httpx.HTTPError` to the adapter's `unavailable` (`_http.py:83-88`); `_raise_for_status` reads `response.text` on a 400 (`sparql_protocol.py:110-117`) | a streamed answer must be read before that, and an error during iteration is outside `request` |
| container workers | `make test-containers` runs `-n` workers with `--dist loadgroup` (`Makefile:350`); each worker's session has its own compose project (`fixtures.py:92-97`), so each worker starts its own containers | |
| integration fixtures | the shared `store` fixture builds a `FusekiStore`; seven files build their own (`test_catalogue.py:27`, `test_catalogue_search.py:25`, `test_catalogue_lookup.py:34`, `test_listing_queries_fuseki.py:49`, `test_transaction.py:87`, `test_unique_keys.py:61`, and `test_session.py:36-58` with `RendezvousStore(FusekiStore)`, the only concurrent-writer test) | `tests/integration/conftest.py`, `tests/integration/store/` |
| containers and CI | `compose.yaml` (Fuseki from a vendored Dockerfile, the rest pinned by digest, ports on 127.0.0.1); fixtures start only what a test asks for; no container runs in CI | `testkit/containers/`, `.github/workflows/ci.yaml:10-11` |
| the e2e world | `running_world(fuseki, garage, zitadel_project)` builds a `FusekiStore`; also used by `tests/generator/e2e/test_generated_library_served.py:68` and `tests/e2e/test_library_policy.py` | `tests/e2e/world.py:65-75` |

Facts the design rests on:

- **An adapter builds no SPARQL** (DEC-1). So an adapter can fix a status, a media type, a path, a
  request parameter or an admin call, never how a query is evaluated.
- **The protocol half is reusable** (ADR-001, `docs/modules/ROOT/pages/adr/adr-001-sparql-client.adoc:32-34`). A GraphDB
  subclass inherits `query`, `update`, `put_graph` and `query_within`.
- **What GraphDB does is not known here.** Every statement below about GraphDB's paths, statuses,
  formats, rulesets, authentication or concurrency is what the spike (task 1.2) must confirm; until
  then it is assumed.
- **One blank-node scope across batches, read in rdflib 7.6.0.** `Dataset.parse` passes its keyword
  arguments down to the parser (`graph.py:2509`, `:1660`); `NQuadsParser.parse` takes
  `bnode_context` (`plugins/parsers/nquads.py:54`), and `nodeid` maps each label through that dict,
  storing a new label's node in it (`plugins/parsers/ntriples.py:304-324`; its docstring at
  `:138-141` says to pass the same dict to each parse). So one dict passed to every batch's parse
  keeps a label one node. Task 4.2's test guards it against an rdflib upgrade.

## Goals / Non-Goals

**Goals.** The EPIC's success measure: the suite, the integration tests on the shared `store`
fixture, the tenancy proofs and the toy e2e pass on both stores; a store lacking a capability is
refused at start-up; a dump and a restore at the running versions stream.

**Non-Goals.** The EPIC's no-gos. Added by this PLAN: probing a store; a streamed migration of an
older dump (OQ-1); retrying a streamed request; running the perf tier or the generator e2e on
GraphDB.

## Decisions

### D-1 The descriptor is a generated model in the adapters' schema

DEC-3, DEC-7. `StoreCapabilities` goes in `rp_persistence_adapters.yaml`, four boolean slots
`datasets`, `atomic_update_request`, `graph_store_put`, `dataset_quads`, each required. Because:
an adapter may not import a service, and the port in `services` may import an adapter's generated
model, so this is the one schema both sides may read. The module's description is widened to "the
foreign API the adapters speak, and what a store declares". The builder adds the class and its
slots and runs `make generate`. Task 5.2 edits the same file later, in another stage.

### D-2 `capabilities` is a class attribute of each store, forwarded by the wrappers

DEC-8. The `Store` Protocol gains `capabilities: StoreCapabilities`. `FakeStore`, `FusekiStore` and
`GraphDbStore` set it as a class attribute with all four true. `ToolkitStore` and `TracedStore`
expose the wrapped store's (`self._store.capabilities`). `SparqlProtocolStore` does not declare it.
The implementers declare it before the Protocol requires it (tasks 2.2 to 2.4), so each task stays
green. The port's docstring drops "a Fuseki database" for "a database of the store".

### D-3 The check runs in `checked_stores`

DEC-7, DEC-11. `checked_stores` reads each wired store's `capabilities` (default first, then the
named ones, in the mapping's order) and raises `ValueError(f"the store {name!r} lacks the
capability {field!r}")` for the first false field, in the order of D-1, and `ValueError(f"the store
{name!r} declares no capabilities")` when the attribute is missing or not a `StoreCapabilities`.
Because: `checked_stores` already runs once per `Tenancy`, which `install_service` builds, and
already refuses bad wiring with `ValueError`. A `Session` opened by a library user directly on a
store is not checked (error matrix; RISK-7).

### D-4 The suite checks the declaration

DEC-8. One case, `the_store_declares_every_capability`, asserts each of the four fields is true and
names the first that is not. It joins `CASES`, so it runs on the fake, Fuseki and GraphDB. The
behaviour of each capability is proven by existing cases: `datasets` by `create_list_and_drop`,
`create_existing_is_conflict`, `drop_missing_is_not_found`, `datasets_are_isolated`;
`atomic_update_request` by `a_request_that_fails_at_run_time_applies_none_of_it`;
`graph_store_put` by `put_graph_replaces_the_named_graph_and_only_it`; `dataset_quads` by the round
trip, its two `DatabaseGone` cases and D-8's new case.

### D-5 The GraphDB adapter is a subclass of `SparqlProtocolStore`

DEC-1, DEC-5, DEC-14. `GraphDbStore(url, user, password, *, transport=None, http=None)` in
`persistence/adapters/graphdb.py`, basic auth as `FusekiStore` (S-9 must pass). `service =
"GraphDB"`, `db_system_name = "graphdb"`, `capabilities` all true. Expected layout (RDF4J's REST
API, assumed until S-1 and S-4 record it): query on `/repositories/{id}`, update on
`/repositories/{id}/statements`, graph store on `/repositories/{id}/rdf-graphs/service`, quads on
`/repositories/{id}/statements`. Admin through GraphDB's repository REST endpoints with one fixed
repository configuration held as a constant in the module, naming the ruleset S-11 proved adds no
inferred statement. The list answer is read through a generated model when it is JSON (task 5.2),
or with rdflib when it is SPARQL results. An admin status that differs from Fuseki's is mapped in
the subclass to `Conflict` or `NotFound` as the suite expects. If S-7 shows GraphDB bounds a query
by a request parameter other than the protocol's `timeout`, the subclass sends it (task 5.5). The
adapter implements only the streamed quads members of D-8: it is written once, after stage 4.

### D-6 What runs on GraphDB

DEC-2, DEC-4, DEC-15. By fixture, never by changing a test's expectation:

1. **The shared `store` fixture** of `tests/integration/conftest.py` becomes parametrised over two
   fixtures, `fuseki_store` and `graphdb_store`, with the ids `fuseki` and `graphdb` (task 6.1).
   Every test that uses `store`, directly or through `tests/integration/tenancy/conftest.py`,
   `tests/integration/api/conftest.py` or `tests/integration/store/sessions.py`, runs on both.
   Task 1.1 maps each SPARQL form of the attack's list to the test that runs it: property paths and
   the sub-select ordering unbound values first (`outbox.py:41`), the dateTime comparison
   (`outbox.py:69`), `NOT EXISTS` in a `FILTER` (`tenant_sweep.py:57`), `STRUUID`
   (`step_operations.py:45`), `COALESCE` (`listing_query.py`), the language filter
   (`search_query.py`) and `NOW()`. A form no such test runs is named to the owner before stage 6.
2. **Files with their own `FusekiStore` fixture** move onto the shared one (tasks 6.4 to 6.7):
   `test_catalogue.py`, `test_catalogue_search.py`, `test_catalogue_lookup.py`,
   `test_listing_queries_fuseki.py` (renamed `test_listing_queries.py`), `test_transaction.py`,
   `test_unique_keys.py`, and `test_session.py`, whose `RendezvousStore` becomes a forwarding
   wrapper over any store, as `pausing_store.py:26` does, so the concurrent-writer cases run on
   both.
3. **Fuseki only, unchanged:** `test_fuseki_store.py`, `test_fuseki_smoke.py`,
   `tests/integration/tenancy/test_tenant_stores.py` (its `fuseki_b`), the perf tier, and
   `tests/generator/e2e/test_generated_library_served.py`.
4. **Tenancy with GraphDB as a named store** beside Fuseki (`test_graphdb_tenants.py`, tasks 7.1
   and 7.2), and the toy e2e with GraphDB as the default store (task 7.3).

The lane that still runs the Fuseki cases is `make test-containers`, under the id `fuseki`
(`-k fuseki` selects them). Isolation between tests rests, as today, on each test's own database
name: the `store` fixture is function-scoped (`conftest.py:27`) over a session-scoped container,
and the files' `database` fixtures draw a fresh name per test. Where GraphDB cannot start, every
`graphdb` case errors and the lane is red (never a skip); `-k fuseki` deselects them, so the
GraphDB container is not asked for. Parametrising changes the node id of every test on `store`:
the rows of `tests/audit/scenario-map.csv` under `tests/integration/` (343 on 2026-12-22, 12 of
them for `test_listing_queries_fuseki.py`) are edited by the task that changes their ids, in the
form task 1.1 records. A test found to assert a Fuseki-only detail (a status text, a server
header) is moved onto `fuseki_store`, logged in `evidence/decisions-log.md` and named to the
review set; a behaviour assertion is never loosened: a difference there stops the builder (RISK-2).

### D-7 The container

`compose.yaml` gains a `graphdb` service: the image S-8 names, pinned by digest, its port on
127.0.0.1 through `RP_GRAPHDB_PORT`, test-only credentials, and security switched on as S-9
recorded. `fixtures.py` gains a session-scoped `graphdb` fixture yielding url, user and password,
started only when asked for, as `fuseki` is. If the licence (S-8) needs a licence file or an
acceptance switch, it is set in the compose service and named in a comment.

### D-8 The port streams a whole database

DEC-7, DEC-12. Two members replace `export_quads` and `import_quads`:

- `export_quad_stream(dataset) -> AsyncIterator[bytes]`: the N-Quads of every named graph, in
  chunks of any size and at any byte boundary, from one request; `DatabaseGone` for a missing
  database, raised before the first chunk.
- `import_quad_stream(dataset, chunks: AsyncIterable[bytes]) -> None`: one request whose body is
  the chunks, read as they come (a chunked body); a blank-node label is one node across the whole
  stream; `DatabaseGone` for a missing database.

`SparqlProtocolStore` gains the streamed GET and POST for its subclasses. They do not go through
`HttpAdapter.request`, so they keep its mapping themselves: an `httpx.HTTPError` raised while
sending, or while iterating the answer (a `RemoteProtocolError` among them), becomes
`StoreUnavailable`; a non-2xx answer is read in full before `_raise_for_status`, which reads its
text on a 400. A streamed request is never retried: its body is consumed, and its answer may
already be half read (error matrix). `ToolkitStore` passes the streamed members through unchanged,
as it passes the whole-bytes ones today. `TracedStore` opens the span when the iteration starts
and ends it when it ends, fails, is closed early or is cancelled (RISK-12). `FakeStore` serialises
its `Dataset` and yields it in fixed chunks of `QUAD_CHUNK_BYTES` (in `testkit/fake_store.py`),
so callers meet splits in the unit lane; it collects an imported stream and parses it once. `_head`
copies the graphs member to its temporary file in chunks of the same size (`QUAD_CHUNK_BYTES` in
`tenancy/services/tenant_archive.py`); pass 3 sends one serialised batch per chunk (D-9). Both
constants take 64 KiB, the value of
`CHUNK_BYTES` in `api/entrypoints/responses.py:44`; the fake's tests use a dataset larger than
it. The adapters yield the chunks httpx gives and hold no size of their own. The gate names
become the members' names.

The change is expand then contract, so every task stays green and within three files: the
implementers and then the port gain the streamed members (3.1 to 3.4); the testkit gains
`read_quads(store, dataset) -> bytes` and `write_quads(store, dataset, data)` in
`testkit/quads.py`, written once over the streamed members (3.5); test callers move onto them
(3.6 to 3.11); the dump and restore use the streamed members, each task moving the tests that gate
or override the old member it stops calling (stage 4); the old members are removed last (4.9 to
4.12). The new names are kept: a member that changes its type
under the same name would break a consumer's caller silently at run time.

A new suite case, `a_blank_node_split_across_chunks_stays_one_node`, imports N-Quads whose two
triples on one blank node arrive in chunks cut inside a line, and reads back one node.

### D-9 The dump and the restore stream

DEC-12, #1051. What streams, and what must still be held:

**The dump.** The export stream is written, chunk by chunk in worker threads, to a temporary file
before the archive is opened (as today the export precedes the writer, `tenant_dump.py:110, 128`).
A tar member needs its size in its header before its content, so the member cannot be written from
the stream directly; `tenant_archive.add_member_file` adds it from the file. Memory holds about one
chunk; disk holds one copy of the tenant's N-Quads. A failing export leaves the sink untouched.

**Temporary files.** Each is a `tempfile.TemporaryFile` in the process's temporary directory
(`TMPDIR`): it has no name on POSIX and is removed when closed. The dump closes its file in the
`finally` of `dump`; the restore's file is held by `Head` and closed by `close_reader`, which today
closes only the tar (`tenant_archive.py:138-143`) and gains the file, shielded as the tar's close
is. Both paths, success and failure, have a test (INV-6).

**The restore at the running versions.** `_head` copies the graphs member to a temporary file,
charged to the same `Budget` as today (so `max_restore_bytes` still bounds it, from the header).
`Tenancy.restore` takes a source of batches (a callable that answers a fresh iterator of
`Dataset` batches) in place of one `Dataset` (OQ-5); the older-version path passes its migrated
`Dataset` as a source of one batch (`lambda: iter([parsed])`). Then:

1. *Pass 1, in `tenant_dump`*: the file is parsed in batches of `QUAD_BATCH_LINES` lines
   (in `tenancy/services/tenant_archive.py`; 10 000, assumed, the builder may tune it: the code
   has no comparable constant), one blank-node scope across batches (task 4.2); only the stamps graph is kept. `check_stamp_agrees` runs on it. If
   `stamp_problems` finds the stamps at the service's running versions, no migration step applies
   and the dump takes the streamed path; otherwise the older-version path (OQ-1).
2. *Pass 2, in `Tenancy.restore`*, before anything is created, collects and only then checks:
   each batch is cleared of the relay plumbing and rewritten (`rewrite` works on a batch); from it
   are kept the smallest graph name the policy does not mint (`offending_graph`, task 4.3, so the
   message names the graph today's sorted check names), the first application-class type met, the
   stamps graph and the new tenant's meta graph. Then the checks run in today's order
   (`tenant_restore.py:100-112`): the graph, `refuse_other_stamps`, the application class,
   `vet_restored_root`. A refusal here creates nothing (PD-5 kept). With several
   application-class objects, the one named is the first in the file, where today it is the first
   in the `Dataset`'s iteration order.
3. *Pass 3*, after `create_dataset` and the bucket: the batches are read again, cleared, rewritten
   and serialised, and fed to `import_quad_stream` as one request.

What the tests prove: a restore at the running versions never calls `read_graphs`, the reader that
builds the tenant's whole `Dataset`, and the store receives the quads in more than one chunk. No
test bounds the memory a restore uses, so no bound is claimed. Held besides one batch: the stamps
graph, the meta graph, one offending graph name, one class, and rdflib's blank-node map, which
holds one entry per distinct blank-node label and so grows with the tenant's blank nodes. Three
parses replace one (RISK-9). Duplicate quads in a
dump reach the store as duplicates, where today the `Dataset` merged them; a store keeps a set of
quads, so the database holds the same quads.

**What cannot stream without changing behaviour.** A dump at an older schema version:
`migrate_dataset` applies SPARQL Update steps to a whole `Dataset` (`migration_runner.py:164`), and
the root and graph checks must run on the migrated quads before anything is created. Streaming it
means either running the migration in the new database and checking there (the refusal then comes
after the create, and new check code), or refusing older dumps. Neither is promised. The owner
chose OQ-1 (a): the older-version path keeps today's in-memory behaviour, parsed from the temporary
file, bounded by `max_restore_bytes` as today.

The blobs already stream one at a time and are outside #1051.

## Algorithm / approach

**Start-up.** `install_service(app, store=GraphDbStore(...), stores={"archive": FusekiStore(...)})`
→ `wire` → `toolkit_store(store)` → `Tenancy` → `checked_stores`: `default` → `ToolkitStore` →
`TracedStore` → `GraphDbStore.capabilities` → four true; `archive` → the same on Fuseki → the
service starts. With a consumer's own `Store` that has no `capabilities`: `ValueError("the store
'default' declares no capabilities")` and no route is served.

**A dump.** `dump` → active check → `export_quad_stream(db)` → temporary file (worker thread per
chunk) → `open_writer` → manifest member → `add_member_file(graphs)` → blobs → `end`.

**A restore at the running versions.** `_head`: manifest checked, graphs member → temporary file →
pass 1: stamps → at running versions → `Tenancy.restore(source, ...)`: free id → pass 2 checks →
`create_dataset` → bucket → pass 3 → `import_quad_stream` → blobs → vanished check → record.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| skip or `xfail` a case on GraphDB, or loosen a behaviour assertion | stop and return to the owner (RISK-2) | the success measure |
| branch on the product in `services` or `domain` | fix it in the adapter, or stop | DEC-1, DEC-7 |
| rewrite SPARQL in the adapter | stop | DEC-1 |
| probe the store at start-up | read `capabilities` | DEC-8 |
| `b"".join` a stream in the library | stream it, or take the older-version path of OQ-1 only | DEC-12 |
| several import requests for one database | one request with a chunked body | blank-node scope (D-8) |
| retry a streamed request | let the error rise | the body is consumed |
| hand-edit `rp_persistence_adapters.py` | change the YAML, `make generate` | AGENTS.md principle 2 |
| read GraphDB's JSON with a bare dict | a generated model, as `FusekiDatasetList` | PD-24 |
| add a GraphDB job to CI | `make test-containers` locally (RISK-8) | `ci.yaml:10-11` |

## Invariants

Accepted by the owner on 2026-12-22 (INV-1 to INV-3); INV-4 and INV-5 are added by the streaming
re-shape. Write paths, by kind: **create** wiring a store at start-up, a tenant's database, an
aggregate; **update** an aggregate in place (one update request); **replace** `put_graph`, a
transaction's replace; **delete** a tenant, an aggregate; **bulk or import** the streamed export
of a dump and the streamed import of a restore; **internal** the start-up sweep.

| Id | Invariant | Example (holds; breaks) | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A running service's every wired store declares all four capabilities true | holds: Fuseki and GraphDB wired, both declare all four; breaks: a consumer's store without `capabilities` is wired and the service serves | create: wiring at start-up (task 2.5); update, replace, delete: none, no store is re-wired after start-up; bulk or import: none, it writes data, not wiring; internal: none, the sweep reads the wiring only | `tests/unit/tenancy/test_tenancy_stores.py` one case per refusal; `tests/unit/api/test_service_kit.py` the start-up case (task 2.5) |
| INV-2 | A tenant's data is only in its own database on its own store | holds: tenant A's book is not seen in tenant B's session on GraphDB; breaks: a restore imports into a repository another tenant holds | create: tenant and aggregate created (7.1); update: a book replaced (7.1); replace: a loaded graph put (7.1); delete: a tenant deleted, its repository dropped (7.1); bulk or import: a restore Fuseki to GraphDB and GraphDB to Fuseki (7.2), a restore whose drawn id names a repository another tenant holds (7.2); internal: the sweep drops only orphans (7.1) | `tests/integration/tenancy/test_graphdb_tenants.py`, one case per path as listed; suite case `datasets_are_isolated` on GraphDB (5.6) |
| INV-3 | One update request of several operations applies all or none, and of two guarded writers on one version exactly one applies, on every store that declares `atomic_update_request` | holds: a request whose second operation fails leaves the first undone; breaks: GraphDB applies the first operation, then answers an error, or both overlapping writers apply | create, update, replace, delete: each a transaction's single update request, the suite case on the fake, Fuseki and GraphDB (5.6); the same paths by two concurrent writers: the rendezvous cases of `test_session.py` on both stores (6.7); bulk or import: none, an import is not an update request and a failed restore drops its database (INV-4); internal: none, the sweep sends single drops | `store_conformance.py` `a_request_that_fails_at_run_time_applies_none_of_it`; `tests/integration/store/test_session.py` rendezvous cases |
| INV-4 | A restore that fails or is cut at any point leaves no access record, and no database or bucket it made, but what it logs and leaves to the sweep | holds: the store fails after the first chunk of the import and the new database is gone; breaks: a half-imported database stays and a record names it | create: `create_dataset` refused as taken, nothing imported (7.2); bulk or import: the import stream fails half way and a cancellation during pass 3 (4.7), a full disk while spooling (4.4), a refusal in pass 2 (4.6); delete: a cleanup drop that fails is logged and left to the sweep (existing `test_tc23`, kept); update, replace: none, a restore writes a new database only; internal: the sweep removes what the cleanup left (existing `test_tenant_sweep.py`, kept) | `tests/unit/tenancy/test_tenant_dump_adversarial.py` (4.7); `tests/unit/tenancy/test_tenant_dump.py` (4.4, 4.6) |
| INV-5 | A dump either writes a complete archive or one a restore refuses | holds: the export fails half way and the sink receives nothing; breaks: the sink receives a graphs member cut short and an `end` | bulk or import: the export stream fails half way, before the archive is opened (4.1); the sink fails, the archive has no `end` (existing scenario, kept); create, update, replace, delete, internal: none, a dump writes no store data | `tests/unit/tenancy/test_tenant_dump_adversarial.py` (4.1) |
| INV-6 | A dump or a restore leaves no temporary file open | holds: after a restore refused in pass 2 the spooled file is closed; breaks: a failing export leaves its file open | bulk or import: a dump that succeeds and one whose export fails (4.1); a restore that succeeds and one refused after the spool (4.4); create, update, replace, delete, internal: none, they make no temporary file | `tests/unit/tenancy/test_tenant_dump_adversarial.py` (4.1); `tests/unit/tenancy/test_tenant_dump.py` (4.4), each over a recording `TemporaryFile` |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A pass-or-fail spike point fails (S-1 to S-7, S-9 to S-11; S-8's licence) | task 1.2's record | the EPIC stops; the lead returns to the owner with Oxigraph as the alternative (DEC-5); no code task starts |
| S-3: the suite's atomicity text is refused before it runs on GraphDB | S-3 shows no evidence that the first operation ran | not a pass; the spike looks for a request whose second operation fails at run time on GraphDB; if one is found, OQ-3; if none, S-3 fails |
| S-7: GraphDB ignores `query_within`'s timeout and offers no request parameter the adapter could send | S-7 | S-7 fails: an unbounded query on a gated read is not accepted; the EPIC stops |
| S-11: rows appear that were not inserted (inference) | S-11, on the fixed configuration | S-11 fails if no ruleset of the free edition avoids them |
| A wired store declares a capability false, or no `capabilities` | `checked_stores` (D-3) | `ValueError` naming the store and the capability, or `capabilities`; nothing is served |
| A `Session` opened directly on a bare store that lacks a capability | not detected: no `Tenancy` is built | the store's own behaviour; the port docstring and `howto/serve.adoc` say a bare `Session` trusts its store (RISK-7) |
| A consumer's own `Store` after upgrading | the refusal at their start-up, or an `AttributeError` on a removed member | the `CHANGELOG.md` entries mark both **BREAKING** and say what to add (2.7, 4.13) |
| A caller of `Tenancy.restore` passes a `Dataset` after upgrading (OQ-5 a) | a `TypeError` when the source is called | the 4.13 `CHANGELOG.md` entry marks it **BREAKING** and shows `lambda: iter([dataset])` |
| A streamed request answers 400 | the status, before iteration | the answer is read in full, then `_raise_for_status` raises `BadQuery` as for any request (3.2) |
| The connection fails while a streamed answer is iterated (`RemoteProtocolError`) | httpx raises inside the iteration | `StoreUnavailable`, as `HttpAdapter.request` maps a transport error (3.2) |
| The graphs member holds a line that is not N-Quads | the batch's parse raises | `InvalidBody` beginning `graphs.nq is not N-Quads:` as today; the parser's line number counts from the batch's first line, not the file's (4.2) |
| The export stream fails half way in a dump | the iteration raises | the dump raises it; the archive was not opened; the temporary file is removed (INV-5) |
| The temporary directory is full while a dump or restore spools | `OSError` from the write | the error rises; a dump has written nothing to the sink, a restore has created nothing |
| The import stream fails half way, or the restore is cancelled during it | `import_quad_stream` raises, or the cancellation | the restore's cleanup drops the new database and bucket (`tenant_restore.py:132-137`) (INV-4). Not as today: the store may still be loading a cut chunked body when the drop arrives. What Fuseki and GraphDB do then is unverified; spike S-12 records it on both. A failed drop is logged and left to the sweep, as today (RISK-13) |
| A streamed request meets a transient network error | httpx raises | no retry; `StoreUnavailable` as for any request (D-8) |
| A chunk boundary falls inside a line or a blank-node label | the suite case of D-8 | the store parses the whole body; one node |
| rdflib cannot keep one blank-node scope across batches | task 4.2's test stays red | the builder stops; the lead returns it to the owner (no fallback is designed) |
| A dump at an older schema version | pass 1's stamps | today's in-memory path, bounded by `max_restore_bytes` (OQ-1) |
| A conformance case or integration test fails on GraphDB on an adapter matter | stage 5 or 6 | fixed in `graphdb.py`; the test is not changed |
| A case fails on GraphDB on query evaluation | stage 5 or 6 | the builder stops; the lead returns it to the owner (RISK-2, OQ-4) |
| A test asserts a Fuseki-only detail | stage 6 | moved onto `fuseki_store`, logged and reviewed (D-6) |
| GraphDB answers an admin call with an unreadable body | the generated model or rdflib raises | `StoreUnavailable(self.unreadable)`, as Fuseki's list |
| A repository is gone under a request | the status mapping | `DatabaseGone`, if S-5 shows 404 or 405; otherwise mapped in the subclass |
| The GraphDB container does not start | the fixture's wait raises | the tests that asked for it error, never skip |

## Risks / Trade-offs

- **RISK-1** The spike fails a point, so the bet is lost after stage 1. Mitigation: the spike is
  first, and stage 1 merges evidence only.
- **RISK-2** GraphDB evaluates a query differently from Fuseki. An adapter cannot fix it (DEC-1).
  Mitigation: S-6 sends each SPARQL form of D-6 by hand in the spike; a later one stops the EPIC.
- **RISK-3 (BREAKING)** A consumer's own `Store` stops at start-up, callers of `export_quads`
  and `import_quads` break, and, under OQ-5 (a), callers of `Tenancy.restore` with a `Dataset`
  break. Accepted by the owner for the first two; mitigation: the changelog entries.
- **RISK-4** `query_within` lands in a form GraphDB does not honour. Mitigation: S-7, a fail.
- **RISK-5** A test double wired into a `Tenancy` loses its start-up. Read: every double subclasses
  `FakeStore`, `FusekiStore` or `SparqlProtocolStore`, forwards by `__getattr__`
  (`pausing_store.py:26`), or is used outside a `Tenancy` (`MixedRowsStore`). Mitigation: task 2.5
  runs the named files.
- **RISK-6** The GraphDB image is large or slow to start on the shared machine, and
  `make test-containers` starts one GraphDB container per worker (each worker's session has its own
  compose project). Mitigation: S-8 records start time and memory for one; the fixture starts it
  only when asked.
- **RISK-7** A library user's bare `Session` on a store lacking a capability is not refused.
  Accepted: no service start-up runs; mitigation: the docstring and the how-to say so.
- **RISK-8** Nothing runs the GraphDB tests after the EPIC closes: CI runs no containers, and the
  full gate requires `make test-containers` only when adapters change. A later change to the
  services' SPARQL can break GraphDB unseen. Mitigation in the EPIC: the lead runs
  `make test-containers` (both ids) at every stage close from stage 5. After it: OQ-2.
- **RISK-9** A restore parses the graphs member three times and a dump writes it to disk once more:
  slower, and it needs temporary disk. Nothing bounds a dump's disk use, and concurrent dumps add
  up. A slow spool keeps the store's export request open for the whole copy; whether that holds a
  read transaction on Fuseki or GraphDB is unverified. No figure is claimed; the how-to names the
  disk need. Accepted for this EPIC.
- **RISK-10** The integration lane runs most files twice, with one GraphDB container per worker,
  longer on the shared machine. Mitigation: `-k fuseki` or `-k graphdb` selects one store; the lead
  runs the full lane once per close.
- **RISK-11** Parametrised test ids change (`test_x` becomes `test_x[fuseki]`), so the 343 rows of
  `tests/audit/scenario-map.csv` under `tests/integration/` may stop matching. Mitigation: task 1.1
  records how the map keys tests; each stage 6 task edits the rows of the files whose ids it
  changes (D-6).
- **RISK-12** The traced span lives across an async generator: an early `aclose` or a cancellation
  can end it in another context, where OpenTelemetry's context detach fails and logs an error.
  Mitigation: task 3.4 tests an early close and a cancellation under an anyio cancel scope.
- **RISK-13** A restore cut while the import is still being loaded by the store, then dropped:
  the outcome on either store is unverified. Mitigation: S-12; the sweep remains the backstop.
- **RISK-14** The temporary directory may be a memory file system (a `tmpfs` `/tmp`), where the
  disk copy of a dump or restore is held in memory. Mitigation: the how-to says to point `TMPDIR`
  at disk.

## Open Questions

- **OQ-1 A dump at an older schema version. Answered by the owner, 2026-12-22: (a).** (a) keep today's in-memory migration for an older
  dump only, bounded by `max_restore_bytes`; the running-version path streams. (b) import it
  unmigrated into the new database, run the migration chain there through the port, then check in
  the store; a refused dump is created and then dropped, a change to "refused before creating
  anything", and new check code. (c) refuse an older dump. Recommended: (a), no behaviour changes;
  (b) is a change of its own if older dumps prove large.
- **OQ-2 After the EPIC, who runs GraphDB? Answered by the owner, 2026-12-22: (b), a later
  small change outside this EPIC.** (a) accept RISK-8: anyone running
  `make test-containers` runs both stores. (b) a later small change widens the full gate's
  condition to "adapters or a module that builds SPARQL changed". Recommended: (b), outside this
  EPIC's files.
- **OQ-3 (only if S-3 finds the suite's text refused before it runs).** (a) add a second atomicity
  case whose second operation fails at run time on every store, keeping the first; (b) stop.
  Recommended: (a); it adds a case, it loosens none.
- **OQ-4 (only if S-6, stage 5 or stage 6 finds an evaluation difference).** Stop, or accept a
  documented difference with a reworded case: the latter changes DEC-2 and is the owner's.
- **OQ-5 `Tenancy.restore`'s signature. Open, for the owner.** It is public and takes a `Dataset`
  (`Tenancy.restore` in `python-api.adoc`). (a) break it: it takes only a source of batches; a caller with a
  `Dataset` passes `lambda: iter([dataset])`; `test_tc15e` is edited; a **BREAKING** changelog
  line. (b) keep accepting a `Dataset` beside the source: one `isinstance` branch that wraps it,
  a union type on a public method, no break. (a) is less code by that branch and keeps one input
  type. Recommended: (a). The PLAN is written for (a); under (b), task 4.5 adds the branch and
  leaves `test_tc15e` and the changelog line out.
