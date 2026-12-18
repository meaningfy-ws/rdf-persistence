## ADDED Requirements

### Requirement: The generator's modules live in four layers

The modules of `rdf_persistence_generation/` outside `uml/`, `testkit/` and `generated/` SHALL sit
in the folders `entrypoints`, `services`, `adapters` and `domain`, and import as
`entrypoints > services > adapters > domain`. Only services import adapters. A domain module
imports no file, process, YAML, TOML or LinkML library. An import-linter contract holds the order.

#### Scenario: an adapter imports a service
- **GIVEN** a module of `rdf_persistence_generation/adapters/` that imports a module of
  `rdf_persistence_generation/services/`
- **WHEN** `make check-architecture` runs
- **THEN** it fails and names both modules

#### Scenario: a domain module imports a file library
- **GIVEN** a module of `rdf_persistence_generation/domain/` that imports `yaml` or `linkml`
- **WHEN** `make check-architecture` runs
- **THEN** it fails and names the module and the library

#### Scenario: the generate extra stays optional
- **GIVEN** the modules the `works-without-the-generate-extra` contract names, at their new paths
- **WHEN** `make check-architecture` runs after the layers are placed
- **THEN** the same chains are still checked: none of them imports `linkml`

### Requirement: Every generator module is placed in a layer

A unit test SHALL fail for a module of `rdf_persistence_generation/` outside `uml/`, `testkit/` and
`generated/` that sits in none of the four folders, unless it is in the list of modules not yet
placed. That list SHALL be empty after the last split of `generator-layers`.

#### Scenario: a new module outside the layers
- **GIVEN** a new module added directly under `rdf_persistence_generation/` that is not in the
  list of modules not yet placed
- **WHEN** the unit tests run
- **THEN** the placement test fails and names the module

### Requirement: A split of the generator leaves its generated files unchanged

A change that only moves or splits modules of `rdf_persistence_generation/` SHALL leave every file
the generator writes byte for byte as it was. Only the `inputs` entries of the `rp-manifest.json`
files MAY change, since every module of the generator is an input.

#### Scenario: a split is regenerated
- **GIVEN** a stage of `generator-layers` merged into a worktree, and `make generate` run there
- **WHEN** `git diff` is read
- **THEN** it shows no change to any file but the `rp-manifest.json` files, and in them only the
  `inputs` entries

#### Scenario: the size guard after the last stage
- **WHEN** the size check runs after the last stage of `generator-layers`
- **THEN** no module of `rdf_persistence_generation/` is listed with a ceiling
