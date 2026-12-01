## MODIFIED Requirements

### Requirement: Layers import downward only

The package SHALL be divided into themes (`rdf_persistence/<theme>/`), each holding only the layers
it needs. Inside a theme and across themes, the layers SHALL import as
`entrypoints > services > adapters > domain`: entrypoints from services and domain, services from
adapters and domain, adapters from domain, domain from no other layer of any theme. Only services
SHALL import adapters: no adapter SHALL import a service or an entrypoint, and no entrypoint SHALL
import an adapter module directly, except a generated technical model of an adapters layer
(`<theme>.adapters.generated`), which is data, not an adapter, and the telemetry module
(`rdf_persistence.core.adapters.telemetry`), which services, adapters and entrypoints log through
(a domain module imports neither). An entrypoint MAY
reach an adapter through a service it imports. `testkit` MAY import any layer. The
generator is a sibling package outside the layers and MAY import any of them. A generated
technical model SHALL sit in the `generated/` package of the highest layer that every user of it
may import, in the lowest theme that uses it, so the layers order it like any other module of that
layer, and no module of a domain layer SHALL import a technical model. No module of a theme SHALL
sit outside its layers.

#### Scenario: an adapter imports a service
- **WHEN** a module in `rdf_persistence/files/adapters/` imports from `rdf_persistence/core/services/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: an adapter imports an entrypoint
- **WHEN** a module in `rdf_persistence/access/adapters/` imports from `rdf_persistence/api/entrypoints/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a service imports an adapter
- **WHEN** a module in `rdf_persistence/persistence/services/` imports from `rdf_persistence/persistence/adapters/`
- **THEN** `make check-architecture` passes

#### Scenario: a service imports a wire model
- **WHEN** a module in `rdf_persistence/tenancy/services/` imports from `rdf_persistence.access.adapters.generated`
- **THEN** `make check-architecture` passes: services sit above adapters

#### Scenario: an entrypoint imports an adapter
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports from `rdf_persistence.access.adapters.jwks`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: an entrypoint imports a technical model of an adapters layer
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports from `rdf_persistence.access.adapters.generated`
- **THEN** `make check-architecture` passes

#### Scenario: an entrypoint reaches an adapter through a service
- **GIVEN** a module in `rdf_persistence/access/services/` that imports from `rdf_persistence/access/adapters/`
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports that service
- **THEN** `make check-architecture` passes

#### Scenario: an entrypoint logs through telemetry
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports `log_extra` from `rdf_persistence.core.adapters.telemetry`
- **THEN** `make check-architecture` passes, and importing any other module of `rdf_persistence/core/adapters/` fails naming both modules

#### Scenario: a technical model used by a service and an adapter
- **GIVEN** a generated technical model that a service and an adapter of the `core` theme both import
- **WHEN** it is generated into `rdf_persistence/core/services/generated/`
- **THEN** `make check-architecture` fails and names the adapter and the model's module; generated
  into `rdf_persistence/core/adapters/generated/`, the highest layer both may import, it passes

#### Scenario: a domain module imports a technical model
- **WHEN** a module of `rdf_persistence/iris/domain/` imports `ServiceSettings` from `rdf_persistence.iris.services.generated`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a domain module imports a service of another theme
- **WHEN** a module in `rdf_persistence/iris/domain/` imports from `rdf_persistence/core/services/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a module outside the layers
- **WHEN** a module `rdf_persistence/tenancy/helpers.py` is added
- **THEN** `make check-architecture` fails and names it
