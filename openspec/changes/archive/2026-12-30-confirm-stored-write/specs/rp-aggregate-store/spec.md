## ADDED Requirements

### Requirement: A commit that cannot be confirmed is not reported as a store fault

When a confirming read of an accepted commit fails with a store fault, the session SHALL make the
confirming reads once more, the only case in which the one `ASK` of a commit is asked twice. When
they fail with a store fault again, it SHALL raise `CommitUnconfirmed`, a `StoreUnavailable` saying
the change may be stored, and SHALL NOT hand the commit to its hook; a stored activity SHALL stay
pending for the relay. Any other error SHALL be raised as it is.

#### Scenario: a fault at one moment
- **GIVEN** a stored book at version v1 and a store that fails the first read after the next update
- **WHEN** the book is replaced
- **THEN** the commit returns the new version, the book is stored at it, and the session's hook
  receives the `Replace` activity once

#### Scenario: the store keeps failing
- **GIVEN** a stored book at version v1 and a store that fails the first two reads after the next update
- **WHEN** the book is replaced
- **THEN** the commit raises `CommitUnconfirmed`, the session's hook receives nothing, and once the
  store answers again the book is found stored at a new version with its activity pending

#### Scenario: a refused commit with a fault at one moment
- **GIVEN** a stored book that another writer replaced after it was read, and a store that fails
  the first read after the next update
- **WHEN** the book is replaced at the version read
- **THEN** the commit raises a conflict naming the book and the stored book is the other writer's

#### Scenario: over the HTTP API
- **GIVEN** a service whose store fails the first two reads after the next update
- **WHEN** a client replaces a book with `PUT` and then reads it with `GET`
- **THEN** the `PUT` is answered 503 with the problem type `unavailable`, and the `GET` shows the
  value the `PUT` sent, at a new version
