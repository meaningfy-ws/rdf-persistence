## MODIFIED Requirements

### Requirement: Themes import in one order

The themes SHALL import only themes below them, in the order `core`; `iris`, `schema`;
`provenance`; `files`; `persistence`; `access`, `migrations`; `tenancy`; `discussion`;
`prefixes`, `reference_collections`, `workflow`; `collaboration`, `events`;
`messaging`; `api`, where themes named together import neither the other.

#### Scenario: a theme imports one above it
- **WHEN** a module of `rdf_persistence/collaboration/` imports from `rdf_persistence/messaging/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: two themes of one rank
- **WHEN** a module of `rdf_persistence/events/` imports from `rdf_persistence/collaboration/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: files above provenance
- **WHEN** a module of `rdf_persistence/files/domain/` imports from `rdf_persistence/provenance/domain/`
- **THEN** `make check-architecture` passes, and the reverse import fails naming both modules

#### Scenario: one feature imports another beside it
- **WHEN** a module of `rdf_persistence/prefixes/` imports from `rdf_persistence/workflow/`
- **THEN** `make check-architecture` fails and names both modules

## ADDED Requirements

### Requirement: Each collaboration feature has a theme of its own

Comments, workflow with assignment, reference collections and the prefix registry SHALL live in the
themes `discussion`, `workflow`, `reference_collections` and `prefixes`, with their models;
`collaboration` SHALL hold only what composes them. A moved module or class SHALL NOT be importable
at its old path, and a rule that bars route modules from `collaboration` services SHALL bar theirs.

#### Scenario: a feature module's old path
- **WHEN** a consumer imports `rdf_persistence.collaboration.services.prefixes`
- **THEN** it fails with `ModuleNotFoundError`, and `rdf_persistence.prefixes.services.prefixes`
  holds the class

#### Scenario: a route module reaches a feature's services
- **WHEN** a toolkit route module imports from `rdf_persistence/workflow/services/`
- **THEN** `make check-architecture` fails and names both modules
