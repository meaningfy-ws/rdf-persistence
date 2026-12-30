## ADDED Requirements

### Requirement: The record of a commit is kept across the provenance graph and the comment activity graph

A record's *comment statements* SHALL be kept in the *comment activity graph*, the tenant's second
graph of records, and the others in the provenance graph. They are those about or linking a part
whose entity a part gives the class `oa:Annotation`, those naming that entity, every `rp:replies_to`
and `rp:transition_comment` and, of a comment command, its types and own slots. A record's *home graph* holds `a rp:Activity` and the relay mark.

#### Scenario: a comment-only record
- **GIVEN** a book in the library
- **WHEN** Ada posts a comment on the book, so that every part of the record is a comment part
- **THEN** the comment activity graph, the record's home graph, holds the whole record, delegation
  statements included, and the provenance graph holds no statement of that record

#### Scenario: a mixed record
- **GIVEN** a book in the library
- **WHEN** Ada moves the book to another state and stores a comment with the move
- **THEN** the provenance graph, the record's home graph, holds the activity and the book's parts
- **AND** the comment activity graph holds every statement about the comment part, the link to that
  part and every other statement whose object is the comment
- **AND** the provenance graph holds no reference to the comment or its part, no count of parts and
  no version token of the comment

#### Scenario: a comment command in a transaction that replaces a book
- **GIVEN** a book in the library and a comment on it
- **WHEN** Ada replies to the comment in a transaction that also replaces the book
- **THEN** the provenance graph, the record's home graph, holds the activity and the book's parts
- **AND** the comment activity graph holds the reply's part, the link to that part, the
  `rp:replies_to` and `rp:used_resource` statements and the type `rp:PostReply`

#### Scenario: a comment command whose transaction stores no comment
- **GIVEN** a book in the library and a comment on it
- **WHEN** a transaction served with a reply to the comment only replaces the book
- **THEN** the provenance graph, the record's home graph, holds the activity and the book's parts
- **AND** the comment activity graph holds the `rp:replies_to` and `rp:used_resource` statements and
  the type `rp:PostReply`

#### Scenario: an entity that becomes or stops being a comment
- **GIVEN** an aggregate of another class and a book
- **WHEN** Ada replaces both in one transaction and the aggregate's class changes to `oa:Annotation`
- **THEN** both parts of that aggregate and their links are in the comment activity graph, and the
  book's parts are in the provenance graph
- **AND** the activity is read with all its generations and invalidations

#### Scenario: a record with no comment
- **GIVEN** a book in the library
- **WHEN** Ada replaces the book
- **THEN** the provenance graph holds the whole record and the comment activity graph holds no
  statement of the record

#### Scenario: a refused commit
- **GIVEN** a move stored with a comment, on an old version of a book
- **WHEN** the commit is refused as a conflict
- **THEN** neither graph holds a statement of the record, because both are written by the commit's
  one update request

#### Scenario: the class in the part decides
- **GIVEN** <aggregate>
- **WHEN** a commit records a part for it
- **THEN** the part is <treatment>, whichever graph the aggregate is stored in

  Examples:
    | aggregate                                                        | treatment          |
    | a comment of an application class that extends the comment class | a comment part     |
    | an application's own aggregate typed `oa:Annotation`             | a comment part     |
    | an aggregate with no class                                       | not a comment part |

#### Scenario: the comment activity graph is kept
- **GIVEN** a comment activity that names a book
- **WHEN** the book is removed
- **THEN** the record stays in the comment activity graph, which is not listed, counted as a referrer
  or swept

### Requirement: A record reads the same wherever its statements are kept

The event stream, the subscription, the history and the message bus SHALL read the provenance graph
and the comment activity graph as one record and give its activities whole. An activity IRI SHALL
identify one record across the two graphs. A record SHALL have at most one relay mark, in its home
graph.

#### Scenario: the same activities for a consumer
- **GIVEN** a comment-only record, a mixed record and a record with no comment
- **WHEN** they are read from the event stream, the subscription, the history and the message bus
- **THEN** each gives every activity with all its generations, invalidations and statements,
  whichever graph holds each statement
- **AND** who receives each activity is decided as `rp-events` states

#### Scenario: an id taken in the comment activity graph
- **GIVEN** a comment-only record with activity IRI A
- **WHEN** a commit serves a command with IRI A
- **THEN** the commit is refused as a conflict naming A and nothing is written

#### Scenario: a mark relayed twice
- **GIVEN** a comment-only record that waits to be relayed
- **WHEN** the record is marked as relayed, and then marked as relayed again
- **THEN** the comment activity graph holds one relay mark for the record and the provenance graph
  holds none

## MODIFIED Requirements

### Requirement: Every commit records one activity with its PROV events

Every successful commit to a tenant or application database SHALL record, in the same update
request, one activity, kept across that database's provenance graph and comment activity graph. Its
class SHALL be the command it served; with no command it SHALL be a standard `Add`, `Replace` or
`Remove` when every change is of that kind, and a plain `Activity` otherwise. The activity SHALL
carry its start, end and principal, and for each aggregate it touched one `prov:Generation` (added,
or the new version of a replaced one) or `prov:Invalidation` (removed, or the old version of a
replaced one), each naming the aggregate, its class when it has one, and its version token. The
record SHALL carry references only, never the aggregate's content. The activity SHALL be typed with
its class and every ancestor class up to `prov:Activity`, and its IRI SHALL be the one the IRI
policy's activity template mints for that database's tenant (or the application) from the served
command's UUID, or from a fresh UUID when no command is served; under the default template it is the
`urn:uuid:` IRI. A refused commit SHALL record no activity; a commit with no change SHALL record
none, and a batched commit SHALL record one activity per batch. A commit to the system database
SHALL record none. A session opened with `record_activities=False` SHALL record no activity and
SHALL NOT refuse a reused activity IRI; the toolkit SHALL open such sessions only on the system
database.

#### Scenario: a generic replace
- **GIVEN** a stored book
- **WHEN** it is replaced through the generic HTTP API
- **THEN** one `Replace` activity is recorded, associated with the caller, with a generation of the
  new version and an invalidation of the old one

#### Scenario: a refused commit
- **GIVEN** a unit of work holding an old version of a book
- **WHEN** its commit is refused as a conflict
- **THEN** no activity, generation or invalidation is recorded

#### Scenario: a commit of mixed changes
- **GIVEN** a transaction that adds one book and removes another, serving no command
- **WHEN** it commits
- **THEN** one plain `Activity` is recorded, with a generation of the first and an invalidation of
  the second

#### Scenario: a command's activity under an activity template
- **GIVEN** an activity template `{tenant}/activity/{id}`
- **WHEN** a commit serves a `ShelveBooks` command with id `urn:uuid:` and UUID U
- **THEN** the recorded `ShelveBooks` activity's IRI is the tenant's IRI, `/activity/` and U, and
  the command's own statements are about that IRI

#### Scenario: a false conflict keeps its activity
- **GIVEN** a commit that the caller sees refused only because another writer overwrote every graph
  it wrote before the confirmation (the false conflict of `rp-aggregate-store`)
- **WHEN** the activity records are read
- **THEN** the commit's recorded activity is there

#### Scenario: a comment removed with its target
- **GIVEN** a book with a comment
- **WHEN** the book is removed and the comment with it
- **THEN** the comment gets no invalidation of its own

### Requirement: Activity records are kept

An activity record SHALL stay, across the provenance graph and the comment activity graph, when an
aggregate it names is removed. Neither graph SHALL be listed, counted as a referrer or swept, and a
dump and a restore SHALL carry both, and a restore SHALL keep the activity IRIs of the dump. An
activity's IRI SHALL identify one record: a commit serving a command whose IRI is already recorded
SHALL be refused and write nothing.

#### Scenario: a removed book
- **GIVEN** a book with one recorded `Add`
- **WHEN** the book is removed
- **THEN** the provenance graph holds the `Add` and a `Remove` naming the book

#### Scenario: a reused activity IRI
- **GIVEN** a recorded activity
- **WHEN** a commit serves a command with the same IRI
- **THEN** the commit is refused as a conflict naming that IRI and nothing is written
