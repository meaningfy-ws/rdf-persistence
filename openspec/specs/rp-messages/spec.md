# rp-messages Specification

## Purpose
What a commit records of itself and who hears of it: one PROV activity per commit, kept as the
audit trail, and an in-process message bus that sends a command to the handler of its nearest
class and hands each committed activity to the observers of its class and every ancestor.

## Requirements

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

### Requirement: One message per commit reaches observers along the class hierarchy

After a commit whose confirmation held the bus SHALL hand the completed activity, with its
generations and invalidations, as one message to every observer registered for the activity's class
or an ancestor of it, the nearest class first. A commit reported as a false conflict is recorded
and SHALL NOT be handed over. A session opened with a hook that does not record SHALL hand over an
activity that is stored nowhere. A session opened with a hook SHALL await it after each commit
whose confirmation held, with the completed activity and the session, and an error of the hook
SHALL be logged and SHALL NOT fail the commit. An observer's error SHALL be logged and the other observers SHALL
still run; it SHALL NOT undo or fail the commit. With no bus the activity SHALL still be recorded.

#### Scenario: a specialised transition
- **GIVEN** an observer registered for `Transition` and a consumer class `ApproveBook is_a: Transition`
- **WHEN** an `ApproveBook` command commits
- **THEN** the observer receives one message: the `ApproveBook` activity with its generations

#### Scenario: a failing observer
- **GIVEN** two observers of `Activity`, the first of which raises an error
- **WHEN** any command commits
- **THEN** the error is logged and the second observer still runs

#### Scenario: a false conflict
- **GIVEN** a commit that applied, and an observer of `Activity`
- **WHEN** another writer overwrote every graph it wrote before the confirmation, so the caller sees a conflict
- **THEN** the activity is recorded and the observer receives nothing

### Requirement: A command goes to the nearest handler

The bus SHALL hand a command to the handler of its nearest class that has one and SHALL raise that
handler's error to the caller. A command with no handler along its class hierarchy SHALL be refused
with an error naming its class. The toolkit SHALL provide the handlers of `Transition`,
`PostComment` and `PostReply`; a consumer MAY replace them. A command SHALL be recorded by one
commit: a second commit serving the same command SHALL be refused.

#### Scenario: an extension without its own handler
- **GIVEN** `ApproveBook is_a: Transition` and no handler registered for `ApproveBook`
- **WHEN** an `ApproveBook` command is handled
- **THEN** the toolkit's `Transition` handler runs it, and the stored activity is an `ApproveBook`

#### Scenario: a standard command without a handler
- **WHEN** a `DeleteFile` command is handled by a bus with the toolkit's handlers only
- **THEN** it is refused with an error naming `DeleteFile`

### Requirement: The toolkit fills the provenance of a command

A command carrying a value for a slot the toolkit fills SHALL be refused before anything is
written. Those slots are its start, end and principal, its generations and invalidations, for a
transition its two states, its comment and the principals it released, and for an assignment the
principals it assigned and the principals it released. The generator SHALL refuse a consumer class
that redefines such a slot,
and a consumer class other than an activity whose slot ranges over a consumer activity class that is
no aggregate root.

#### Scenario: a forged principal
- **WHEN** a command naming another principal as its agent is handled
- **THEN** it is refused and nothing is written

### Requirement: A command's record carries only its own statements

A command's record (a `Served`) SHALL carry only statements about its own activity or about blank
nodes, and SHALL be refused when it carries a statement about another subject that is not a blank
node, a type, a slot the session fills, an IRI that is not a `urn:uuid:` UUID, or a class the schema
does not have. A `Served` SHALL serve one commit: it SHALL be spent when its commit's request is
sent, whether the store accepts or refuses it, and a second commit serving it SHALL be refused. A
commit that sends nothing (an empty one) SHALL NOT spend it, so a helper that commits before there is
anything to write does not use up its command. A unit of work in batch mode SHALL record one
activity per batch.

#### Scenario: a statement about another resource
- **GIVEN** a `ShelveBooks` record that also states a title for a book that is not a blank node
- **WHEN** a commit serves it
- **THEN** it is refused and nothing is written

#### Scenario: a spent record
- **GIVEN** a `ShelveBooks` record that ada's commit served and that was refused as a conflict
- **WHEN** a second commit serves the same record
- **THEN** it is refused

#### Scenario: an empty commit spends nothing
- **GIVEN** a `ShelveBooks` handler whose unit of work commits once with nothing to write
- **WHEN** it then adds a book and commits again
- **THEN** the second commit is recorded as the command, once

#### Scenario: a batched unit of work
- **GIVEN** a unit of work in batch mode that adds two batches of books, with no command
- **WHEN** it commits
- **THEN** two activities are recorded, one per batch

### Requirement: Messages raised while handling stay bounded

Commands sent by observers SHALL be handled in the same `handle` call, after the current message,
up to a limit of commands per call; past the limit the call SHALL stop with an error naming it. An
observer of a commit made outside a `handle` call SHALL NOT be able to send a command.

#### Scenario: a loop
- **GIVEN** an observer of `ShelveBooks` that sends a `ShelveBooks` command
- **WHEN** a `ShelveBooks` command is handled
- **THEN** the call stops with an error naming the limit

### Requirement: A commit made through a service agent names the agent

When a commit is made in a session checked for a caller who acts through a service agent, its
activity SHALL be associated with both the user and the agent, SHALL name the agent as its
service agent, and SHALL state that the agent acted on the user's behalf
(`prov:actedOnBehalfOf`). A commit made with no agent SHALL record its activity as before, and
activities recorded before SHALL stay as they are.

#### Scenario: an assistant replaces a book
- **GIVEN** an editor and an assistant agent whose ceiling allows `modify`
- **WHEN** the assistant replaces book b1 for the editor
- **THEN** one `Replace` activity is recorded, associated with the editor and the assistant, the
  assistant named as its service agent and as having acted on the editor's behalf

#### Scenario: a user's own replace
- **WHEN** the editor replaces book b1 through the HTTP API with no agent
- **THEN** the `Replace` activity is associated with the editor only and names no service agent

### Requirement: An activity id is minted in one place

The toolkit SHALL mint every activity id, whether for a command, a toolkit-written activity or the
activity a commit records when it serves no command, through one function of the provenance theme,
and SHALL hold the `urn:uuid:` prefix in one constant, below the iris theme, that the iris policy,
the provenance theme and commit markers share. A developer check SHALL fail, naming module and
line, on a UUID drawn in a module of `rdf_persistence/` (generated code and the testkit excluded)
that is not listed with the kind of id it draws: activity ids (the one provenance module),
resource ids (the IRI policy), blank-node skolem ids, commit markers and aggregate versions; and
on a `urn:uuid:` string constant outside the iris domain, docstrings and generated code excluded.

#### Scenario: a second mint site
- **WHEN** a module of the collaboration theme builds an activity with an id from `uuid.uuid4()`
- **THEN** the developer checks fail and name the module and line

#### Scenario: a second prefix literal
- **WHEN** a module outside the iris domain writes the literal `urn:uuid:`
- **THEN** the developer checks fail and name the module and line

#### Scenario: ids are unchanged
- **WHEN** a commit serves a command, and another commit serves none
- **THEN** each recorded activity's IRI has the form it had before this change: the command's `urn:uuid:` id, and the policy's activity template filled with a fresh UUIDv4

### Requirement: The record of a commit is kept across the provenance graph and the comment activity graph

A record's *comment statements* SHALL be kept in the *comment activity graph*, the others in the
provenance graph: those about or linking a part whose entity a part gives no class, one the schema
does not know or a comment's (`oa:Annotation`, or the IRI of a class below `Comment`), those naming
that entity or an earlier comment, every `rp:replies_to` and `rp:transition_comment`, and a comment
command's types and own slots. Its *home graph* holds `a rp:Activity` and the relay mark.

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

#### Scenario: a command that names an aggregate of an earlier commit
- **GIVEN** a book in the library, and <aggregate> that an earlier commit stored
- **WHEN** a command that names that aggregate, in `rp:used_resource` or a slot of its own, replaces
  the book
- **THEN** the <graph> holds the statement that names it, and the provenance graph holds the
  activity, its type and the book's parts

  Examples:
    | aggregate                             | graph                  |
    | a comment                             | comment activity graph |
    | a comment that a later commit removed | comment activity graph |
    | another book                          | provenance graph       |

#### Scenario: the read of what a command names fails
- **GIVEN** a command that replaces a book and names a comment that an earlier commit stored
- **WHEN** the store does not answer the read that tells what the command names
- **THEN** the commit is refused as an unavailable store and nothing of it is stored
- **AND** the same command can be sent again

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
    | aggregate                                                                             | treatment      |
    | a comment of an application class below the comment class, whatever its class IRI     | a comment part |
    | an application's own aggregate typed `oa:Annotation`                                  | a comment part |
    | an aggregate with no class                                                            | a comment part |
    | an aggregate of a class the running schema does not know                              | a comment part |

#### Scenario: the comment activity graph is kept
- **GIVEN** a comment activity that names a book
- **WHEN** the book is removed
- **THEN** the record stays in the comment activity graph, which is not listed, counted as a referrer
  or swept

### Requirement: A record reads the same wherever its statements are kept

The event stream, the subscription, the history and the message bus SHALL read the provenance graph
and the comment activity graph as one record. The message bus SHALL give its activities whole; the
others SHALL give each caller what `rp-events` and `rp-service-api` state. An activity IRI SHALL
identify one record across the two graphs. A record SHALL have at most one relay mark, in its home
graph, but one offered to the stream before the bus took it SHALL keep `relayedAt` beside the other.

#### Scenario: the same activities for a consumer
- **GIVEN** a comment-only record, a mixed record and a record with no comment
- **WHEN** they are read from the event stream, the subscription, the history and the message bus
- **THEN** each reads every activity with all its generations, invalidations and statements,
  whichever graph holds each statement
- **AND** who is given each activity, and how much of it, is decided as `rp-events` and
  `rp-service-api` state

#### Scenario: an id taken in the comment activity graph
- **GIVEN** a comment-only record with activity IRI A
- **WHEN** a commit serves a command with IRI A
- **THEN** the commit is refused as a conflict naming A and nothing is written

#### Scenario: a mark relayed twice
- **GIVEN** a comment-only record that waits to be relayed
- **WHEN** the record is marked as relayed, and then marked as relayed again
- **THEN** the comment activity graph holds one relay mark for the record and the provenance graph
  holds none

#### Scenario: a record offered before it is relayed
- **GIVEN** a record that waits to be relayed
- **WHEN** it is marked as offered, and later as relayed
- **THEN** its home graph holds `pendingSince` and `relayedAt` in between, and afterwards only that
  `relayedAt`, with the time it was offered
