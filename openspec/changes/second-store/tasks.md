> Derives from: EPIC `second-store` (proposal.md), DEC-1 to DEC-20. Decisions D-1 to D-8, invariants INV-1 to INV-3, error matrix and risks: design.md.

Appetite MEDIUM: three stages, each its own branch `feat/second-store-<n>` from `develop` and its
own PR; review set and checker per `epic-delivery` for MEDIUM. Starts after: none.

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
builder works in its own worktree and runs `make generate` there. No task here edits a LinkML
schema; task 1.1 confirms that `rdf_persistence/__init__.py` (task 3.1) is no such file.
Commit body `Refs: second-store <task> <D-n>`.

**Integration and e2e tests.** The Oxigraph side needs no container: a builder runs
`uv run pytest <file> -k oxigraph`, and `-k fuseki` only with the containers up. The lead runs
`make test-containers` once per stage close. Lanes from the `Makefile`: `test-containers` runs
`-m "integration or e2e"`; `test-perf` runs `tests/perf` and is not part of `check-all`.

**Tests moved or rewritten** (D-7), each listed again in its task:

| Test (task) | Lane | What it still proves |
|---|---|---|
| `test_fuseki_store.py`, `test_fuseki_smoke.py`, `tests/integration/tenancy/test_tenant_stores.py` take `fuseki_store` (2.1) | `make test-containers` | Fuseki's own answers and two Fuseki servers, unchanged |
| `test_fuseki_conforms`, `test_oxigraph_conforms` in `tests/integration/store/test_store_conformance.py` become `test_conforms` on `store` (2.2) | `make test-containers` | every conformance case, on Fuseki and on Oxigraph |
| The Fuseki-record cases of `test_query_within_fuseki.py` take `fuseki_store` (2.3) | `make test-containers` | Fuseki's own answers, unchanged |
| The own `FusekiStore` fixtures of `test_catalogue.py`, `test_catalogue_search.py`, `test_catalogue_lookup.py`, `test_transaction.py`, `test_unique_keys.py` are replaced by `store` (2.5 to 2.7) | `make test-containers` | the same cases, on both stores |
| `test_listing_queries_fuseki.py` is renamed `test_listing_queries.py` (2.7) | `make test-containers` | the listing queries, on both stores |
| `RendezvousStore` in `test_session.py` forwards to any store (2.8) | `make test-containers` | the concurrent-writer cases, on both stores |
| `tests/e2e/test_library.py` through `tests/e2e/world.py` (3.4) | `make test-containers` | the toy library end to end, on Fuseki and on Oxigraph |

**Scenario map.** Rows are keyed by test name without parameters, so only a renamed test or file
changes rows (2.2, 2.7). Builders list their new test ids with the scenario each marks
(`@pytest.mark.spec`); the lead adds the rows to `tests/audit/scenario-map.csv` at each close.

GitNexus `impact`: the one existing symbol of the package that is edited is the export table of
`rdf_persistence/__init__.py` (one added entry, task 3.1); the lead runs `impact` on it at stage
3's start on a fresh index, and HIGH or CRITICAL goes to the owner.

## 1. Stage 1: the adapter (`feat/second-store-1`)

- [x] 1.1 **Inventory (lead).** · D-1 · D-4 · D-5 · D-7
  - Write `evidence/inventory.md`: every database name the toolkit makes
    (`iris/domain/layout.py`, `tenancy/services/tenancy.py`), checked against D-1's pattern;
    whether the Fuseki test container's default graph is the union; the base's two `QueryRefused`
    wordings (`sparql_protocol.py`); each test file under `tests/integration` that uses `store`,
    with the tests that go on `fuseki_store` named one by one and why (D-7 item 3); the test that
    runs each SPARQL form of DEC-15; that `rdf_persistence/__init__.py` is under no `inputs` and
    not in `READING`.
  - Done when: the file exists; a name outside the pattern or a SPARQL form no test runs is with
    the owner.

- [x] 1.2 **The dependency (lead).** · D-8 · DEC-19 · small 1
  - Files: `pyproject.toml` (`"pyoxigraph>=0.5.13,<0.6"` in `dependencies`), `uv.lock` (`uv lock`).
  - Done when: `uv lock --check` passes and the lock still names `pyoxigraph` 0.5.13.

- [x] 1.3 **Databases are directories** (builder; after 1.2). · D-1 · D-2 · D-4 · INV-3 · small 80
  - Test first (integration) `tests/integration/store/test_oxigraph_store.py` (new), on an
    `oxigraph_store` fixture added to `tests/integration/conftest.py` (where today's `store` body
    becomes `fuseki_store` and `store` answers it): create, list and drop; an existing name is
    `Conflict`; a missing one `NotFound`; `../outside`, `a/b`, `.hidden` and the empty name raise
    `ValueError` and make no directory (spec scenario "a name that would leave the root"); an
    empty directory left under the root lists and opens as an empty database; a `.dropped-x` tree
    is never listed and is gone after entering; a second adapter object on the same root, after
    the first is left, lists the database.
  - Files: `rdf_persistence/persistence/adapters/oxigraph.py` (new), the test,
    `tests/integration/conftest.py`.
  - Keep: `FusekiStore` untouched; every test on `store` still runs on Fuseki only.
  - Done when: the test green; `make check-architecture` green.

- [x] 1.4 **Query and update** (builder; after 1.3). · D-3 · D-4 · INV-2 · small 60
  - Test first (integration) `tests/integration/store/test_store_conformance.py`:
    `test_oxigraph_conforms`, the cases of `CASES` on `oxigraph_store`, beside
    `test_fuseki_conforms`.
  - Files: `oxigraph.py`, the test.
  - Done when: every case that uses only `query`, `update` and the dataset members is green,
    the atomicity case and the dropped-database cases among them; the cases that use `put_graph`,
    `export_quads` or `import_quads` are red for the missing member only. A case red for how a
    query is evaluated is back with the lead (error matrix, RISK-3).

- [x] 1.5 **Replace a graph; export and import a database** (builder; after 1.4). · D-4 · D-6 ·
  DEC-18 · INV-2 · small 40
  - Test first (integration) `tests/integration/store/test_oxigraph_store.py`: a graph with a
    blank node and a language-tagged literal is replaced and reads back the same; an empty graph
    removes the graph; malformed N-Quads raise `BadQuery` and import nothing; the data is there
    after the adapter is left and entered again (spec scenario "the data outlives the process").
  - Files: `oxigraph.py`, the test.
  - Done when: the test green and `test_oxigraph_conforms` green on all of `CASES` (spec scenario
    "the conformance suite on Oxigraph").

- [x] 1.6 **A client's read within its dataset, size and time** (builder; after 1.4). · D-5 ·
  DEC-17 · small 60
  - Test first (integration) `tests/integration/store/test_oxigraph_query_within.py` (new): the
    answer holds only the named graphs' values, whatever `FROM` or `GRAPH` the text names; rows
    come as SPARQL JSON and a construction as Turtle, with `accept` as the media type; empty
    `graphs` and an unknown `accept` raise `ValueError`; an answer past `max_bytes` is
    `QueryRefused`; an aggregate over a join that needs about two seconds, run with a limit of
    one second, is `QueryRefused` within three seconds, and a second query sent at once is
    answered (spec scenario "a client query past its time"); with `client_queries=1` a second
    query sent while the first still runs is refused at its limit, and one sent after the first
    has ended is answered.
  - Files: `oxigraph.py`, the test.
  - Keep: the refusals' wording as the base's (1.1). The test first runs the slow query through
    `query` and asserts it took between two and ten seconds, so a machine on which it is too fast
    or too slow fails with that message, and no thread outlives the test run.
  - Done when: the test green.

- [x] 1.7 **Writers, a second process, a drop under a read** (builder; after 1.5). · D-2 · D-3 ·
  D-4 · INV-2 · INV-3 · small 15
  - Test first (integration) `tests/integration/store/test_oxigraph_concurrency.py` (new): twenty
    guarded updates sent at once on one version, exactly one applies, repeated ten times in the
    test (spec scenario "two writers on one version"); a child process (`sys.executable`) that
    queries a database this process holds gets `StoreUnavailable` naming the directory (spec
    scenario "a second process on the same directory"); a database dropped while a slow query on
    it runs is not listed, the query ends without error, and the name is created again (spec
    scenario "a dropped database is not listed"); an update that waits behind a drop raises
    `DatabaseGone`.
  - Files: the test; `oxigraph.py` only if a case is red.
  - Done when: the test green.

- [x] 1.8 **Close (lead).** · DEC-2 · `make reindex-graph` when the slot is granted; `make check-all`;
  `make test-containers`; review set.
  - Done when: the gates green; review findings fixed or logged.

## 2. Stage 2: the services' SPARQL on Oxigraph (`feat/second-store-2`; after stage 1; DEC-15)

- [x] 2.1 **The Fuseki-only files name their store** (builder). · D-7 · small 6
  - Files: `tests/integration/store/test_fuseki_store.py`, `test_fuseki_smoke.py`,
    `tests/integration/tenancy/test_tenant_stores.py`: each use of `store` becomes `fuseki_store`.
  - Keep: every case and its expectation.
  - Done when: the three files green with the containers up, the same number of tests as before.

- [x] 2.2 **The shared `store` runs on both stores** (builder; after 2.1). · D-7 · small 20
  - Test first (integration): `tests/integration/conftest.py`'s `store` is parametrised over
    `fuseki_store` and `oxigraph_store` (ids `fuseki`, `oxigraph`), resolved with
    `request.getfixturevalue`; `test_fuseki_conforms` and `test_oxigraph_conforms` become one
    `test_conforms` on `store`.
  - Files: `tests/integration/conftest.py`, `tests/integration/store/test_store_conformance.py`,
    `tests/audit/scenario-map.csv` (the rows of the renamed tests).
  - Done when: `test_store_conformance.py` green under both ids, and under `-k oxigraph` with no
    container running (spec scenario "the shared store fixture runs on both stores"). The other
    files on `store` may be red under `oxigraph` until 2.3 and 2.4 make them green (their
    `fuseki` cases stay green); the lead runs `make test-containers` at 2.9 only.

- [ ] 2.3 **The store files on Oxigraph** (builder; after 2.2). · D-7 · RISK-3 · small 5
  - Run each with `uv run pytest <file> -k oxigraph`: under `tests/integration/store/`
    `test_activity_cost.py`, `test_activity_iri_policy.py`, `test_collaboration.py`,
    `test_dependent_aggregates.py`, `test_history.py`, `test_loading.py`, `test_mapper.py`,
    `test_migration_requests.py`, `test_referenced_removal.py`, `test_client_query_attacks.py`,
    `test_client_query_differential.py`, `test_query_within_fuseki.py`.
  - Files: `test_query_within_fuseki.py` (its Fuseki-record cases take `fuseki_store`, named in
    1.1, with `test_the_union_graph_names_read_no_more_than_the_dataset`, D-9); `tests/integration/store/sessions.py` (the annotation `FusekiStore` becomes `Store`).
    An adapter matter is not fixed here: the builder stops and the lead adds a task (design.md,
    error matrix, first row).
  - Keep: every case and its expectation.
  - Done when: each green under `oxigraph` (spec scenario "the services' queries on Oxigraph");
    any evaluation difference is back with the lead.

- [ ] 2.4 **The tenancy and api files on Oxigraph** (builder; after 2.2). · D-7 · RISK-3 · small 2
  - Run each with `uv run pytest <file> -k oxigraph`: under `tests/integration/tenancy/`
    `test_access_loading.py`, `test_application_data.py`, `test_iri_policy_guard.py`,
    `test_sweep.py`, `test_tenancy.py`, `test_tenant_dump.py`, `test_tenant_sweep.py`; under
    `tests/integration/api/` `test_listing.py`, `test_router.py`.
  - Files: `tests/integration/api/conftest.py` (the annotation). An adapter matter: as 2.3.
  - Done when: as 2.3.

- [ ] 2.5 **The catalogue files onto the shared `store`** (builder; after 2.2). · D-7 · small 10
  - Files: `tests/integration/store/test_catalogue.py`, `test_catalogue_search.py`: the local
    `store` fixture is removed.
  - Done when: both green under both ids.

- [ ] 2.6 **Lookup and transaction files onto the shared `store`** (builder; after 2.2). · D-7 ·
  small 10
  - Files: `tests/integration/store/test_catalogue_lookup.py`, `test_transaction.py`.
  - Done when: both green under both ids.

- [ ] 2.7 **Key and listing files onto the shared `store`** (builder; after 2.2). · D-7 · small 10
  - Files: `tests/integration/store/test_unique_keys.py`, `test_listing_queries_fuseki.py`
    (renamed `test_listing_queries.py`); `tests/audit/scenario-map.csv`, the renamed file's rows.
  - Done when: both green under both ids.

- [ ] 2.8 **Concurrent writers on both stores** (builder; after 2.2). · D-7 · INV-2 · small 20
  - Test first (integration) `tests/integration/store/test_session.py`: `RendezvousStore` forwards
    to any store and holds `update` at its barrier; its local fixture wraps the shared `store`.
  - Files: the test.
  - Keep: every case and its expectation.
  - Done when: the file green under both ids.

- [ ] 2.9 **Close (lead).** · DEC-15 · `make check-all`; `make test-containers` (both ids); review set,
  including each test on `fuseki_store` and why.
  - Done when: the gates green; review findings fixed or logged.

## 3. Stage 3: the public name, tenancy and the toy library on Oxigraph, and the docs (`feat/second-store-3`; after stage 2)

- [ ] 3.1 **The public name** (builder). · D-8 · small 4
  - Test first (unit) `tests/unit/package/test_public_surface.py` red for the new name; then
    `make refresh-surface` and review the diff: one added name.
  - Files: `rdf_persistence/__init__.py` (the lazy export table and the typing import, as
    `FusekiStore` at `:447` and `:562`), `public-surface.json` (generated).
  - Done when: `from rdf_persistence import OxigraphStore` works and the surface test is green.

- [ ] 3.2 **Tenants apart, deleted and swept on Oxigraph as a named store** (builder). · D-7 ·
  INV-1 · small 0
  - Test first (integration) `tests/integration/tenancy/test_oxigraph_tenants.py` (new), a world as
    in `test_tenant_stores.py` with Fuseki the default and `oxigraph` a named store: two tenants on
    Oxigraph each create, replace and load a graph, and neither session reads the other's
    aggregates, loaded graphs or registry; a deleted tenant's directory is gone and the other's
    kept; an orphan database with the service's prefix is dropped at start-up and the active
    tenant keeps its book.
  - Files: the test.
  - Done when: the test green.

- [ ] 3.3 **Restores across stores, and a hostile one** (builder; after 3.2). · D-7 · INV-1 ·
  small 0
  - Test first (integration) the same file: a tenant on Fuseki dumped and restored with
    `store="oxigraph"`, and a tenant on Oxigraph dumped and restored on Fuseki, each read back the
    same books; a restore whose drawn id names a database that already holds another tenant's
    data raises `Conflict`, leaves that database's quads unchanged and writes no record.
  - Files: `tests/integration/tenancy/test_oxigraph_tenants.py`.
  - Done when: the test green.

- [ ] 3.4 **The toy library end to end on Oxigraph** (builder; after 3.1). · D-7 · DEC-4 · small 10
  - Test first (e2e) `tests/e2e/test_library.py`: its `world` fixture parametrised over `fuseki`
    and `oxigraph`; `running_world` takes the store to build, defaulting to Fuseki.
  - Files: `tests/e2e/world.py`, `tests/e2e/test_library.py`.
  - Keep: Fuseki the default of `running_world`, so `tests/e2e/test_library_policy.py` and
    `tests/generator/e2e/test_generated_library_served.py` run unchanged.
  - Done when: every case of `test_library.py` green on both; the two other files green unedited.

- [ ] 3.5 **Docs: the building block** (builder). · D-1 · D-4 · small 0
  - Files: `docs/modules/ROOT/pages/architecture/index.adoc` (the adapter row at `:227`, the
    deferred row at `:334`, the port table at `:549`, the future list at `:563`: Oxigraph is
    built, embedded, a directory per database; GraphDB and the descriptor stay deferred, under
    `graphdb-store`). The page's `:page-checked:` moves.
  - Done when: `make check-docs` green.

- [ ] 3.6 **Docs: serving with Oxigraph** (builder; parallel with 3.5). · D-1 · D-5 · RISK-1 ·
  RISK-2 · RISK-4 · RISK-6 · RISK-10 · small 0
  - Files: `docs/modules/ROOT/pages/howto/serve.adoc` (wiring `OxigraphStore(root)`; one process
    per root; a client query past its time and `client_queries`; open stores are kept; backup is
    a tenant dump; the `<0.6` pin; Linux and macOS; outbound `SERVICE` and `LOAD`, D-11; the 128 KiB client text limit, D-17; a triple shared by several graphs counted once per graph, D-19, which the public name of task 3.1 waits for), `docs/modules/ROOT/pages/howto/tenant-stores.adoc`
    (Oxigraph as a named store beside Fuseki), `docs/modules/ROOT/pages/reference/telemetry.adoc`
    (`:52`, `oxigraph`). Each `:page-checked:` moves.
  - Done when: `make check-docs` green.

- [ ] 3.7 **The Python API reference** (builder; after 3.1). · D-8 · small 0
  - Run `make docs-reference`: `docs/modules/ROOT/partials/reference/python-api.adoc` is
    generated; no hand edit.
  - Done when: the regenerated page names `OxigraphStore`; `make check-docs` green.

- [ ] 3.8 **Close (lead).** · DEC-9 · `CHANGELOG.md` entry; `make check-all`; `make test-containers`;
  `make check-docs`; review set; the acceptance demo of the EPIC with the owner.
  - Done when: the gates green and the owner accepts the demo.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] 1.7 · [x] 1.8
- [x] 2.1 · [x] 2.2 · [ ] 2.3 · [ ] 2.4 · [ ] 2.5 · [ ] 2.6 · [ ] 2.7 · [ ] 2.8 · [ ] 2.9
- [ ] 3.1 · [ ] 3.2 · [ ] 3.3 · [ ] 3.4 · [ ] 3.5 · [ ] 3.6 · [ ] 3.7 · [ ] 3.8

## Verification

`make check-all` and `make test-containers` green at each stage close, every shared-fixture test
under the ids `fuseki` and `oxigraph`; `openspec validate second-store --strict`; the clarity gate
(`evidence/clarity-gate.md`); the owner's acceptance demo.
