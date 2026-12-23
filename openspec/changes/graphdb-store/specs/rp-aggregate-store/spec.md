## ADDED Requirements

### Requirement: The GraphDB store passes the same contract

The GraphDB store adapter SHALL pass every case of the `Store` conformance suite, and every
integration test that runs on the shared store fixture, with the outcome the case has on Fuseki;
the toy library's end-to-end test SHALL pass with that adapter as the default store, each tenant in
a repository of its own.

#### Scenario: the conformance suite on GraphDB
- **GIVEN** GraphDB running in its test container
- **WHEN** the `Store` conformance suite runs against its adapter
- **THEN** every case passes with the same outcome as on Fuseki

#### Scenario: the services' queries on GraphDB
- **GIVEN** the integration tests that use the shared store fixture
- **WHEN** they run with GraphDB as that store
- **THEN** each passes with the same outcome as on Fuseki

#### Scenario: two writers on one version
- **GIVEN** two sessions on GraphDB that replace the same aggregate at the same version at the same moment
- **WHEN** both commit
- **THEN** exactly one commit applies and the other is refused as a conflict

#### Scenario: the toy library end to end
- **GIVEN** the toy library service wired to GraphDB as its default store
- **WHEN** the end-to-end test runs through the permission matrix
- **THEN** it passes as it does on Fuseki

### Requirement: Tenancy holds on the GraphDB store

With GraphDB wired as a named store beside Fuseki, tenants SHALL stay apart, the start-up sweep
SHALL drop only orphans, a tenant dumped from either store SHALL restore onto the other, and a
restore SHALL never write into a database another tenant holds.

#### Scenario: tenants stay apart
- **GIVEN** two tenants on GraphDB
- **WHEN** each stores books, a loaded graph and registry entries
- **THEN** neither tenant's session reads the other's aggregates, loaded graphs or registry

#### Scenario: the sweep on GraphDB
- **GIVEN** an active tenant and an orphan database, both on GraphDB
- **WHEN** the start-up sweep runs
- **THEN** the orphan is dropped and the active tenant keeps its data

#### Scenario: a tenant moves between the stores
- **GIVEN** a tenant with books on Fuseki, and another on GraphDB
- **WHEN** each is dumped and the dump is restored onto the other store
- **THEN** each new tenant reads back the same books

#### Scenario: a restore meets a database another tenant holds
- **GIVEN** a restore whose drawn tenant id names a GraphDB repository that holds another tenant's data
- **WHEN** the restore creates its database
- **THEN** it raises `Conflict`, that repository's quads are unchanged, and no access record is written

### Requirement: A store declares what it can do

Each store adapter, and the testkit's fake, SHALL declare a `StoreCapabilities` generated from
LinkML, stating `datasets`, `atomic_update_request`, `graph_store_put` and `dataset_quads`. The
conformance suite SHALL check that a store declares all four true.

#### Scenario: the declaration is part of the contract
- **GIVEN** an adapter whose descriptor states a capability false
- **WHEN** the conformance suite runs against it
- **THEN** the declaration case fails, naming the capability

### Requirement: A store lacking a capability is refused at start-up

Building a `Tenancy`, and so starting the service, SHALL refuse a wired store that declares any of
the four capabilities false or declares no descriptor, naming the store and the capability.

#### Scenario: a missing capability
- **GIVEN** a store whose descriptor states `atomic_update_request` false, wired as the default store
- **WHEN** the service starts
- **THEN** it refuses to start and the error names the store `default` and `atomic_update_request`

#### Scenario: a store with no descriptor
- **GIVEN** a named store that has no `capabilities` attribute
- **WHEN** a `Tenancy` is built with it
- **THEN** it is refused and the error names the store and `capabilities`
