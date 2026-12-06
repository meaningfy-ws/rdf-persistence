## MODIFIED Requirements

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
