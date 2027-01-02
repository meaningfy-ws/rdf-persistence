<!-- Parents: openspec/specs/rp-aggregate-store; openspec/specs/rp-testkit ("Adapters are tested
     against real containers"); architecture v1, docs/modules/ROOT/pages/architecture/index.adoc
     (building block "Second store (Oxigraph, Virtuoso) and a capability descriptor", deferred).
     Seeds and questions: inputs/qa-oxigraph.md (this shape), inputs/qa.md, inputs/seed.md,
     inputs/reuse-rdflib-contrib.md. History: evidence/decisions-log.md. -->

# EPIC: Oxigraph, embedded, as the second store

**Parked:** 2027-01-02. Resumes when the owner un-parks it; GraphDB comes first (owner,
2027-01-02). Stage 1 is delivered and stays in `develop`.

**Golden-thread parent:** capabilities `rp-aggregate-store` and `rp-testkit`, and the deferred
building block "Second store and a capability descriptor" of
`docs/modules/ROOT/pages/architecture/index.adoc`. This EPIC is about **which product** a store
is; **where** a tenant lives (several wired stores) is already built (`tenant-stores`, archived).

**Starts after:** none.

**Kind:** development

## Appetite

**MEDIUM** (three stages). One new adapter in the existing structure, with its tests and docs: the
`Store` port, the services, tenancy, the sweep and the IRIs do not change. The conformance suite,
the integration tests of the services' SPARQL, the tenancy proofs and the toy end-to-end test run
on both stores.

## Why

The `Store` port (`rdf_persistence/persistence/services/store.py`) has one adapter, Fuseki, a
server the operator must run. A consumer that wants no store server (a small deployment, a
desktop tool, a test suite without containers) cannot use the toolkit, and nothing proves that the
services' SPARQL runs on anything but Jena. Oxigraph ships as a Python library, `pyoxigraph`, that
keeps a store in a directory inside the service's own process; every install of the toolkit has it
already, through `linkml-runtime`.

## Kind

`development`: it adds one new adapter in the existing structure, with its tests and docs.

## Solution outline

A consumer wires `OxigraphStore(root)` in its composition root, instead of Fuseki or beside it as
a named store, and gets the same behaviour, proven by the same conformance suite, the integration
tests of the services' SPARQL, the tenancy tests and the toy end-to-end test. Each database is one
directory under `root`, holding one embedded store; no server runs.

```python
async with OxigraphStore(Path("/var/lib/service/stores")) as store:   # one directory per database
    install_service(app, ..., store=store)
```

**Success measure.** Inputs, run with `make test-containers`: the `Store` conformance suite
(`rdf_persistence/testkit/store_conformance.py`); every integration test that uses the shared
`store` fixture of `tests/integration/conftest.py`, which then runs on both stores (DEC-15; it
covers the outbox's property paths, sub-select and date comparison, the sweep's `NOT EXISTS`, the
migration steps' `STRUUID`, the listing's `COALESCE`, the search's language filter and `NOW()`);
the tenancy proofs of stage 3; the toy library's end-to-end test (`tests/e2e/test_library.py`).
Baseline: these pass on Fuseki only. Target: every case passes under the ids `fuseki` and
`oxigraph` with the outcome it has on Fuseki today. Not allowed as a way to reach it: skipping,
marking `xfail` or loosening a conformance case or a behaviour assertion for Oxigraph; a branch on
the store product in `services` or `domain`; changing an expected outcome on Fuseki; mapping
tenants into one store. A test that asserts Fuseki's own HTTP answers stays on Fuseki; `design.md`
D-7 lists each.

**Demo.** The owner runs `uv run pytest tests/integration/store/test_store_conformance.py` and
`uv run pytest tests/e2e/test_library.py` (containers up) and sees each case pass under the ids
`fuseki` and `oxigraph`; then runs the conformance file with `-k oxigraph` with the containers
down and sees it pass without them.

## Key decisions

Retired ids (DEC-3, DEC-5, DEC-7, DEC-8, DEC-12, DEC-13, DEC-14) moved with their subject to
`graphdb-store` or `streamed-dump-restore`; `evidence/decisions-log.md` says which.

- **DEC-1** The port stays in `persistence/services`, adapters in `persistence/adapters`,
  independent of `entrypoints` (PD-1). Because: the layers. So: services build all SPARQL through
  `core/domain/sparql.py`; an adapter forwards it and builds none (PD-3), with the one exception
  of DEC-18.
- **DEC-2** The testkit's `Store` conformance suite is the contract, run against the real store,
  and a divergence from the fake is a bug in the fake (archived DEC-4; PD-16). For Oxigraph the
  real store is the embedded one on a temporary directory; it needs no container.
- **DEC-4** Fuseki stays supported and stays the default in the toy library's tests.
- **DEC-6** A database is a directory. Each database is one embedded store in its own directory
  under the adapter's root (owner, 2026-12-22, A-1). Because: Oxigraph has no
  datasets, and a directory per database keeps "a database per tenant" with isolation by
  construction. Not: a graph prefix per tenant (isolation by query discipline only), a server
  process per tenant (operations, not a library concern), one tenant per deployment (a special
  mode of every service).
- **DEC-9** Oxigraph is the next second store, and GraphDB work is parked (owner, 2026-12-22). The
  embedded `pyoxigraph` implementation is used where it is possible and makes sense; a server is
  used only where it is not, with the reason recorded. It is possible for every member of the
  port, so no Oxigraph server appears in this EPIC.
- **DEC-10** Schema migrations, the multi-aggregate transaction and the key guards are built and
  run through the port (`schema-migrations`, `atomic-commit`, `cross-aggregate-unique-keys`, all
  archived). So: they run on any store that passes the conformance suite and the integration tests
  of DEC-15; this EPIC changes none of them.
- **DEC-11** Several wired stores are built (`tenant-stores`, archived). So: `OxigraphStore` can be
  the default store or a named store beside Fuseki, and a tenant moves between them by dump and
  restore.
- **DEC-15** The services' SPARQL is proven on Oxigraph, not only the port. Because: the
  conformance suite does not exercise the services' wider SPARQL, all of it is tested on Fuseki
  only, and an adapter cannot fix a difference in evaluation (DEC-1). So: the integration lane's
  shared `store` fixture runs every test that uses it on both stores, and the integration files
  that build their own `FusekiStore` move onto that fixture (`design.md` D-7).
- **DEC-16** One service process per root directory (owner, 2026-12-22, A-6). Because: an embedded store is
  locked by the process that opens it. So: a second worker or replica on the same directory is
  refused with `StoreUnavailable`; a deployment that needs several processes uses Fuseki. Not: an
  Oxigraph server to share the directory (DEC-9: recorded as the reason a server would be needed,
  and outside this EPIC).
- **DEC-17** `query_within`'s time limit is best effort on Oxigraph (owner, 2026-12-22, A-4). Because:
  `pyoxigraph` 0.5.13 has no timeout and no way to cancel a running query. So: the caller is
  refused at the limit, the query may run on in its thread, and at most a fixed number of client
  queries run at once (`design.md` D-5, RISK-2). Not: refusing `query_within` on Oxigraph (the
  gated SPARQL surface would be Fuseki only, and the store would need the capability descriptor);
  a process per query.
- **DEC-18** `put_graph` on Oxigraph is one update request written by the adapter (owner, 2026-12-22, A-7).
  Because: the library offers no other atomic replace of a graph. So: the text is built with
  `core/domain/sparql.py`, never by concatenating input.
- **DEC-19** `pyoxigraph` becomes a declared dependency, `>=0.5.13,<0.6` (owner, 2026-12-22, A-5). Because:
  it is installed already through `linkml-runtime==1.12.1`, so declaring it adds no package and
  an extra would guard nothing. Not: an extra `rdf-persistence[oxigraph]`.
- **DEC-20** No capability descriptor and no streaming in this EPIC (owner, 2026-12-22, A-2, A-3). Because:
  Fuseki and Oxigraph would declare the same capabilities, so the descriptor would refuse nothing
  here; streaming (#1051) is a change to the port that no store choice needs. So: the descriptor
  is `graphdb-store`'s, streaming is `streamed-dump-restore`'s, both parked; the port keeps
  `export_quads` and `import_quads` as they are.

## Rabbit-holes

- **A query evaluated differently.** Oxigraph may order, compare or type a value differently from
  Jena. A difference in what the adapter controls (the error raised, the media type, the result's
  form) is fixed in the adapter. A difference in how a query is evaluated cannot be (DEC-1): the
  stage stops and the lead returns to the owner (RISK-3). Rewriting the services' SPARQL is not in
  this EPIC.
- **Stopping a runaway query.** Do not build a process pool or a watchdog; DEC-17 is the whole
  answer here.
- **Closing a store.** The library has no `close()`; a store is released when its object is
  collected. Keep one object per database and drop it on purpose; no cache eviction.
- **Performance.** No benchmark is part of this EPIC; the perf tier stays on Fuseki.

## No-gos

- GraphDB, or any other product (each its own change).
- An Oxigraph server, a graph prefix per tenant, a process per tenant, a one-tenant mode.
- A capability descriptor; streaming of dump and restore (DEC-20).
- Any change to the `Store` port, the services' SPARQL or the Fuseki adapter's behaviour.
- An in-memory mode of the adapter (the testkit's fake is the in-memory store).
- Replacing the testkit's fake with Oxigraph.
- Backup, compaction or tuning of the embedded store through the port.
- A CI job for the integration lane (it runs locally, `ci.yaml:10-11`).
- Any consumer term, model or code.

---

## What Changes

- `rdf_persistence/persistence/adapters/oxigraph.py` (new): `OxigraphStore`, exported at the top
  of the package through the lazy export table.
- `pyproject.toml`, `uv.lock`: `pyoxigraph` declared.
- `tests/integration/`: the shared `store` fixture runs on both stores; seven files with their own
  `FusekiStore` move onto it.
- `tests/e2e/world.py`, `tests/e2e/test_library.py`: the toy library end to end on both stores.
- `docs/`: the building block moves from deferred to built; serving with Oxigraph and its limits.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: the second adapter passes the same contract; tenancy holds on it; a
  database is a directory (ADDED).
- `rp-testkit`: the integration tests on the shared store fixture run on both stores (MODIFIED).

## Impact

- No breaking change: the port, the Fuseki adapter and every public face keep their form.
- `pyoxigraph` appears in the package's declared dependencies; no install changes.
- `make test-containers` runs the integration tests that use the shared `store` fixture twice.
- A service on `OxigraphStore` runs as one process (DEC-16), and a client query past its time may
  keep a thread busy until it ends (DEC-17).
