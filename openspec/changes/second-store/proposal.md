<!-- Parents: openspec/specs/rp-aggregate-store; openspec/specs/rp-tenancy (dump and restore);
     openspec/specs/rp-testkit ("Adapters are tested against real containers"); architecture v1,
     docs/modules/ROOT/pages/architecture/index.adoc (building block "Second store (Oxigraph,
     Virtuoso) and a capability descriptor", deferred). Seeds: inputs/seed.md,
     inputs/reuse-rdflib-contrib.md, issue #1051. Questions and answers: inputs/qa.md. History:
     evidence/decisions-log.md. -->

# EPIC: A second store product behind a streaming Store port

**Golden-thread parent:** capabilities `rp-aggregate-store`, `rp-tenancy` and `rp-testkit`, the
deferred building block "Second store and a capability descriptor" of
`docs/modules/ROOT/pages/architecture/index.adoc`, and issue #1051 (stream the quads of a tenant
dump and restore). This EPIC is about **which product** a store is and **how a whole database
moves through the port**; **where** a tenant lives (several wired stores) is already built
(`tenant-stores`, archived).

**Starts after:** nothing open.

The change DEC-13 waited for is archived (2026-12-22): it added `query_within` to the port and to the
files stages 2 and 3 edit.

**Kind:** development

## Appetite

**LARGE** (seven stages, the first a spike; DEC-12). Two capabilities in one bet: the port streams
a whole database end to end (port, dump, restore), and a second adapter written once against that
streaming port, with a capability descriptor checked at start-up and its test container. The
conformance suite, the integration tests of the services' SPARQL, the tenancy proofs and the toy
end-to-end test run on both stores. Tenancy, the sweep and the IRIs do not change: the chosen
product keeps "a database per tenant" (DEC-6).

## Why

The `Store` port (`rdf_persistence/persistence/services/store.py`) assumes SPARQL 1.1, a Graph
Store `PUT`, dataset administration, whole-database N-Quads, and that one update request with
several operations applies all or nothing (the guarded commit, the multi-aggregate transaction and
the key guards rely on it). Its only adapter is Fuseki. A consumer whose operator runs another
product cannot use the toolkit, and nothing states what a store must offer.

The port also moves a whole database as one `bytes` value, and a restore parses, checks and
rewrites the tenant as one in-memory rdflib `Dataset` (`tenant_dump.py:110, 233`,
`tenant_restore.py:100-122`). A tenant's dump and restore therefore need memory in proportion to
the tenant (#1051). A second adapter written against that port would have to be rewritten when the
port streams; the owner chose to do both here (DEC-12).

## Solution outline

A consumer wires the GraphDB adapter in its composition root, instead of Fuseki or beside it as a
named store, and gets the same behaviour, proven by the same conformance suite, the integration
tests of the services' SPARQL, the tenancy tests and the toy end-to-end test. Every adapter
declares a capability descriptor; when a `Tenancy` is built (so at every service start-up) each
wired store's descriptor is checked, and the service refuses to start, naming the store and the
missing capability, rather than weaken tenant isolation or atomic commits.

A whole database moves through the port as a stream of N-Quads chunks: a dump spools the store's
export to a temporary file and adds it to the archive from there; a restore of a dump at the
service's running versions reads the archive's quads twice from a temporary file, checks them in
the first pass holding only small graphs, and streams them to the new database in one request in
the second.

```python
store = GraphDbStore(url, user, password)   # repositories play the role of databases
store.capabilities                          # StoreCapabilities(datasets=True, atomic_update_request=True, ...)
async for chunk in store.export_quad_stream(name): ...   # N-Quads, one chunk at a time
install_service(app, ..., store=store)      # refuses to start if a required capability is false
```

**Success measure.** Inputs, run with `make test-containers` on GraphDB and on Fuseki: the `Store`
conformance suite (`rdf_persistence/testkit/store_conformance.py`); every integration test that
uses the shared `store` fixture of `tests/integration/conftest.py`, which then runs on both stores
(DEC-15; it covers the outbox's property paths, sub-select and date comparison, the sweep's
`NOT EXISTS`, the migration steps' `STRUUID`, the listing's `COALESCE`, the search's language
filter and `NOW()`); the tenancy proofs of stage 7; the toy library's end-to-end test
(`tests/e2e/test_library.py`). Baseline: these pass on Fuseki today; the dump holds the whole
export as `bytes` and the restore one whole `Dataset`. Target: every case passes on both stores
with the outcome it has on Fuseki today; a store declaring any required capability false stops the
start-up with a message naming store and capability; a dump and a restore at the running versions
pass the tenant's quads through the port in more than one chunk, and the restore never builds the
tenant's whole `Dataset`. Not allowed as a way to reach it: skipping, marking `xfail` or loosening
a conformance case or a behaviour assertion for GraphDB; a branch on the store product in
`services` or `domain`; changing an expected outcome on Fuseki; mapping tenants into one
repository; a second required-capability set for one product; collecting a stream whole in the
library outside the older-version path the owner rules on (`design.md` OQ-1).

**Demo.** The owner runs `uv run pytest tests/integration/store/test_store_conformance.py` and
`uv run pytest tests/e2e/test_library.py` (containers up) and sees each case pass under the ids
`fuseki` and `graphdb`; reads one unit test that builds a service on a store declaring
`atomic_update_request` false and shows the refusal message; and reads one unit test in which a
restore imports a tenant in several chunks while the whole-`Dataset` reader is made to fail if
called.

## Key decisions

- **DEC-1** The port stays in `persistence/services`, adapters in `persistence/adapters`,
  independent of `entrypoints` (PD-1). Because: the layers. So: services build all SPARQL through
  `core/domain/sparql.py`; an adapter forwards it and builds none (PD-3).
- **DEC-2** Adapters are tested against their real container; the testkit's `Store` conformance
  suite is the contract, and a divergence from the fake is a bug in the fake (archived DEC-4;
  PD-16).
- **DEC-3** The capability descriptor is a LinkML class (`StoreCapabilities`), generated and read
  through its model (D-13; PD-24; AGENTS.md principle 2).
- **DEC-4** Fuseki stays supported and stays the default in the toy library's tests.
- **DEC-5** GraphDB first (leader's choice 2026-11-12, **confirmed by the developer 2026-11-13**:
  "second store yes"). Because: its repositories are expected to map one to one onto the toolkit's
  databases, created and deleted over its REST API, and it is expected to implement SPARQL 1.1
  Update and the Graph Store protocol and run as a server in a container; GraphDB Free is accepted
  although it is not open source. So: the PLAN's first stage is a spike on the container
  (`tasks.md` 1.2, points S-1 to S-11). If any pass-or-fail point fails, the EPIC stops and returns
  to the developer with Oxigraph (one tenant per server) as the alternative. Not: Oxigraph first
  (no datasets); Tentris first (no dataset administration; SPARQL Update to confirm).
- **DEC-6** No mapping of tenants onto a single-dataset store. A store must offer datasets; one
  that does not is refused at start-up (DEC-7). Not: a graph prefix per tenant (isolation by query
  discipline only), a server process per tenant (operations, not a library concern), one tenant per
  deployment (a special mode of every service).
- **DEC-7** The descriptor states four capabilities, all **required**: `datasets` (create, drop,
  list), `atomic_update_request` (one update request with several operations applies all or none),
  `graph_store_put`, `dataset_quads` (whole-database N-Quads export and import, streamed). The
  services never adapt; they refuse. Not: optional flags with fallback code paths (two behaviours
  to test, no store needing them).
- **DEC-8** Declared statically by the adapter (a `capabilities` attribute holding the generated
  model), never probed at start-up; the conformance suite proves every capability an adapter claims.
  Not: probing (writes to a live store at every start).
- **DEC-9** Server only; no embedded store. Because: the toolkit's stores are shared by services;
  an embedded store is a test convenience the fake already gives.
- **DEC-10** Schema migrations, the multi-aggregate transaction and the key guards are built and
  run through the port (`schema-migrations`, `atomic-commit`, `cross-aggregate-unique-keys`, all
  archived). So: they run on any store that passes the conformance suite and the integration tests
  of DEC-15; this EPIC changes none of them.
- **DEC-11** Several wired stores are built (`tenant-stores`, archived): `checked_stores` checks the
  wiring once per `Tenancy`. So: each wired store carries its own descriptor, and the check runs per
  store, the default one included.
- **DEC-12** Stream end to end (#1051; owner, 2026-12-22, option b). The port exports a database as
  an async iterator of N-Quads chunks and imports one from an async iterable of chunks, in one
  request each; the dump and the restore stream through temporary files. Because: a tenant's dump
  and restore must not need memory in proportion to the tenant, and the GraphDB adapter should be
  written once, against the streaming port. So: appetite LARGE; the streaming port lands before the
  GraphDB adapter (stages 3 and 4 before 5); `Closes #1051` is stage 4's. What must still be held,
  and the one path that cannot stream without a behaviour change (a dump at an older schema
  version), are in `design.md` D-9 and OQ-1. Not: the port alone (no memory gain); #1051 as a
  change of its own (the adapter written twice).
- **DEC-13** Starts after `gated-sparql-graphql` is archived (owner, 2026-12-22). Because: it adds
  `query_within` to the port, the wrappers and the fake, which this EPIC edits, and the GraphDB
  adapter inherits it.
- **DEC-14** The GraphDB adapter is our own httpx subclass of `SparqlProtocolStore` (owner,
  2026-12-22). Because: ADR-001, "a second store reuses the first half". Not: rdflib's GraphDB or
  RDF4J clients (no comparison is made).
- **DEC-15** The services' SPARQL is proven on GraphDB, not only the port (plan attack, 2026-12-22).
  Because: the conformance suite does not exercise the services' wider SPARQL, all of it is
  tested on Fuseki only, and an adapter cannot fix a difference in evaluation (DEC-1). So: the
  integration lane's shared `store` fixture runs every test that uses it on both stores, and the
  integration files that build their own `FusekiStore` move onto that fixture (`design.md` D-6).
  Not: a promise about the port contract only.

## Rabbit-holes

- **Dialect and term differences.** GraphDB may normalise literals or answer `ASK`, blank nodes or
  dates differently. A difference in what the adapter controls (status, media type, admin, request
  form) is fixed in the adapter. A difference in how a query is evaluated cannot be (DEC-1): the
  EPIC stops and returns to the owner (RISK-2).
- **Repository configuration.** Creating a repository needs a configuration document; keep one
  fixed configuration in the adapter, naming a ruleset that adds no inferred statements (S-11), no
  per-tenant tuning.
- **Licence.** GraphDB Free is free of charge but not open source; the adapter talks HTTP only and
  adds no dependency. The spike records what the licence allows.
- **Blank nodes in a stream.** A blank node label is scoped to one document. A stream cut into
  chunks or parsed in batches must keep one node one node: one import request per database, and
  one label scope across the batches of a parse (D-8, D-9).

## No-gos

- More than one second product in this EPIC (Oxigraph, Tentris later, each its own change).
- Graph-prefix tenancy, a process per tenant, or a one-tenant mode.
- Optional capabilities with fallback behaviour.
- Moving data between stores beyond dump and restore (tenant-stores places).
- Store-specific features (full-text, reasoning) through the port.
- Changing the Fuseki adapter's observable behaviour, except the quads members' names and types
  (DEC-12).
- An embedded store.
- A container job in CI (containers run locally, `ci.yaml:10-11`).
- Streaming the blobs of a dump (each is already read and written one at a time).
- Any consumer term, model or code.

---

## What Changes

- `rdf_persistence/model/technical/persistence/rp_persistence_adapters.yaml`: `StoreCapabilities`
  and, if the spike finds a JSON list answer, GraphDB's repository list; regenerated code.
- `rdf_persistence/persistence/services/store.py`: `capabilities` on the port and its wrappers;
  `export_quad_stream` and `import_quad_stream` replace `export_quads` and `import_quads`.
- `rdf_persistence/persistence/adapters/sparql_protocol.py`, `fuseki.py`: the streamed requests.
- `rdf_persistence/persistence/adapters/graphdb.py` (new): the GraphDB adapter, exported at the top
  of the package.
- `rdf_persistence/tenancy/services/store_wiring.py`: the start-up refusal.
- `rdf_persistence/tenancy/services/tenant_dump.py`, `tenant_restore.py`, `tenant_archive.py`,
  `tenant_move.py`: the dump and the restore stream through temporary files.
- `rdf_persistence/testkit/fake_store.py`, `store_conformance.py`, `quads.py` (new),
  `containers/`: the fake streams, the suite checks the declaration and blank nodes across chunks,
  read and write helpers for tests, the GraphDB container and fixture.
- `tests/integration/`: the shared `store` fixture runs on both stores.
- `docs/`: the building block moves from deferred to built; serving with GraphDB.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: the streamed N-Quads export and import (MODIFIED); the second adapter, the
  capability descriptor and the start-up refusal (ADDED).
- `rp-tenancy`: dump and restore stream (ADDED requirement; "Dump and restore keep the service
  answering" MODIFIED for the temporary files).
- `rp-testkit`: GraphDB among the containers, and the integration tests on both stores (MODIFIED).

## Impact

- **BREAKING** for a consumer's own `Store`: it must declare `capabilities`, or the service refuses
  to start; and it must offer `export_quad_stream` and `import_quad_stream` in place of
  `export_quads` and `import_quads`.
- **BREAKING** for a caller of `export_quads` or `import_quads`: they are removed from the port and
  its adapters (task 1.1 records which public faces name them, and `Tenancy.restore`).
- A dump and a restore need free space in the temporary directory, about the size of the tenant's
  N-Quads (D-9).
- `make test-containers` starts GraphDB as well and runs the integration tests that use the shared
  `store` fixture twice.
