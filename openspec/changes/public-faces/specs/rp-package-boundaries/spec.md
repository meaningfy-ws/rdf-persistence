## MODIFIED Requirements

### Requirement: Consumers use the public API only

Every name a consumer needs SHALL be exported from the top-level `rdf_persistence` package for the
library, from `rdf_persistence.api` for the service kit, and from `rdf_persistence.testkit` for
tests (`rdf_persistence_generation.testkit` for the tests of generated code); the public API page
SHALL list them.

#### Scenario: a name used by the toy library
- **WHEN** the toy library's end-to-end test imports anything from `rdf_persistence`
- **THEN** `testkit.assert_public_imports` finds only names of the library face, of the service
  face or of `rdf_persistence.testkit`

## ADDED Requirements

### Requirement: The service kit has its own face

A name defined under `rdf_persistence/api/` that a consumer uses SHALL be a name of
`rdf_persistence.api` and SHALL NOT be a name of `rdf_persistence`. Each face SHALL declare its
names once, and its lazy map, its `__all__` and its type-checking imports SHALL agree with that
declaration. Importing `rdf_persistence` SHALL NOT load the HTTP framework. No module of
`rdf_persistence/testkit/` SHALL import a module of `rdf_persistence.api`.

#### Scenario: a service name at the root
- **WHEN** a consumer reads `rdf_persistence.install_service`
- **THEN** it raises `AttributeError`, and `rdf_persistence.api.install_service` is the function

#### Scenario: the library alone
- **WHEN** `rdf_persistence` is imported in a fresh process
- **THEN** `fastapi` is not in `sys.modules`

#### Scenario: the testkit and the api
- **WHEN** the architecture check scans `rdf_persistence/testkit/`
- **THEN** it finds no import of `rdf_persistence.api`
