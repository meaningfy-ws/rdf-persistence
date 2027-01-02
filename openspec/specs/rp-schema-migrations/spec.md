# rp-schema-migrations Specification

## Purpose
Keep stored data in step with the schema: each database records the schema version its data
follows, `rp-generate` decides from a committed lock which schema changes need a migration, and
reviewed migration files run at start-up and on a restored dump. Created by the change
`schema-migrations` (archived 2026-11-15).

## Requirements

### Requirement: Each database records the schema version its data follows

Every database (the system database, the application database and each tenant's) SHALL record, per
schema, the version of that schema its stored data follows, as one plain-string statement in the
database's schema-stamps graph. A service instance SHALL not read or write the aggregates of a
tenant whose migration failed at that instance's start-up; it SHALL still let the tenant's record
be read, its grants be changed, the tenant be deleted or dumped. A tenant, system or application
database created by a service SHALL record the versions that service runs.

#### Scenario: a new tenant
- **GIVEN** a library service whose schema is at version 2
- **WHEN** a tenant is created
- **THEN** its database records version 2 of the library schema and the toolkit's metamodel version

#### Scenario: a tenant behind the schema
- **GIVEN** a library tenant whose migration failed at start-up
- **WHEN** a reader gets one of its books
- **THEN** the service answers 503 with the problem `tenant-behind`, and serves other tenants

### Requirement: A schema change that stored data must follow needs a new version and a migration

`rp-generate` SHALL compare the schema with the committed lock of its previous state and SHALL
accept additive changes as they are, draft a migration that drops the data of a removed slot,
draft an unresolved step for every other change that stored data must follow, and refuse such a
change when the schema's version is unchanged. A root schema whose data is stored SHALL declare a
version and a migrations folder.

#### Scenario: an added optional slot
- **GIVEN** the library schema with its lock
- **WHEN** a book gains an optional slot and the developer regenerates
- **THEN** generation succeeds and no migration is asked for

#### Scenario: a removed slot without a new version
- **GIVEN** the library schema with its lock
- **WHEN** a slot is removed from the book, the version stays, and the developer regenerates
- **THEN** generation fails, naming the class and the slot, and asks for a new version

#### Scenario: a removed slot with a new version
- **GIVEN** the library schema with its lock
- **WHEN** a slot is removed from the book, the version is raised, and the developer regenerates
- **THEN** a migration file is drafted that drops the slot's values, and a file the developer edited is never overwritten

#### Scenario: a change that would change stored IRIs
- **GIVEN** the library schema with its lock
- **WHEN** the book class is renamed so that the IRIs of stored books would change, and the developer regenerates
- **THEN** generation fails, saying the change cannot be migrated

#### Scenario: an unresolved draft
- **GIVEN** a drafted migration with a step still marked unresolved
- **WHEN** the developer regenerates, or the service starts
- **THEN** it fails, naming the file and the step

### Requirement: Migrations run once, in order, and leave a tenant usable

At start-up the toolkit SHALL apply each pending migration to each database once, in the order of
the chain of versions, the toolkit's own before the consumer's, changing the data and the recorded
version in one atomic request per migration, and a migration that fails SHALL leave that
database's data and recorded version as they were before that migration (migrations of the chain
that succeeded before it stay applied). A failing tenant SHALL not stop the other tenants; a
failing system or application database SHALL stop the service from starting.

#### Scenario: a renamed slot
- **GIVEN** a stored book and a new schema version that renames one of its slots, with its migration
- **WHEN** the service starts
- **THEN** the book holds the value under the new slot, its shape validates, and the tenant records the new version

#### Scenario: a second start
- **GIVEN** a tenant already migrated
- **WHEN** the service starts again, or a second instance starts at the same time
- **THEN** the migration is applied once and nothing changes

#### Scenario: a failing migration
- **GIVEN** a migration that fails on one tenant
- **WHEN** the service starts
- **THEN** that tenant keeps its previous data and version, the failure names the tenant and the migration, and the other tenants are migrated

#### Scenario: what a migration leaves alone
- **GIVEN** a book with an owned part and a loaded graph
- **WHEN** a migration runs
- **THEN** the part is migrated with its book, the loaded graph and the registry are unchanged

#### Scenario: a client with an old version token
- **GIVEN** a client that read a book before a migration with steps
- **WHEN** it replaces the book with the version token it holds
- **THEN** the service answers with a conflict

### Requirement: A dump carries the version of its data and a restore migrates it

A dump's manifest SHALL record the schema version the tenant's data follows (its stamp; none when
the tenant has no stamp), and a restore SHALL accept a dump of the service's schema at any version
of its chain, migrate it to the running versions in memory before its graphs and root are checked and imported, and
refuse, creating nothing, a dump with no version, an unknown one, or one whose manifest version
differs from the stamp the dump holds.

#### Scenario: a dump whose manifest disagrees with its stamp
- **GIVEN** a dump whose manifest records version 2 while its stamps graph holds version 1
- **WHEN** it is restored
- **THEN** the service refuses it, naming both versions, and creates nothing

#### Scenario: restoring an older dump
- **GIVEN** a dump of a library tenant taken at version 1 and a service at version 2 with its migration
- **WHEN** the dump is restored
- **THEN** the new tenant's data follows version 2

#### Scenario: a dump from an unknown version
- **GIVEN** a dump whose version is not in the service's chain
- **WHEN** it is restored
- **THEN** the service refuses it and creates nothing

### Requirement: Slots that share an IRI are locked apart

The lock SHALL keep each slot of a class, also when two slots share an IRI, and the comparison
SHALL pair them: a slot added on an IRI already locked SHALL be a slot added, never a change of
the other slot's range.

#### Scenario: a business identifier beside the identifier
- **GIVEN** a class locked with its identifier on `dcterms:identifier`
- **WHEN** the class gains an optional business slot on `dcterms:identifier`
- **THEN** the comparison reports one slot added, and generation succeeds without a new version

### Requirement: A migration renames or drops a role in the stored grants

A migration file MAY carry `grant_roles` with `rename` (old name to new name) and `drop` (names).
On the system database, the migration's request SHALL rename the role of every grant naming an
old name, deleting a grant whose renamed form the same assignee already holds on the same target,
and SHALL delete every grant naming a dropped name. It SHALL do this in the same stamp-guarded
request as the migration's steps, rotating the version tokens. Other databases SHALL get no grant
changes. Renames SHALL apply in file order, each completing before the next, and the drops
after them, so that two names renamed to one leave no duplicate grant. A rename SHALL apply to
grants at every level. A file that drops a name it also renames from or to, renames a name to
a renamed name or to itself, renames one name twice, renames a name to one that holds a comma,
or holds an empty name SHALL be refused when it is loaded, naming the file.

#### Scenario: two roles merged into one
- **GIVEN** an assignee holding both `reader` and `viewer` on the same target
- **WHEN** a migration renames `reader` to `member` and `viewer` to `member`
- **THEN** one `member` grant remains for them on that target, and the access record decodes

#### Scenario: a role renamed
- **GIVEN** a tenant whose grants name `reader`, and a pending migration with `rename: {reader: member}`
- **WHEN** start-up migrates the system database
- **THEN** those grants name `member`, the access record decodes, and its version changed

#### Scenario: a rename that meets an existing grant
- **GIVEN** an assignee holding both `reader` and `member` on the same target
- **WHEN** the migration renames `reader` to `member`
- **THEN** one `member` grant remains for them on that target

#### Scenario: a role dropped
- **GIVEN** a tenant whose grants name `guest`, and a migration with `drop: [guest]`
- **WHEN** start-up migrates
- **THEN** no grant names `guest`, and the other grants are unchanged

#### Scenario: a second run
- **WHEN** the same migration is sent again after the stamp moved
- **THEN** nothing changes

#### Scenario: a contradictory file
- **WHEN** a migration file names `guest` in both `rename` and `drop`
- **THEN** loading it is refused, naming the file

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

### Requirement: A step may insert into a sibling graph

A migration step MAY carry `insert_into_sibling`, a suffix of the form `^/[a-z][a-z0-9-]*$`. Such a
step SHALL delete from the graph it matched and SHALL insert into that graph's *sibling*: the graph
whose IRI is the matched graph's IRI followed by the suffix. It SHALL match only graphs that the
registry does not list and whose IRI does not end in the suffix. A step without the field SHALL
insert into the graph it matched.

#### Scenario: a statement moved to the sibling
- **GIVEN** a step with `insert_into_sibling: /comments` and a matching statement in an unregistered
  graph G
- **WHEN** the migration runs
- **THEN** the statement is in G followed by `/comments` and not in G

#### Scenario: a book's graph is left alone
- **GIVEN** that step, and a book whose registered graph holds a matching statement
- **WHEN** the migration runs
- **THEN** the book's graph is unchanged

#### Scenario: the sibling is never matched
- **GIVEN** that step, and a matching statement already in G followed by `/comments`
- **WHEN** the migration runs
- **THEN** that statement stays where it is

#### Scenario: a step without the field
- **GIVEN** a migration file whose steps have no `insert_into_sibling`
- **WHEN** its request is built
- **THEN** each step deletes and inserts in the graph it matched, and the field adds nothing to the
  request

#### Scenario: a refused field
- **GIVEN** a migration file with a step that has <fault>
- **WHEN** the file is loaded
- **THEN** loading is refused, naming the step

  Examples:
    | fault                                             |
    | the suffix `comments`, with no leading slash      |
    | the suffix `/a/b`                                 |
    | `insert_into_sibling` and no insert pattern       |

### Requirement: The toolkit's migration to version 4 moves stored comment activities

The toolkit's metamodel SHALL have a step from version 3 to version 4 that moves every stored
activity of an `oa:Annotation` from the provenance graph into the comment activity graph, placed as
`rp-messages` states for a new record. The activities read after the migration SHALL be those read
before it. Running the migration again SHALL change nothing. A restore of a dump at version 3 SHALL
migrate the dump before its graphs are checked. The upgrade notes SHALL state the ways back to
version 3.

#### Scenario: a comment-only record
- **GIVEN** a tenant at version 3 holding the record of a comment Ada posted through a service agent
- **WHEN** the migration runs
- **THEN** the comment activity graph holds the record with its relay mark and delegation node, and
  the provenance graph holds no statement of its activity
- **AND** the statement `agent prov:actedOnBehalfOf user`, which names no activity and no comment,
  stays in the provenance graph

#### Scenario: a mixed record
- **GIVEN** a tenant at version 3 holding the record of a move stored with a comment
- **WHEN** the migration runs
- **THEN** the move and the book's parts stay in the provenance graph
- **AND** the comment's part, the link to that part and the statement naming the comment are in the
  comment activity graph

#### Scenario: the comment statements of a mixed record
- **GIVEN** a tenant at version 3 holding the record of a reply posted in a transaction that also
  replaced a book
- **WHEN** the migration runs
- **THEN** its `rp:replies_to` and `rp:used_resource` statements and its type `rp:PostReply` are in
  the comment activity graph, and the book's parts stay in the provenance graph

#### Scenario: nested values of a comment-only record
- **GIVEN** a tenant at version 3 with a comment-only record that holds a nested value
- **WHEN** the migration runs
- **THEN** one level of nested values is in the comment activity graph with the record, and a value
  nested deeper stays in the provenance graph

#### Scenario: a statement naming a comment in another record
- **GIVEN** a tenant at version 3 with a statement, in any record, whose object is a comment that a
  comment part names
- **WHEN** the migration runs
- **THEN** that statement is in the comment activity graph

#### Scenario: a comment recognised by the class in its part
- **GIVEN** a tenant at version 3 holding the record of <change>
- **WHEN** the migration runs
- **THEN** that record is in the comment activity graph

  Examples:
    | change                                                              |
    | a comment's removal                                                 |
    | a comment of an application class that extends the comment class    |

#### Scenario: a second run
- **GIVEN** a tenant already at the current version
- **WHEN** the migration runs again
- **THEN** nothing changes

#### Scenario: a dump at version 3 is restored
- **GIVEN** a dump of a tenant at version 3 with comment activities
- **WHEN** the dump is restored on a service at version 5
- **THEN** the new tenant is at version 5 with its comment activities in the comment activity graph

#### Scenario: the way back by restore
- **GIVEN** the dumps of the tenants taken before the upgrade
- **WHEN** the operator installs the version 3 service on an empty store and restores the dumps
- **THEN** each tenant holds the data of its dump, and writes made after the dump are lost

#### Scenario: the way back by update
- **GIVEN** a deployment migrated from version 3 to 4, with the service stopped
- **WHEN** the two shipped updates run, once or twice: one that merges the graphs on each tenant
  database, and one that sets the toolkit's stamp back to 3 on every database the toolkit stamps
  (system, application and each tenant)
- **THEN** every statement of each comment activity graph is in the provenance graph, the comment
  activity graph is gone and each stamped database is at 3
- **AND** no record is lost, and the version tokens the migration rotated stay rotated

### Requirement: The toolkit's migration to version 5 places stored comment activities by every class of a comment

The toolkit's metamodel SHALL be at version 5, with a migration from version 4 that places every
stored record by the comments it changed or answers, by the classes of the schema the service runs.
The activities read after it SHALL be those read before it, under the same identifiers. Running it
again SHALL change nothing. A restore of a dump at an earlier version SHALL migrate the dump. The
upgrade notes SHALL state the way back to version 4.

#### Scenario: a comment of a class with its own class IRI
- **GIVEN** a tenant at version 4 holding the records of comments of an application class below
  `Comment` that has a class IRI of its own
- **WHEN** the migration runs
- **THEN** each record is divided between the two graphs as a new one is

#### Scenario: a part with no class
- **GIVEN** a tenant at version 4 holding a record with a part that names no class
- **WHEN** the migration runs
- **THEN** that part and the link to it are in the comment activity graph

#### Scenario: a class the schema does not know
- **GIVEN** a tenant at version 4 holding a record with a part of a class that the running schema does not know
- **WHEN** the migration runs
- **THEN** that part and the link to it are in the comment activity graph

#### Scenario: a stored statement that names a comment
- **GIVEN** a tenant at version 4 and an aggregate for which some record in the provenance graph
  names a comment's class, no class or one the running schema does not know
- **WHEN** the migration runs
- **THEN** each statement of any record whose object is the IRI of that aggregate is in the comment
  activity graph

#### Scenario: a second run of the step to version 5
- **GIVEN** a tenant already at version 5
- **WHEN** the migration runs again
- **THEN** nothing changes

#### Scenario: a dump at version 3 or 4 is restored
- **GIVEN** a dump of a tenant at version <version> with activities on comments of any class
- **WHEN** the dump is restored on a service at version 5
- **THEN** the new tenant is at version 5 and its comment activities are in the comment activity graph

  Examples:
    | version |
    | 3       |
    | 4       |

#### Scenario: a stream resumed across the step
- **GIVEN** a client of the event stream that holds the id of an event sent before the upgrade
- **WHEN** it resumes with that id after the migration
- **THEN** it is sent the same events as before the migration

#### Scenario: the way back to version 4 by update
- **GIVEN** a deployment migrated to version 5, with the service stopped
- **WHEN** the shipped update runs on every database the toolkit stamps (system, application and
  each tenant)
- **THEN** each of them is at version 4, and every record stays where the migration placed it
