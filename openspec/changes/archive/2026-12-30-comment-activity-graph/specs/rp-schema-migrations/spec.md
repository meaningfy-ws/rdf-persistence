## ADDED Requirements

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

The toolkit's metamodel SHALL be at version 4, with a migration from version 3 that moves every
stored comment activity from the provenance graph into the comment activity graph, placed as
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
- **GIVEN** a tenant already at version 4
- **WHEN** the migration runs again
- **THEN** nothing changes

#### Scenario: a dump at version 3 is restored
- **GIVEN** a dump of a tenant at version 3 with comment activities
- **WHEN** the dump is restored on a service at version 4
- **THEN** the new tenant is at version 4 with its comment activities in the comment activity graph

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
