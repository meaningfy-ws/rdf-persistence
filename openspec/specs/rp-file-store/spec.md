# rp-file-store Specification

## Purpose
Files of a tenant kept byte for byte over S3, apart from the RDF they belong to.

## Requirements

### Requirement: Files are kept byte for byte, per tenant, over S3

The file store SHALL put, get and delete a blob by a random key in the tenant's bucket over the S3
protocol, return exactly the bytes stored, and never create a missing bucket on put.

#### Scenario: round trip
- **WHEN** a scan is put and then read back from Garage
- **THEN** the bytes and their SHA-256 are identical

#### Scenario: a put after the tenant is gone
- **WHEN** a blob is put into the bucket of a deleted tenant
- **THEN** the put fails and no bucket is created

### Requirement: A file class sets its own byte limit

A `StoredFile` class SHALL be able to set its own byte limit with the class annotation
`rp_max_file_bytes` (DEC-1), on itself or an `is_a` ancestor. The effective limit SHALL be the
smaller of that value and the setting `max_file_bytes`, and the setting alone when no class of the
chain carries the annotation. An upload or a replacement whose `Content-Length` passes the effective
limit plus `max_body_bytes` SHALL be refused with `413` before its body is read, a chunked one as
soon as it passes that bound, and a `file` part over the effective limit SHALL be `413`; nothing
SHALL be stored.

#### Scenario: a per-class limit
- **GIVEN** a class with `rp_max_file_bytes` below the service's `max_file_bytes`
- **WHEN** a file larger than the class limit is uploaded with its `Content-Length`
- **THEN** the upload is refused with 413 unread and nothing is stored

#### Scenario: a class limit above the setting
- **GIVEN** a class with `rp_max_file_bytes` above the service's `max_file_bytes`
- **WHEN** a file between the two is uploaded
- **THEN** the upload is refused with 413 and nothing is stored

#### Scenario: no annotation keeps today's limit
- **GIVEN** a class without `rp_max_file_bytes`
- **WHEN** a file up to `max_file_bytes` is uploaded
- **THEN** it is stored as before

### Requirement: A file class takes the media type from the extension

A `StoredFile` class carrying `rp_media_type_from_extension: true`, on itself or an `is_a`
ancestor, SHALL store as `media_type` the type the toolkit's table gives the file name's last
suffix, case ignored, whatever `Content-Type` the part carries. The table SHALL give each `RdfFormat`
member's media type for the suffixes of that format (`ttl`, `nt`, `rdf`, `owl`, `jsonld`,
`json-ld`), the standard library's built-in types for the rest, and `application/octet-stream` for a
file with no name, no suffix or an unknown one. Without the annotation the part's `Content-Type` is
stored, as today. The table SHALL also give `application/sparql-query` for `rq` and `sparql` and
`application/sparql-update` for `ru`, and a file already stored SHALL keep its `media_type` until its
bytes are replaced.

#### Scenario: the extension wins over the client's type
- **GIVEN** a class with `rp_media_type_from_extension: true`
- **WHEN** `catalogue.ttl` is uploaded as `application/pdf`
- **THEN** the stored `media_type` is `text/turtle`

#### Scenario: a SPARQL query file
- **GIVEN** a class with `rp_media_type_from_extension: true`
- **WHEN** `count.rq` is uploaded as `application/pdf`
- **THEN** the stored `media_type` is `application/sparql-query`, and the content is served with it as an attachment

#### Scenario: an unknown extension
- **GIVEN** the same class
- **WHEN** `notes.zzz` is uploaded
- **THEN** the stored `media_type` is `application/octet-stream`

### Requirement: A file validator sees the bytes before they are stored

`install_service` SHALL take `file_validators`, a mapping from the name of a class that is or
derives from `StoredFile` and is a served root class or an ancestor of one, to callables called as `(file_name, media_type, content)` on every
upload and every replacement of the bytes of a root of that class or a class derived from it, the
most general class's first, after the media type is decided and before the bytes are put (DEC-3).
A validator SHALL only refuse: `InvalidBody` answers `422`, a `RuleRefusal` its own problem, any
other exception `500` naming the validator, and a result other than `None` is a `TypeError`. A
refused file SHALL leave neither a blob nor an aggregate. A key that is no such class SHALL stop
`install_service` with a `ValueError` naming it. A document-only change SHALL run no file validator.

#### Scenario: a validator refuses the bytes
- **GIVEN** a validator on a file class that refuses an empty file with `InvalidBody`
- **WHEN** an empty file is uploaded
- **THEN** the answer is 422, and neither a blob nor an aggregate is stored

#### Scenario: a validator that crashes
- **GIVEN** a validator that raises `KeyError`
- **WHEN** a file is uploaded
- **THEN** the answer is 500, the error names the validator, and nothing is stored

#### Scenario: an unknown key
- **WHEN** `install_service` is called with `file_validators` keyed by a class that is not a file class
- **THEN** it raises `ValueError` naming the key

### Requirement: An RDF file class loads its bytes as the aggregate's graph

A `StoredFile` class carrying `rp_load_as_graph: true` SHALL, on upload and on a replacement of the
bytes, parse the bytes as the `RdfFormat` whose media type is the stored one and register the parsed
graph as the aggregate's only loaded graph in the same commit as the aggregate, so that a replacement
empties the graph loaded before. A stored media type that names no `RdfFormat` SHALL be `415` before
the bytes are put; bytes that do not parse SHALL be `422`, with no aggregate written and the blob
deleted.

#### Scenario: an upload loads the graph
- **GIVEN** a class with `rp_load_as_graph: true`
- **WHEN** a Turtle file is uploaded
- **THEN** the aggregate has one loaded graph, isomorphic to the file

#### Scenario: a replacement leaves no stale graph
- **GIVEN** an aggregate of that class with a loaded graph
- **WHEN** its bytes are replaced with another Turtle file
- **THEN** the new graph is its only loaded graph and the earlier one is empty

#### Scenario: bytes that do not parse
- **WHEN** a file of that class that is not valid Turtle is uploaded as `text/turtle`
- **THEN** the answer is 422, and neither a blob nor an aggregate is stored

#### Scenario: a media type that is no RDF format
- **WHEN** a PDF is uploaded to that class
- **THEN** the answer is 415 naming the accepted media types, and nothing is put

### Requirement: A callback runs after a file commit

`install_service` SHALL take `after_commit`, keyed as `file_validators`, whose callables receive a
`FileCommit` (tenant, aggregate IRI, version, principal and the change: `upload`, `replace` or
`document`) after an upload, a replacement of the bytes or a document-only change through the kit
has committed, in class order, before the answer. A callback that raises SHALL be logged at
`warning` and SHALL change neither the answer nor the callbacks after it. A refused write and a
removal SHALL call none. A callback SHALL run at most once and is lost if the process stops between
the commit and the call (DEC-3).

#### Scenario: an upload calls the callback once
- **GIVEN** a callback on a file class
- **WHEN** a file is uploaded
- **THEN** the callback runs once with the change `upload` and the version the answer's `ETag` names

#### Scenario: a failing callback does not change the answer
- **GIVEN** a callback that raises
- **WHEN** a file is uploaded
- **THEN** the answer is 201 and a warning is logged

#### Scenario: a refused upload calls nothing
- **WHEN** an upload is refused
- **THEN** no callback runs

### Requirement: An aggregate validator reads a stored file

The reader an aggregate validator receives SHALL offer `file_content(iri)`: `None` when there is no
aggregate at `iri` the writer may read, this transaction removed it, or it keeps no file; else the
bytes of its file, read after its version is relied on, so the commit fails with a conflict when the
file's aggregate changes before it (DEC-4). A stored size over the effective limit of the file's
class SHALL be refused unread with `PayloadTooLarge`.

#### Scenario: a validator checks a write against a stored file
- **GIVEN** a stored CSV file whose header lacks the column `isbn`, and an aggregate validator that refuses a write naming a column the referenced file's header lacks
- **WHEN** a write names that file and the column `isbn`
- **THEN** the answer is 422 and nothing is written

#### Scenario: a file the writer may not read
- **WHEN** a validator asks for the file of an aggregate the writer may not read
- **THEN** it receives `None`

### Requirement: A file replacement takes one session

For a replacement of a file's bytes and a document-only change, the file service SHALL read the
stored aggregate, check its class and write it in one session; the route's own lookup of the
current version for an `If-Match` of `*` or of several tags is apart from it.

#### Scenario: one session per replacement
- **GIVEN** an `If-Match` holding one strong entity tag
- **WHEN** a file's bytes are replaced, and then its document is changed
- **THEN** the file service opens one tenant session for each

### Requirement: The content of a file is streamed

The content route SHALL read a file's blob into a spooled buffer and send it in chunks, so it holds
at most the buffer's in-memory part; a missing blob SHALL be `404` before any byte of the body is
sent.

#### Scenario: a large file read back
- **WHEN** the content of a 20 MiB file is read
- **THEN** the answer holds the same bytes, with the headers the content route sets

#### Scenario: a missing blob
- **GIVEN** a file whose blob is gone
- **WHEN** its content is read
- **THEN** the answer is 404 and carries no body byte of the file

### Requirement: The file store streams a blob

The file store SHALL write a blob from a binary file object and read a blob into one, byte for byte,
with the same bucket checks as `put` and `get`: a missing bucket is never created, a missing blob is
`NotFound`.

#### Scenario: a streamed round trip
- **WHEN** a 20 MiB file is written from a file object into Garage and read back into another
- **THEN** the bytes and their SHA-256 are identical

#### Scenario: a streamed put after the tenant is gone
- **WHEN** a blob is written from a file object into the bucket of a deleted tenant
- **THEN** the write fails and no bucket is created

### Requirement: An upload holds a bounded amount of memory

The service SHALL parse an upload's body as it arrives, keeping the `file` part in a spooled file
of 1 MiB in memory and the rest on disk; it SHALL hold the whole file in memory only for a class
with a file validator or a graph load, and then at most once and at most the class's effective
limit (DEC-6).

#### Scenario: a large upload without checks
- **GIVEN** a file class with no file validator and no graph load
- **WHEN** a 10 MiB file is uploaded
- **THEN** the parse and the put hold less than 4 MiB at their peak

#### Scenario: a boundary RFC 2046 does not allow
- **WHEN** an upload's `Content-Type` names an empty boundary, or one of more than 70 characters
- **THEN** the answer is 422 and nothing is stored

### Requirement: A cancelled upload leaves no blob

When an upload or a replacement is cancelled after its bytes are put and before its write commits,
the service SHALL delete the blob before the cancellation goes on; when the write has committed, the
stored aggregate names the blob and the service SHALL keep it.

#### Scenario: the client goes away during the write
- **GIVEN** an upload whose bytes are put and whose write is in progress
- **WHEN** the request is cancelled
- **THEN** the blob is deleted

#### Scenario: the client goes away after the commit
- **GIVEN** an upload whose write has committed and whose answer is not yet sent
- **WHEN** the request is cancelled
- **THEN** the blob stays, as the stored aggregate names it
