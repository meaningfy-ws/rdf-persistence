## ADDED Requirements

### Requirement: A kit may be built without an identity

`ServiceKit` and `install_service` SHALL accept no `identity`. A kit built without one SHALL serve
every toolkit route and commit units of work as before, and its `kit.identity` SHALL be a
`NoIdentity`, importable from `rdf_persistence`, whose every operation raises `IdentityNotWired`
naming the operation. A route of the service that lets `IdentityNotWired` escape SHALL answer 500
with the `internal-error` problem.

#### Scenario: a worker kit commits as a member
- **GIVEN** a kit built without an identity, and a member of a tenant
- **WHEN** a unit of work commits a new aggregate in the tenant as that member
- **THEN** the commit succeeds and the aggregate is stored

#### Scenario: an identity operation on a kit without one
- **GIVEN** a kit built without an identity
- **WHEN** a consumer calls `kit.identity.list_accounts()`
- **THEN** it raises `IdentityNotWired`, whose message names `list_accounts`

#### Scenario: the fault reaches a route
- **GIVEN** a service installed without an identity and a consumer route that lists accounts
- **WHEN** the route is called
- **THEN** the answer is 500 with the `internal-error` problem
