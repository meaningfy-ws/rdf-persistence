## ADDED Requirements

### Requirement: The access rules default from the creator role

`install_service` SHALL take `rules` as optional. When it is left out, the rules SHALL be one role
definition: the role named by `settings.creator_role`, at tenant level, holding every action of
`Action`. Start-up SHALL log one warning that the default rules are in use. A workflow that names
another role SHALL stop start-up as `InvalidWorkflow`, naming the role.

#### Scenario: a first project with no rules
- **GIVEN** settings with `creator_role` `librarian` and `tenant_creator_roles` naming the
  caller's global role, and `install_service` called without `rules`
- **WHEN** a caller creates a tenant and reads and writes an aggregate in it
- **THEN** each succeeds, and one warning about the default rules is logged at start-up

#### Scenario: a project that passes its own
- **GIVEN** `rules` given
- **WHEN** the service starts
- **THEN** the given rules are used and no warning is logged
