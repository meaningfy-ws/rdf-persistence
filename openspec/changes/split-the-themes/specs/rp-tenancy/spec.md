## ADDED Requirements

### Requirement: Tenancy is built from the session invariants and one options bundle

`Tenancy` SHALL take what every tenant session enforces as one `SessionInvariants` (`invariants`)
and the options of the sessions it opens as one `TenantSessionOptions` (`sessions`: clock,
listings, write guards, the commit hook, limits), each with a default that opens the sessions it
opened before with no keyword given. It SHALL NOT take those values as separate keywords. It SHALL
derive the unique keys across aggregates from its mapper, and SHALL refuse invariants that carry
keys other than those. `SessionInvariants` and `TenantSessionOptions` SHALL be root names of `rdf_persistence`.

#### Scenario: the bundle opens the same sessions
- **GIVEN** a `Tenancy` built with invariants holding a removal refusal, dependent records and dependence links, and session options holding a clock, listings, guards, a commit hook and limits
- **WHEN** it opens a tenant session
- **THEN** the session receives the same arguments a `Tenancy` built with the same eight values as separate keywords passed before this change

#### Scenario: an old keyword
- **WHEN** a caller builds `Tenancy` with `clock=` or `removals=`
- **THEN** it fails with `TypeError` naming the keyword

#### Scenario: invariants that carry other keys
- **WHEN** a caller builds `Tenancy` with invariants whose keys are not empty and differ from the keys its mapper's schema declares
- **THEN** it fails with `ValueError` saying that `Tenancy` derives the unique keys from its mapper

#### Scenario: invariants derived from the schema
- **WHEN** a caller builds `Tenancy` with the invariants `schema_invariants` derives from the same schema
- **THEN** it is accepted, and its sessions check the schema's unique keys

#### Scenario: keys from the mapper
- **GIVEN** a schema whose root declares a unique key, and a `Tenancy` built with the default invariants
- **WHEN** two aggregates of that root with the same key value are committed in one tenant
- **THEN** the second is refused with `KeyConflict`, as before this change
