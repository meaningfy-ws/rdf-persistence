## ADDED Requirements

### Requirement: A project that re-seeds may reset the lock at an unchanged version

A `[[tool.rp-generate]]` entry MAY declare `reseeds = true`: its deployments are re-seeded, never
migrated. No command-line flag SHALL set it. `rp-generate --reset-lock` SHALL, for each target of
the run with a migrations folder and `reseeds = true` whose lock is readable, of the same schema
id and at the version the root schema declares, accept every change the lock check would refuse,
print one line per accepted change naming the schema file, the version and the change, and write
the lock with the accepted changes recorded in `reset_changes`. Every later run at the same
version SHALL keep that record, and a run at another version SHALL drop it. For such a target the
flag SHALL be refused, with nothing written, when its migrations folder holds a migration file
(any YAML file there, loadable or not, committed or drafted) and when the root schema's version
differs from the lock's, each reported when both hold. A target without `reseeds` SHALL keep every
refusal. The flag SHALL be a usage error (exit 2) together with `--check`, and when no target of
the run has both a migrations folder and `reseeds = true`. The lock check's other refusals SHALL
stand. With no lock, or with no refused change, the run SHALL write the lock a run without the
flag writes.

#### Scenario: a rename at the same version without the flag
- **GIVEN** the library schema at version "1" with its lock, its entry declaring `reseeds = true`
- **WHEN** a slot is renamed, the version stays, and the developer regenerates
- **THEN** generation fails as before and asks for a new version

#### Scenario: a rename at the same version with the flag
- **GIVEN** the same schema and lock, with no migration file
- **WHEN** the developer regenerates with `--reset-lock`
- **THEN** generation succeeds, prints each accepted change, and the lock at "1" records them

#### Scenario: the next run keeps the record
- **GIVEN** a lock at "1" that records a reset
- **WHEN** the developer regenerates without the flag and without a change
- **THEN** the lock is unchanged

#### Scenario: a target that does not declare it re-seeds
- **GIVEN** the library schema at "1" with its lock and a renamed slot, its entry without `reseeds`
- **WHEN** the developer regenerates with `--reset-lock`
- **THEN** the command stops as unusable, naming `reseeds`, and writes nothing

#### Scenario: a target that keeps data
- **GIVEN** a `reseeds` target whose migrations folder holds a migration file
- **WHEN** the developer regenerates with `--reset-lock`
- **THEN** generation fails, naming the folder, and writes nothing

#### Scenario: a raised version
- **GIVEN** a `reseeds` target with a lock at "1" and the schema at "2"
- **WHEN** the developer regenerates with `--reset-lock`
- **THEN** generation fails, naming both versions, and writes nothing

#### Scenario: two targets with migrations
- **GIVEN** two targets with migrations, a renamed slot in each, only the first declaring `reseeds`
- **WHEN** the developer regenerates with `--reset-lock`
- **THEN** the first target's change is accepted, the second is refused as before, and nothing is written
