## ADDED Requirements

### Requirement: The generator imports the library only across its interface

The `rdf_persistence_generation` package SHALL import from `rdf_persistence` only: generated
models and their base and exceptions; the modules of the reading interface named in
`rdf_persistence_generation/library_interface.py`; the loaders named there of the files the
generator writes or reads beside a schema; and, from `rdf_persistence_generation/testkit/` only,
the modules named there for conformance tests. It SHALL NOT import the `rdf_persistence` facade
itself, except from the modules the interface names as facade readers, which use `__all__` and the names it lists
only. A unit test SHALL scan every import of the generator, at any depth, and fail naming the
file, the line and the module of each other import; it SHALL also fail when a module any table of
the interface names does not exist, and when a facade reader uses a name `__all__` does not list.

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
