# rp-events Specification

## Purpose
Aggregate events across the process boundary: the commit's activity is the outbox entry, a relay
publishes it at least once to a broker, incoming events from other deployments reach the message
bus, and a reader follows a tenant's changes over server-sent events, seeing only what it may read.
Created by archiving change aggregate-events (2026-11-16).

## Requirements

### Requirement: A committed change is pending publication atomically

Every commit that records an activity (capability `rp-messages`) SHALL mark it pending publication
in the same update, so that a refused commit leaves no pending activity and a successful one
always does. Activities recorded before this capability are never pending.

#### Scenario: a stale write records nothing
- **GIVEN** a stored book and a session holding an old version of it
- **WHEN** the session's replace is refused as stale
- **THEN** no activity is pending for that replace

#### Scenario: a restore publishes nothing again
- **GIVEN** a tenant dump holding a pending activity
- **WHEN** the dump is restored as a new tenant
- **THEN** the restored activity is not pending

### Requirement: Events reach the bus at least once, in order per aggregate

The relay SHALL publish every pending activity to the event bus at least once, as the generated
JSON of its class with an envelope naming the tenant, the origin deployment, the class and the
JSON-LD context link, in commit order for each aggregate, including activities left pending by a
crash of the service.

A commit that applied but whose caller was told `Conflict` because another writer overtook it
(atomic-commit) SHALL be published like any other, since its change happened.

#### Scenario: a crash between commit and publish
- **GIVEN** a book commit whose activity is pending
- **WHEN** the service stops and starts again
- **THEN** a subscriber receives that activity

#### Scenario: events of one aggregate arrive in order
- **GIVEN** two replaces of one book, both pending
- **WHEN** the relay publishes them
- **THEN** the replace that generated the older version arrives first

### Requirement: Incoming events reach the message bus

A message from another deployment SHALL be handed to the message bus's observers with a session on
its tenant; a message of the receiving deployment's own origin SHALL NOT be handed again.

#### Scenario: another deployment's commit
- **GIVEN** two deployments on one broker and an observer of `Replace` in the second
- **WHEN** the first deployment replaces a book
- **THEN** the second deployment's observer receives the activity once

### Requirement: Server-sent events respect access

A client following a tenant's events SHALL receive only the parts of each activity about aggregates
it may read, and no activity of which no part is left. A delete SHALL reach a follower only when
the policy lets it read the aggregate as it stood before the delete, and SHALL carry the deleted
aggregate's IRI and no statement of its content. Delivery SHALL be at least once, in order per
aggregate, and resumable for 7 days. A grant revoked or a Prohibition added SHALL take effect on
the stream within `access_ttl_seconds`.

#### Scenario: a hidden aggregate
- **GIVEN** a reader with a Prohibition of `read` on one book, following the tenant's events
- **WHEN** that book and another are replaced
- **THEN** the reader receives the other book's event only

#### Scenario: resuming a stream
- **GIVEN** a reader whose stream ended after event A, and two later commits
- **WHEN** the reader reconnects with `Last-Event-ID` A within 7 days
- **THEN** the reader receives the two later events, each once, then live events

#### Scenario: a delete the follower may see
- **GIVEN** a reader following the tenant's events
- **WHEN** an editor deletes a book the reader may read
- **THEN** the reader receives the delete with the book's IRI and none of its title or other values

#### Scenario: a delete the follower may not see
- **GIVEN** a reader with a Prohibition of `read` on one book, following the tenant's events
- **WHEN** an editor deletes that book
- **THEN** the reader receives no event of it

#### Scenario: a revoked grant
- **GIVEN** a reader following the tenant's events, and `access_ttl_seconds` of 1
- **WHEN** its grant is removed and, 2 seconds later, a book is replaced
- **THEN** the reader receives no event of the replace

### Requirement: Open streams hear commits while the broker is down

While publishing to the event bus fails, a stream open over `rp-events` or the GraphQL subscription
SHALL receive each commit it may read, in order per aggregate. The activity SHALL stay pending and
SHALL reach the bus, in the same order, once the bus takes it; the relay SHALL NOT offer it to the
streams again then. A resume SHALL find an activity offered this way, in the order it was offered.

#### Scenario: the commits of an outage
- **GIVEN** a reader following the tenant's events, and a broker that refuses every message
- **WHEN** a book is replaced three times, the broker comes back, and the book is replaced again
- **THEN** the reader receives the four events, each once and in order
- **AND** a reader that resumes after the first receives the other three in the same order

#### Scenario: a resume during an outage
- **GIVEN** a broker that refuses every message, and a reader that received the first of three events
- **WHEN** the reader reconnects with that event's id while the broker is still down
- **THEN** the reader receives the two later events, each once, then live events

### Requirement: Open streams end when a signal stops the service

When SIGINT or SIGTERM reaches a service that runs in the main thread, every open stream SHALL end,
and one opened later SHALL end at once until the application starts again. The signal handler found
at start-up SHALL still be called. The end of an application's lifespan SHALL by itself end no
stream: a server stopped without a signal ends its streams by its own limit.

#### Scenario: a signal
- **GIVEN** a server with an open stream
- **WHEN** it receives SIGTERM or SIGINT
- **THEN** the stream ends, the handler found at start-up is called, and the server stops

#### Scenario: a start after a stop
- **GIVEN** a service that a signal stopped, which ended its streams
- **WHEN** the application starts again and a reader follows the tenant's events
- **THEN** the reader receives the next commit

#### Scenario: another run of the application goes on
- **GIVEN** one application run twice at once, as by two servers
- **WHEN** one of the two ends and a reader follows the tenant's events on the other
- **THEN** the reader receives the next commit

### Requirement: The event stream follows a comment's audience

The part of an activity about a comment SHALL reach a follower only when the comment's thread shows it
to them or, for one of another class (`rp-discussion`), its audience does, over `rp-events` and the
GraphQL subscription, live and on a resume. A comment no longer stored SHALL reach nobody. The other
parts SHALL be sent as usual. An activity whose parts all name a class of the schema that is no
comment's, and that names no other aggregate, SHALL cost no store query for this.

#### Scenario: a comment of any class
- **GIVEN** a librarian and a reader following a tenant, and comments stored with a class of their own
  below `Comment`, with no class, or with several
- **WHEN** one for librarians, a reply to it and one for everyone are stored
- **THEN** the librarian receives the three and the reader the last only, and nobody one deleted since

#### Scenario: each follower and its thread
- **GIVEN** a librarian and a reader following a tenant, live or on a resume
- **WHEN** comments for everyone, for librarians and for readers, and replies to them, are posted on a book
- **THEN** each follower receives the comments its thread of the book shows, and the book's next change

#### Scenario: a comment among other parts
- **GIVEN** a reader following a tenant
- **WHEN** one commit adds a comment for librarians and a comment for everyone
- **THEN** the reader receives the event with the comment for everyone only

#### Scenario: a comment changed and deleted
- **GIVEN** a comment for librarians, and a reader following the tenant
- **WHEN** the comment is changed, then deleted, and then a book is replaced
- **THEN** the first event the reader receives is the book's

### Requirement: The event stream sends a command to its comment's audience

When a command posted a comment that no thread shows the follower, or answers one, or a slot of it
names one, whichever commit stored it, the other parts of the activity SHALL be sent as a plain
`Activity` without the command's own slots. When its `used_resource` is such a comment, nothing SHALL
be sent. A workflow move SHALL be sent as a move made without a comment when no thread shows the
follower its comment. The thread SHALL be read when the event is sent.

#### Scenario: a comment saved with a book
- **GIVEN** a librarian and a reader following a tenant, live or on a resume
- **WHEN** one commit replaces a book and posts a comment or a reply, or its command names a comment
  it changes
- **THEN** a follower whose thread shows the comment receives the command, and any other the book's
  change as an `Activity`

#### Scenario: a command that names a comment stored before
- **GIVEN** a comment for librarians, and a librarian and a reader following a tenant, live or on a resume
- **WHEN** a commit replaces a book, and its command names the comment in `used_resource` or a slot of its own
- **THEN** the librarian receives the command
- **AND** the reader receives nothing for `used_resource`, and the book's change as an `Activity` for the other slot

#### Scenario: a command that names a record deleted since
- **GIVEN** a commit that replaced a book, whose command names in a slot of its own a record deleted since
- **WHEN** a follower resumes from before that commit
- **THEN** it receives the book's change as an `Activity` when the record was a comment, else the command

#### Scenario: a comment saved with a book, then deleted
- **GIVEN** a commit that replaced a book and posted a comment for everyone, and the comment deleted since
- **WHEN** a follower resumes from before that commit
- **THEN** it receives the book's change as an `Activity`

#### Scenario: a move whose comment is limited or removed since
- **GIVEN** a book moved with a comment, and the comment since limited to librarians, or removed
- **WHEN** the move is sent to a librarian and to a reader
- **THEN** both receive the move, its states, its time and who made it
- **AND** it names the comment to the librarian when the comment is limited, and to nobody when removed

### Requirement: The relay can be held still

`Relay.paused()` SHALL be an async context manager during which the relay runs no publication
round, so a caller can hold committed activities pending; a round that was due while it was held
SHALL run after the block ends, and leaving the block by an exception SHALL release the relay too.

#### Scenario: commits stay pending while the relay is held
- **GIVEN** a running relay and a book commit made inside `async with relay.paused()`
- **WHEN** the block is still open
- **THEN** the commit's activity is still pending

#### Scenario: the relay resumes after the block
- **GIVEN** an activity committed while the relay was held
- **WHEN** the block ends
- **THEN** a subscriber receives that activity

#### Scenario: a block that raises releases the relay
- **GIVEN** a held relay whose block raises an error
- **WHEN** a book is committed after the block
- **THEN** a subscriber receives that activity

### Requirement: The hub tells who follows a tenant and what they have not taken

`EventHub.followers(tenant)` SHALL return the number of streams subscribed to `tenant` now, and
`EventHub.backlog(tenant)` the number of activities offered to those streams that they have not
taken yet, summed over them; both SHALL be 0 for a tenant no stream follows, SHALL count no other
tenant, and SHALL change nothing. A test SHALL be able to wait on either through the testkit's
`wait_until_async`, reaching the hub as `ServiceKit.hub`, without reading the hub's private state.

#### Scenario: a stream follows
- **GIVEN** a reader's stream on tenant `t` opened and subscribed
- **WHEN** a test reads `kit.hub.followers(t)`
- **THEN** it is 1, and `followers` of another tenant is 0

#### Scenario: the stream leaves
- **GIVEN** the stream of the scenario above
- **WHEN** it has returned its events and left
- **THEN** `followers(t)` is 0

#### Scenario: offered and not taken
- **GIVEN** one follower of `t` whose stream has not read yet
- **WHEN** two activities of `t` are offered
- **THEN** `backlog(t)` is 2, and it is 0 once the stream has taken both

#### Scenario: a closed queue
- **GIVEN** one follower of `t` whose queue holds 2 activities and is full
- **WHEN** a third activity is offered
- **THEN** the follower is closed, and `followers(t)` and `backlog(t)` are 0
