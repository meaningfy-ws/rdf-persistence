## ADDED Requirements

### Requirement: A consumer's rules and declined routes are two bundles

`install_service` and `ServiceKit` SHALL take a consumer's validators, transformers and refusal
problems as one `ConsumerRules`, and the routes it serves itself as one `Declined`, each member
optional. They SHALL take no separate keyword for a member; one passed SHALL raise `TypeError`
naming it. A member SHALL keep the meaning and checks of its former keyword.

#### Scenario: a validator through its bundle
- **GIVEN** an aggregate validator that refuses a write, passed in `ConsumerRules`
- **WHEN** a client makes that write
- **THEN** the answer is the one the same validator gave as a keyword

#### Scenario: an old keyword
- **WHEN** `install_service` is called with `declined_moves=[...]`
- **THEN** it raises `TypeError` naming `declined_moves`

### Requirement: The access rules default from the creator role

`install_service` SHALL take `rules` as optional. When it is left out, the rules SHALL be one role
definition: the role named by `settings.creator_role`, at tenant level, holding every action of
`Action`. Start-up SHALL log one warning that the default rules are in use. A workflow that names
another role SHALL stop start-up as `InvalidWorkflow`, naming the role.

#### Scenario: a first project with no rules
- **GIVEN** settings with `creator_role` `librarian`, and `install_service` called without `rules`
- **WHEN** a caller creates a tenant and reads and writes an aggregate in it
- **THEN** each succeeds, and one warning about the default rules is logged at start-up

#### Scenario: a project that passes its own
- **GIVEN** `rules` given
- **WHEN** the service starts
- **THEN** the given rules are used and no warning is logged
