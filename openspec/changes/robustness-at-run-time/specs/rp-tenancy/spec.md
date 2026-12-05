## ADDED Requirements

### Requirement: Dump and restore keep the service answering

A dump SHALL write its archive, and a restore SHALL read its archive and parse, rewrite and
serialise the tenant's quads, in a worker thread, never on the event loop. A cancelled dump or
restore SHALL close the archive only after the thread step that uses it has returned. A dump that
fails while it writes SHALL leave an archive without the tar's end, which a restore refuses.

#### Scenario: the archive is written off the event loop
- **GIVEN** a tenant with books and two blobs
- **WHEN** it is dumped to a sink that records the thread of each write
- **THEN** no write ran on the event loop's thread
- **AND** the archive restores into a tenant that reads back as the original

#### Scenario: the archive is read off the event loop
- **GIVEN** a dump archive of a tenant with books
- **WHEN** it is restored from a source that records the thread of each read
- **THEN** no read ran on the event loop's thread, and the quads were rewritten and serialised off it

#### Scenario: a dump cut by a failing sink
- **GIVEN** a sink that fails on its third write
- **WHEN** a tenant is dumped to it
- **THEN** the dump raises the sink's error
- **AND** a restore of the bytes written is refused because the archive has no `end` member

#### Scenario: a restore cancelled while it reads
- **GIVEN** a restore reading its archive in a worker thread
- **WHEN** the caller cancels it
- **THEN** the archive is closed after the read returns, and no tenant, database or bucket is left
