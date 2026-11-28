## ADDED Requirements

### Requirement: A service takes workflows already loaded

`ServiceKit` and `install_service` SHALL accept as `workflows` either the paths of the workflow
files or a `Workflows` the consumer built. A given `Workflows` SHALL be checked against the
service's schema and role definitions, and SHALL then be `kit.workflows`, the same object. The
check SHALL raise `InvalidWorkflow`, before the service is built, when a workflow names a role the
service's role definitions lack, or when a class of the schema, by name or by class IRI, follows
another workflow, or none, than the given `Workflows` says; the message SHALL name the role or the
class. `service_view` SHALL
be importable from `rdf_persistence`.

#### Scenario: a rule and the kit share one Workflows
- **GIVEN** a `Workflows` built from the service's workflow files over `service_view(schema)`, and a write rule that holds its workflow for a class
- **WHEN** the service is built with that `Workflows`
- **THEN** `kit.workflows` is that object, and the rule refuses a write by the state the kit's transitions set

#### Scenario: a Workflows over another schema
- **GIVEN** a `Workflows` built over a schema in which a class of the service's schema follows no workflow
- **WHEN** the service is built with it
- **THEN** it raises `InvalidWorkflow` naming the class

#### Scenario: a Workflows with a role the service lacks
- **GIVEN** a `Workflows` built with role definitions that define a role the service's definitions lack, and a transition permitted to that role
- **WHEN** the service is built with it
- **THEN** it raises `InvalidWorkflow` naming the role
