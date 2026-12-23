## ADDED Requirements

### Requirement: The Oxigraph store passes the same contract

The Oxigraph store adapter SHALL pass every case of the `Store` conformance suite, and every
integration test that runs on the shared store fixture, with the outcome the case has on Fuseki;
the toy library's end-to-end test SHALL pass with that adapter as the default store. The adapter
SHALL use the embedded `pyoxigraph` library and need no store server. One difference from Fuseki is
accepted: in a client query over several graphs, a triple that more than one of them holds is
answered once per graph, so a count over it is larger than on Fuseki.

#### Scenario: the conformance suite on Oxigraph
- **GIVEN** an Oxigraph store on an empty directory, and no container running
- **WHEN** the `Store` conformance suite runs against its adapter
- **THEN** every case passes with the same outcome as on Fuseki

#### Scenario: the services' queries on Oxigraph
- **GIVEN** the integration tests that use the shared store fixture
- **WHEN** they run with Oxigraph as that store
- **THEN** each passes with the same outcome as on Fuseki

#### Scenario: two writers on one version
- **GIVEN** two sessions on Oxigraph that replace the same aggregate at the same version at the same moment
- **WHEN** both commit
- **THEN** exactly one commit applies and the other is refused as a conflict

#### Scenario: a client query past its time
- **GIVEN** a database on Oxigraph and a client query that needs longer than one second
- **WHEN** it is run with a time limit of one second
- **THEN** it is refused as past its time within three seconds
- **AND** a later client query on the same store is answered

#### Scenario: the toy library end to end
- **GIVEN** the toy library service wired to Oxigraph as its default store
- **WHEN** the end-to-end test runs through the permission matrix
- **THEN** it passes as it does on Fuseki

### Requirement: An Oxigraph database is a directory

The Oxigraph store adapter SHALL keep each database as one embedded store in a directory of its
own under the adapter's root, named by the database. It SHALL refuse a database name that is not a
single plain directory name, SHALL list a database only while its directory is whole, and SHALL
answer `StoreUnavailable` when another process holds a database's directory.

#### Scenario: a name that would leave the root
- **WHEN** a database named `../outside` is created
- **THEN** the store raises `ValueError` and no directory is made outside or inside the root

#### Scenario: the data outlives the process
- **GIVEN** a database with a named graph, written through one adapter object that is then closed
- **WHEN** a new adapter object is opened on the same root
- **THEN** the database is listed and the graph reads back the same

#### Scenario: a second process on the same directory
- **GIVEN** a database opened by one process
- **WHEN** a second process queries the same database through its own adapter
- **THEN** the second raises `StoreUnavailable`, naming the directory

#### Scenario: a dropped database is not listed
- **GIVEN** a database dropped while a query on it is still running
- **WHEN** the databases are listed
- **THEN** the dropped one is absent, and creating a database of the same name succeeds

### Requirement: Tenancy holds on the Oxigraph store

With Oxigraph wired as a named store beside Fuseki, tenants SHALL stay apart, the start-up sweep
SHALL drop only orphans, a tenant dumped from either store SHALL restore onto the other, and a
restore SHALL never write into a database another tenant holds.

#### Scenario: tenants stay apart
- **GIVEN** two tenants on Oxigraph
- **WHEN** each stores books, a loaded graph and registry entries
- **THEN** neither tenant's session reads the other's aggregates, loaded graphs or registry

#### Scenario: the sweep on Oxigraph
- **GIVEN** an active tenant and an orphan database, both on Oxigraph
- **WHEN** the start-up sweep runs
- **THEN** the orphan is dropped and the active tenant keeps its data

#### Scenario: a tenant moves between the stores
- **GIVEN** a tenant with books on Fuseki, and another on Oxigraph
- **WHEN** each is dumped and the dump is restored onto the other store
- **THEN** each new tenant reads back the same books

#### Scenario: a restore meets a database another tenant holds
- **GIVEN** a restore whose drawn tenant id names an Oxigraph database that holds another tenant's data
- **WHEN** the restore creates its database
- **THEN** it raises `Conflict`, that database's quads are unchanged, and no access record is written
