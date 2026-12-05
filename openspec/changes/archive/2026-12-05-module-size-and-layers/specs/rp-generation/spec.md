## MODIFIED Requirements

### Requirement: Technical models are generated apart from domain models

Each technical schema of the toolkit SHALL live under `rdf_persistence/model/technical/<theme>/`
as `rp_<theme>_<layer>.yaml` (settings, wire records, template variables, request and response
bodies), or as `rp_<theme>_<group>.yaml` for a group generated into a sub-package of its own
(`settings`, `templates`, `rows`, `callers`), or under `rdf_persistence/model/technical/testkit/`
for the testkit records, annotated `module_kind: technical`, and SHALL be generated into the
`generated/` package of the highest layer that every user of its classes may import, in the
lowest theme that uses them (`<theme>/<layer>/generated/`, `<layer>` being `services`, `adapters`
or `entrypoints`, and `adapters` when an adapter and a service or an entrypoint use them; a group
into `<theme>/<layer>/generated/<group>/`; a testkit record into `testkit`),
apart from the domain models, which SHALL sit only in a `<theme>/domain/generated/` package. No
module of a domain layer, generated or hand-written, SHALL import a technical model; a technical
model MAY import a domain model. The domain schemas SHALL stay at their paths.

#### Scenario: a domain model imports a technical one
- **GIVEN** a copy of the toolkit where a generated domain module imports a technical model
- **WHEN** `make check-architecture` runs
- **THEN** it fails and names both modules

#### Scenario: a hand-written domain module imports a technical one
- **GIVEN** a copy of the toolkit where the IRI layout module of the `iris` theme's domain layer imports the service settings
- **WHEN** `make check-architecture` runs
- **THEN** it fails and names both modules

#### Scenario: the schemas a consumer imports
- **WHEN** a consumer schema imports `rdf_persistence/model/rp_core`
- **THEN** it resolves as before
- **AND** a consumer schema that imports a technical module by its path under `model/` (`rdf_persistence/model/technical/<theme>/<module>`) resolves too
- **AND** a path under `rdf_persistence/model/migrations/` does not resolve: that folder holds migrations, not schemas

#### Scenario: a setting used by an adapter and by the service kit
- **GIVEN** the HTTP settings, read by the HTTP adapter base and composed into the toolkit settings the kit takes
- **WHEN** the toolkit is generated
- **THEN** their class is in `rdf_persistence.core.adapters.generated`, and an entrypoint imports from an adapters package only its generated technical models and the telemetry module

#### Scenario: a wire record
- **GIVEN** the record of an identity provider's answer, used only by the identity adapter
- **WHEN** the toolkit is generated
- **THEN** its class is in `rdf_persistence.access.adapters.generated` and in no `domain` package

#### Scenario: a served group used by an adapter
- **GIVEN** the verified caller, returned by the token verifier adapter and read by services and entrypoints
- **WHEN** the toolkit is generated
- **THEN** its class is in `rdf_persistence.access.adapters.generated.callers`, and the served OpenAPI document holds the same component as before
