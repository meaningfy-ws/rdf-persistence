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

### Requirement: The public names survive the move, the old deep paths do not

Every name exported from `rdf_persistence` SHALL stay the same object through the move, except
`mint_aggregate_iri`, which SHALL be removed. The old deep paths `rdf_persistence.domain.base` and
`rdf_persistence.adapters.fuseki` SHALL be removed in the release that moves the themes, with no
deprecation period (D-26); a consumer's generated code SHALL import `RpModel` from
`rdf_persistence`, and its freshness check SHALL ask it to regenerate once.

#### Scenario: a consumer's generated code before it regenerates
- **GIVEN** a consumer module with `from rdf_persistence.domain.base import RpModel`
- **WHEN** it is imported in the release that moves the themes
- **THEN** it fails with `ModuleNotFoundError`, and the consumer's freshness check names its generated code as stale

#### Scenario: the public names
- **WHEN** a consumer imports `FusekiStore` and `Tenancy` from `rdf_persistence`, and `ServiceKit`
  from `rdf_persistence.api`
- **THEN** it gets the same classes as before the move, with no warning

### Requirement: The generator imports the library only across its interface

The `rdf_persistence_generation` package SHALL import from `rdf_persistence` only: generated
models, their base and exceptions; the reading modules, loaders and (from its `testkit/` only)
conformance modules named in `library_interface.py`. Only the facade readers named there SHALL
import either face, `rdf_persistence` or `rdf_persistence.api`, and they SHALL use only names the
faces' `__all__` list. A unit test SHALL fail naming the file, line and module of any other
import at any depth, a module the interface names that does not exist, and a facade reader's
name neither `__all__` lists.

#### Scenario: an import outside the interface
- **GIVEN** a generator check module that imports `rdf_persistence.persistence.services.session`
  inside a function
- **WHEN** the unit tests run
- **THEN** the boundary test fails naming the file, the line and
  `rdf_persistence.persistence.services.session`

#### Scenario: the conformance testkit
- **GIVEN** `rdf_persistence_generation/testkit/conformance.py` importing the server's document
  reader named in the interface's testkit list
- **WHEN** the unit tests run
- **THEN** the boundary test passes, and the same import from `rdf_persistence_generation/checks/`
  fails

#### Scenario: a renamed library module
- **GIVEN** the interface names `rdf_persistence.schema.services.vocabulary` and the module is
  renamed
- **WHEN** the unit tests run
- **THEN** the boundary test fails naming the missing module

#### Scenario: a facade reader reads the service face
- **GIVEN** `rdf_persistence_generation/technical_checks.py`, a facade reader, imports
  `rdf_persistence.api` and reads its `__all__`
- **WHEN** the unit tests run
- **THEN** the boundary test passes, and the same import from any other generator module fails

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
