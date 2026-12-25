<!-- Parents: openspec/specs/rp-aggregate-store; openspec/specs/rp-testkit ("Adapters are tested
     against real containers"); architecture v1, docs/modules/ROOT/pages/architecture/index.adoc
     (building block "Second store and a capability descriptor"). Seeds: inputs/seed.md, which
     points to the inputs of `second-store`. History: evidence/decisions-log.md. -->

# EPIC: GraphDB as a store, with a capability descriptor

**Parked:** 2026-12-22. Resumes when the owner un-parks it; the GraphDB trial licence is expected
first (owner, 2026-12-22).

**Golden-thread parent:** capabilities `rp-aggregate-store` and `rp-testkit`, and the building
block "Second store and a capability descriptor" of
`docs/modules/ROOT/pages/architecture/index.adoc`.

**Starts after:** `second-store` archived; `streamed-dump-restore` archived (DEC-6).

**Kind:** development

## Appetite

**MEDIUM** (planner's estimate; set again when the PLAN is re-derived). One more adapter, its test
container and a capability descriptor checked at start-up; the shared `store` fixture that
`second-store` makes run on two stores gains a third.

## Why

An operator who runs GraphDB cannot use the toolkit: the `Store` port has adapters for Fuseki and,
after `second-store`, embedded Oxigraph only. The company has a partnership with the vendor and
expects a trial licence (owner, 2026-12-22). In one published comparison (T. Garg, University of
Freiburg, 2025) GraphDB 11.0.0 answered faster than Jena 5.5.0 on all eight read-only benchmarks.
Nothing states what a store must offer, so a consumer's own store that lacks atomic update
requests would be served as if it had them.

## Kind

`development`: it adds one more store adapter, its test container and a capability descriptor.

## Solution outline

A consumer wires the GraphDB adapter in its composition root, instead of another store or beside
it as a named store, and gets the same behaviour, proven by the same conformance suite, the
integration tests of the services' SPARQL, the tenancy tests and the toy end-to-end test. Every
adapter declares a capability descriptor; when a `Tenancy` is built each wired store's descriptor
is checked, and the service refuses to start, naming the store and the missing capability.

**Success measure.** Inputs, run with `make test-containers`: the `Store` conformance suite; every
integration test on the shared `store` fixture; the tenancy proofs; the toy library's end-to-end
test. Baseline: these pass on Fuseki and Oxigraph when this EPIC starts. Target: every case passes
under the id `graphdb` with the outcome it has on Fuseki; a store declaring any required
capability false stops the start-up with a message naming store and capability. Not allowed as a
way to reach it: skipping, marking `xfail` or loosening a case for GraphDB; a branch on the store
product in `services` or `domain`; changing an expected outcome on another store; mapping tenants
into one repository.

**Demo.** The owner runs the conformance file and `tests/e2e/test_library.py` with the containers
up and sees each case pass under the id `graphdb`; and reads one unit test that builds a service
on a store declaring `atomic_update_request` false and shows the refusal message.

## Key decisions

Carried from `second-store` as it was gated on 2026-12-22 (its old ids in brackets).

- **DEC-1** GraphDB is the product (old DEC-5; developer, 2026-11-13: "second store yes").
  Because: its repositories are expected to map one to one onto the toolkit's databases, created
  and deleted over its REST API. The spike on the container has been run (2026-12-22,
  `ontotext/graphdb:10.8.14`, `evidence/spike.md`): the mapping holds and ten points pass, two
  fail (Rabbit-holes). So: the PLAN's first stage starts from those results and settles the two
  failed points with the owner before any adapter code; it does not repeat the points that pass.
- **DEC-2** The adapter is our own httpx subclass of `SparqlProtocolStore` (old DEC-14; owner,
  2026-12-22). Because: ADR-001, "a second store reuses the first half". Not: rdflib's GraphDB or
  RDF4J clients.
- **DEC-3** The capability descriptor is a LinkML class (`StoreCapabilities`), generated and read
  through its model (old DEC-3; PD-24).
- **DEC-4** The descriptor states four capabilities, all required: `datasets`,
  `atomic_update_request`, `graph_store_put`, `dataset_quads` (old DEC-7). The services never
  adapt; they refuse. Not: optional flags with fallback code paths.
- **DEC-5** Declared statically by the adapter, never probed at start-up; the conformance suite
  proves every capability an adapter claims (old DEC-8).
- **DEC-6** The adapter is written once, against the streaming port (old DEC-12; owner,
  2026-12-22). So: this EPIC starts after `streamed-dump-restore` is archived. The owner may
  lift this on resume.
- **DEC-7** The port, the layers and the conformance suite as contract are as in `second-store`
  DEC-1 and DEC-2; the services' SPARQL is proven on GraphDB through the shared `store` fixture
  (`second-store` DEC-15).

## Rabbit-holes

- **Dialect and term differences.** A difference in how a query is evaluated cannot be fixed in an
  adapter: the EPIC stops and returns to the owner. The spike found one (S-6): in the migration's
  rotation update `STRUUID()` gives every graph the same token on GraphDB, a fresh one on Fuseki.
  A rewrite of the service's text (`CONCAT(STRUUID(), …)`) gave distinct tokens on both stores;
  the test suite was not run with it. Whether to take the rewrite is open, the owner's.
- **A timed-out answer that looks complete** (spike S-7). Once an answer has started, GraphDB's
  timeout ends it as a 200 with a well-formed, partial result; the repository setting that should
  turn this into an error changed nothing. A clock in the adapter was tried in a re-spike that was
  stopped unfinished, during which GraphDB once stopped answering every query (cause unknown).
  Open, the owner's.
- **Repository configuration.** One fixed configuration in the adapter, naming a ruleset that adds
  no inferred statements; no per-tenant tuning.
- **Licence.** The adapter talks HTTP only and adds no dependency. The spike read the licence of
  the free edition (S-8): non-production use only (development, staging, testing), so local
  container test runs are allowed and a consumer cannot serve production on it; two concurrent
  queries, one core; from 11.0 the free edition needs a requested licence. What the trial licence
  allows is read when it arrives.

## No-gos

- Any other product in this EPIC.
- Graph-prefix tenancy, a process per tenant, or a one-tenant mode.
- Optional capabilities with fallback behaviour.
- Store-specific features (full-text, reasoning) through the port.
- Changing another adapter's observable behaviour.
- A container job in CI.
- Any consumer term, model or code.

---

## What Changes

- `rdf_persistence/persistence/adapters/graphdb.py` (new): the GraphDB adapter.
- `rdf_persistence/model/technical/persistence/rp_persistence_adapters.yaml`: `StoreCapabilities`;
  regenerated code.
- `rdf_persistence/persistence/services/store.py`, the adapters and the testkit's fake:
  `capabilities`.
- `rdf_persistence/tenancy/services/store_wiring.py`: the start-up refusal.
- `rdf_persistence/testkit/containers/`: the GraphDB container and fixture.
- `tests/integration/`, `tests/e2e/`: the id `graphdb`.
- `docs/`: serving with GraphDB.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: the GraphDB adapter, the capability descriptor and the start-up refusal
  (ADDED).
- `rp-testkit`: GraphDB among the containers (MODIFIED).

## Impact

- **BREAKING** for a consumer's own `Store`: it must declare `capabilities`, or the service refuses
  to start.
- `make test-containers` starts GraphDB as well.
