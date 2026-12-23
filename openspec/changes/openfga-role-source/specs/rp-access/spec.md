## ADDED Requirements

### Requirement: A role source only confirms the grants of the access record

The access policy MAY carry a role source. With one, the effective grants of a caller SHALL be the
grants of the access record that the source also holds; the source SHALL be fed one way from the
records; actions, Prohibitions, ceilings and slot rules SHALL still be decided by the policy.
Without a role source, decisions SHALL be as with the access records alone.

#### Scenario: the permission matrix under both sources
- **GIVEN** the toy library's roles, grants and prohibitions, synced to OpenFGA
- **WHEN** every cell of the permission matrix is decided with each source
- **THEN** every decision is equal

#### Scenario: a grant change counts at the next decision
- **GIVEN** a role source
- **WHEN** a grant is removed, then another added, through the grants endpoint
- **THEN** the next request by each caller is decided with the change

#### Scenario: a source that holds more gives no more
- **GIVEN** a role source that holds a grant the access record does not
- **WHEN** its assignee makes a request
- **THEN** the request is decided without that grant

#### Scenario: a source switched on over existing tenants
- **GIVEN** tenants with grants and an empty role source
- **WHEN** the service starts with it
- **THEN** their grant holders are decided as before

### Requirement: A failing role source never gives more

A role source that cannot answer a request SHALL refuse it as unavailable, and SHALL NOT fail a
write of the access record. What is computed from a whole access record (the tenant list with its
allowed actions, the assignable principals, the release of assignees) SHALL use the record alone.

#### Scenario: the source is unreachable
- **GIVEN** OpenFGA as the role source and OpenFGA stopped
- **WHEN** a caller who holds a grant in the tenant makes a request
- **THEN** the request is refused as unavailable

#### Scenario: a write while the source is unreachable
- **GIVEN** a role source that fails
- **WHEN** grants are replaced, or a tenant is created, restored or deleted
- **THEN** the write succeeds and the failure is logged
