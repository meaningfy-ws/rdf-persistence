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
`json-ld`), `application/sparql-query` for `rq` and `sparql`, `application/sparql-update` for `ru`,
the standard library's built-in types for the rest, and `application/octet-stream` for a
file with no name, no suffix or an unknown one. Without the annotation the part's `Content-Type` is
stored, as today. A file already stored SHALL keep its `media_type` until its bytes are replaced.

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
`FileCommit` (tenant, aggregate IRI, version, principal, the change: `upload`, `replace` or
`document`, and `previous`) after an upload, a replacement of the bytes or a document-only change
through the kit has committed, in class order, before the answer. `previous` SHALL be the file
aggregate as it was before the change, as the model of its stored class, read by the write itself;
it SHALL be absent after an upload, and absent with a `warning` logged when the earlier aggregate
does not decode. Each callback SHALL receive its own copy of the record, `previous` included. A
callback that raises SHALL be logged at `warning` and SHALL change neither the answer nor the
callbacks after it. A refused write SHALL call none, and a removal SHALL call no `after_commit`
callback. A callback SHALL run at most once and is lost if the process stops between the commit and
the call (DEC-3).

#### Scenario: an upload calls the callback once
- **GIVEN** a callback on a file class
- **WHEN** a file is uploaded
- **THEN** the callback runs once with the change `upload`, the version the answer's `ETag` names and no `previous`

#### Scenario: a failing callback does not change the answer
- **GIVEN** a callback that raises
- **WHEN** a file is uploaded
- **THEN** the answer is 201 and a warning is logged

#### Scenario: a refused upload calls nothing
- **WHEN** an upload is refused
- **THEN** no callback runs

#### Scenario: a change names what it left behind
- **GIVEN** a callback on a file class and a stored file whose label is "first"
- **WHEN** its bytes are replaced with a document whose label is "second", and then its document is changed
- **THEN** the callback's record of the replacement holds a `previous` whose label is "first", and that of the document change one whose label is "second"

#### Scenario: an earlier aggregate that does not decode
- **GIVEN** a callback on a file class and a stored file whose aggregate does not decode as its model
- **WHEN** its document is changed
- **THEN** the answer is 200, the callback runs with no `previous`, and a warning is logged

#### Scenario: a removal calls no after_commit callback
- **GIVEN** an `after_commit` callback on a file class
- **WHEN** a file of that class is removed
- **THEN** the callback does not run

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

### Requirement: A callback runs after a file is removed

`install_service` SHALL take `after_removal`, keyed and checked as `after_commit`, whose callables
receive a `FileCommit` with the change `remove`, the version removed, the principal and, as
`previous`, the removed aggregate, once a file's removal through the kit has committed, before the
answer. A refused removal SHALL call none, and so SHALL a file removed with its referenced root,
with its tenant or through a session used directly. A failing callback SHALL be logged and SHALL
change nothing.

#### Scenario: a removal calls its callback
- **GIVEN** an `after_removal` callback on a file class and a stored file
- **WHEN** the file is deleted over the HTTP API
- **THEN** the answer is 204, and the callback runs once with the change `remove`, the version the file had and the removed aggregate as `previous`

#### Scenario: a removal over GraphQL
- **GIVEN** the same callback and a stored file, deletes switched on
- **WHEN** the file is deleted over GraphQL
- **THEN** the callback runs once with the change `remove`

#### Scenario: a refused removal calls nothing
- **GIVEN** the same callback
- **WHEN** a delete names a stale version
- **THEN** the answer is 409 and no callback runs

#### Scenario: a failing removal callback does not change the answer
- **GIVEN** an `after_removal` callback that raises, and a second one
- **WHEN** a file is deleted
- **THEN** the answer is 204, a warning is logged and the second callback runs

#### Scenario: a key that is no file class
- **WHEN** `install_service` is called with `after_removal` keyed by a class that is not a file class
- **THEN** it raises `ValueError` naming the key

### Requirement: A fill hook fills a file's slots from its bytes

`install_service` SHALL take `file_fills`, mapping a served file class to one callable, called as
`(file_name, media_type, content, graph)` on every upload and replacement of the bytes, after the
validators and before the bytes are put; `graph` SHALL be the parsed bytes of a class that loads a
graph, else `None`. Its answer, a mapping of filled slots' (`rp_derived`) JSON names to values,
SHALL be stored in the file's own commit; a slot it leaves out SHALL be empty.

#### Scenario: an upload fills the slots in its one commit
- **GIVEN** a file class that loads its bytes as a graph and names `label` and `description` as filled, with a fill hook that answers the count of statements and the file's name
- **WHEN** a Turtle file of two statements is uploaded with a document that names neither slot
- **THEN** the answer is 201 with both slots filled, and a read answers the same document at the version the answer's `ETag` names

#### Scenario: a replacement fills the slots again
- **GIVEN** a stored file of that class
- **WHEN** its bytes are replaced with a file of three statements
- **THEN** the filled slots hold the hook's answer for the new bytes, at the version the answer's `ETag` names

#### Scenario: a class with no filled slot behaves as before
- **GIVEN** a file class that names no filled slot, and no fill hook
- **WHEN** a file is uploaded with a document that sets its label
- **THEN** the label is stored as sent

### Requirement: A fill hook that fails stores nothing

A fill hook that raises `InvalidBody` SHALL answer `422`, and a `RuleRefusal` its own problem; any
other exception, an answer that is no mapping or one that names a slot that is not filled SHALL
answer `500` naming the hook; a value the class's shapes refuse SHALL answer `422`. In each case
neither a blob nor an aggregate SHALL be stored, and a replacement SHALL leave the earlier bytes
and values.

#### Scenario: a hook that refuses
- **GIVEN** a fill hook that raises `InvalidBody`
- **WHEN** a file is uploaded
- **THEN** the answer is 422, and neither a blob nor an aggregate is stored

#### Scenario: a hook that crashes or answers another slot
- **GIVEN** a fill hook that raises `KeyError`, or answers a slot that is not filled
- **WHEN** a file is uploaded
- **THEN** the answer is 500, and neither a blob nor an aggregate is stored

#### Scenario: a required filled slot left out
- **GIVEN** a fill hook whose answer leaves out a filled slot the class requires
- **WHEN** a file is uploaded
- **THEN** the answer is 422, and neither a blob nor an aggregate is stored

#### Scenario: a failed fill on a replacement
- **GIVEN** a stored file of a class with filled slots and a fill hook that now refuses
- **WHEN** its bytes are replaced
- **THEN** the answer is 422, and a read shows the earlier values, digest and version

### Requirement: A document does not set a filled slot

A `document` that names a filled slot SHALL be refused with `422` on an upload, a replacement of
the bytes and a document-only change. A document-only change SHALL run no fill hook and SHALL keep
the stored values of the filled slots.

#### Scenario: a document that names a filled slot
- **GIVEN** a file class that names `label` as filled
- **WHEN** an upload, a replacement of the bytes or a document-only change sends a document that names `label`
- **THEN** the answer is 422 naming the slot, and nothing is stored or changed

#### Scenario: a document-only change keeps the filled slots
- **GIVEN** a stored file of that class
- **WHEN** its document is changed
- **THEN** the filled slots hold what they held, and the fill hook has not run

### Requirement: Filled slots and fill hooks are checked at start-up

`install_service` SHALL raise `ValueError` naming the class when a served file class names filled
slots and has no fill hook, when a key of `file_fills` is no served file class that names filled
slots, when a filled slot is one the service sets or one that holds its values, and when a concrete
class of a served file class's family names other filled slots than it.

#### Scenario: filled slots with no hook
- **WHEN** `install_service` is called for a schema whose served file class names filled slots, with no fill hook for it
- **THEN** it raises `ValueError` naming the class and the slots

#### Scenario: a hook for a class that names no filled slot
- **WHEN** `install_service` is called with `file_fills` keyed by a class that names no filled slot, or that is no served file class
- **THEN** it raises `ValueError` naming the key

#### Scenario: a filled slot the service sets
- **WHEN** `install_service` is called for a schema whose served file class names `sha256` as filled
- **THEN** it raises `ValueError` naming the class and the slot
