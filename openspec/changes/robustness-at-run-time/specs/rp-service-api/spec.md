## ADDED Requirements

### Requirement: A generic write reads the aggregate once

A generic create or replace SHALL open one tenant session for the request and, for a replace,
SHALL read the aggregate's graph once before the write, using that read for the class check, the
write transformers and the values the service keeps; it SHALL read the graph once more to answer.
Its answers and refusals SHALL be those it gave before. A weak or multi-tag `If-Match`, and a
write to the tenant's root, MAY open their own session as before.

#### Scenario: a replace of a class with a descendant and a write transformer
- **GIVEN** a stored aggregate whose class has a descendant and a write transformer
- **WHEN** a client replaces it at the version it read
- **THEN** one tenant session was opened, the aggregate's graph was read once before the write and
  once after, and the answer is the stored aggregate with its new version

#### Scenario: a create with a write transformer
- **GIVEN** a class with a write transformer
- **WHEN** a client creates an aggregate of it
- **THEN** one tenant session was opened

#### Scenario: an aggregate of another class
- **GIVEN** a stored aggregate of one class, and a path served for a class with a descendant
- **WHEN** a client replaces the aggregate through that path
- **THEN** the answer is 404 after one read, and nothing was written
