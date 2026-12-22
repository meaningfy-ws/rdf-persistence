## MODIFIED Requirements

### Requirement: Dump and restore keep the service answering

A dump SHALL write its archive, and a restore SHALL read its archive and parse, rewrite and
serialise the tenant's quads, in a worker thread, never on the event loop. A cancelled dump or
restore SHALL close the archive only after the thread step that uses it has returned. A dump that
fails while it writes SHALL leave an archive without the tar's end, which a restore refuses. A dump
or restore SHALL remove the temporary files it made, whether it succeeds or fails.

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

## ADDED Requirements

### Requirement: Dump and restore stream a tenant's quads

A dump SHALL pass the store's export stream to the archive through a temporary file, never holding
the tenant's quads whole in memory. A restore of a dump at the service's running versions SHALL
check the quads from a temporary file in batches before creating anything, never parsing them
into one dataset, and SHALL import them in one streamed request.

#### Scenario: a restore imports in chunks
- **GIVEN** a dump at the running versions of a tenant with books
- **WHEN** it is restored on a store that records each imported chunk, and the whole-dataset reader fails if called
- **THEN** the store received more than one chunk in one import, and the new tenant reads back as the original

#### Scenario: an export that fails half way
- **GIVEN** a store whose export stream fails after its first chunk
- **WHEN** a tenant is dumped
- **THEN** the dump raises the store's error and the sink received nothing

#### Scenario: an import that fails half way
- **GIVEN** a store whose import fails after the first chunk is sent
- **WHEN** a dump is restored
- **THEN** the restore raises the store's error, no access record exists, and the new database and bucket are gone
