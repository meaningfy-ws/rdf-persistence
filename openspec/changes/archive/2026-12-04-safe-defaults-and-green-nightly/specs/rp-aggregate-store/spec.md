## ADDED Requirements

### Requirement: A session opened from the schema enforces the schema's invariants

`open_schema_session` SHALL open a session whose unique keys, refusal of referenced removals,
dependent records and links of dependence are derived from the schema it is given, all enforced
unless the caller names one in `without`. The names SHALL be `keys`, `removals`,
`dependent_records` and `dependence`; any other name SHALL be refused with `ValueError` naming it,
before a session opens. The service kit SHALL give `Tenancy` the bundle's removals, dependent
records and dependence, and `Tenancy` SHALL derive the keys with the same function, so a session
the kit opens and one opened with `open_schema_session` on the same schema enforce the same
invariants. Write guards SHALL NOT be derived: the caller passes them, as to
`open_session`. `open_session` SHALL keep its signature and defaults.

#### Scenario: a duplicate key is refused
- **GIVEN** a schema whose `Book` has a tenant-scoped key on `isbn`, and a session opened with `open_schema_session` and nothing in `without`
- **WHEN** two books with one ISBN are committed
- **THEN** the commit is refused with a key conflict and nothing is written

#### Scenario: a referenced removal is refused
- **GIVEN** an author a book refers to, in a session opened with `open_schema_session`
- **WHEN** the author is removed and the session commits
- **THEN** the commit is refused with `InUse`, and the author remains

#### Scenario: an invariant switched off by name
- **GIVEN** the schema of the first scenario
- **WHEN** a session is opened with `without={"keys"}` and two books with one ISBN are committed
- **THEN** both are written

#### Scenario: an unknown name
- **WHEN** a session is opened with `without={"key"}`
- **THEN** it is refused with `ValueError` naming `key`, and no session opens

#### Scenario: the kit and the factory agree
- **GIVEN** the schema of the first scenario, a service kit built on it, and a session opened on it with `open_schema_session`
- **WHEN** each commits two books with one ISBN, and each removes an author a book refers to
- **THEN** both refuse the duplicate with a key conflict and the removal with `InUse`, and nothing is written
