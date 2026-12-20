## ADDED Requirements

### Requirement: A consumer may decline the file routes of named classes

`install_service` SHALL take `declined_file_classes`, a collection of names of served root classes
with the `StoredFile` mixin (DEC-2). A named class SHALL have none of the toolkit's file routes
(upload, content read, content replace, document change, delete) and no OpenAPI operation for them;
its read and listing routes SHALL stay; every other file class SHALL keep the toolkit's file routes.
A name that is no such class SHALL stop `install_service` with a `ValueError` naming it, and so SHALL
any name while `declined_routes` holds `files`. A consumer route on a declined class's file path
SHALL be served; one on a file path the toolkit serves SHALL stop the start-up naming
`declined_file_classes`.

#### Scenario: one class declined, the others served
- **GIVEN** two `StoredFile` classes and a service that declines the file routes of the first
- **WHEN** the service starts
- **THEN** it serves no upload route on the first class and the toolkit's file routes on the second

#### Scenario: the consumer serves the declined class
- **GIVEN** the first class declined and a consumer route for its upload added after `install_service`
- **WHEN** a caller posts to the first class's collection
- **THEN** the consumer route answers, and the service started without error

#### Scenario: a name that is no file class
- **WHEN** `install_service` is called with `declined_file_classes` naming a class without the `StoredFile` mixin
- **THEN** it raises `ValueError` naming the class

#### Scenario: a class declined twice over
- **WHEN** `install_service` is called with `declined_file_classes` and `declined_routes={"files"}`
- **THEN** it raises `ValueError`

### Requirement: A file's document is changed without its bytes

For every served file class whose file routes are not declined, the router SHALL serve `PUT
/{tenant_segment}/{t}/{rp_path}/{id}` to a caller who may `modify` the aggregate, a JSON body that is the document itself, as the
`document` part of an upload holds it, with a required `If-Match` (DEC-5); no other route SHALL take that method and path,
the generic replace being never served on a file class. It SHALL replace the aggregate's document, keep the
stored bytes and the values the service set (`file_name`, `media_type`, `byte_size`, `sha256`,
`uploaded`, `uploaded_by`, `file_key`) and the loaded graphs, run the aggregate validators, and answer
`200` with the document and its new `ETag`. A body that is not JSON SHALL be `415`; a document naming
a slot the service sets `422`; a stale version `409`; no `If-Match` `428`; an IRI holding another
class `404`, changing nothing.

#### Scenario: the title of a scan is changed
- **GIVEN** a stored scan and its `ETag`
- **WHEN** a caller who may modify it puts its document with a new title
- **THEN** the answer is 200 with a new `ETag`, and its content and `sha256` are unchanged

#### Scenario: the digest may not be replaced
- **WHEN** a caller puts a scan's document holding `sha256`
- **THEN** the answer is 422 naming `sha256`, and nothing changed

#### Scenario: a stale document change
- **GIVEN** a scan changed since the caller read it
- **WHEN** the caller puts its document with the old `ETag`
- **THEN** the answer is 409 and nothing changed

#### Scenario: a declined class has no document change
- **GIVEN** a service that declines the file routes of the first of two file classes
- **WHEN** the service starts
- **THEN** it serves no `PUT` on a member of the first class, and serves it on the second

### Requirement: The toolkit finds its own routes by identity

At start-up the service SHALL locate the toolkit's routes in the application's route list by
identity, never by equality, when it checks and lifts the consumer's routes.

#### Scenario: an equal consumer route
- **GIVEN** a consumer route equal to the toolkit's first route, added before `install_service`
- **WHEN** the service starts
- **THEN** the consumer route keeps its place and the routes lifted go before the toolkit's own first route

### Requirement: The kit's in-process write is the transaction route's write

`ServiceKit.write_all` and the transaction route SHALL apply their planned writes through one
shared call of the aggregates' `write_all`, with the same guard and readable referrers. A
replace or delete in `write_all` of an aggregate the caller may not see SHALL raise `NotFound`, as
the transaction route answers `404` for it, and SHALL change nothing.

#### Scenario: a replace of an aggregate the caller cannot see
- **GIVEN** a book id with no graph, which the caller cannot therefore see (a caller who enters the tenant but reads no book does not exist: a tenant grant covers every book)
- **WHEN** a consumer's code replaces it through `write_all` for that caller
- **THEN** it raises `NotFound`, as the transaction route answers 404 for the same operation, and the book is unchanged

### Requirement: The dump names its file as a download does

The dump route SHALL send a `Content-Disposition` of type `attachment` built as the content route
builds it: an ASCII `filename` and a UTF-8 `filename*`, naming `<tenant>.tar.gz`.

#### Scenario: the dump's header is built by the shared helper
- **WHEN** a caller who administers the tenant `t1` gets its dump
- **THEN** its `Content-Disposition` equals what the content route's helper builds for `t1.tar.gz`

### Requirement: The dump and restore routes release their buffers

The dump route SHALL close its buffer when the answer is never sent, and the restore route SHALL
write the request body into its buffer outside the event loop's thread. A dump that the tenant's
deletion overtakes SHALL be `409` with nothing sent.

#### Scenario: a dump nobody reads
- **WHEN** a dump's answer is dropped before its first chunk is sent
- **THEN** its buffer is closed

#### Scenario: a restore body copied off the event loop
- **WHEN** a restore body of three chunks is posted
- **THEN** no chunk is written to the buffer on the event loop's thread

#### Scenario: a restore names its store
- **WHEN** a restore is called with no store, then with the store `second`
- **THEN** the first goes to the default store and the second to `second`

#### Scenario: a dump overtaken by the tenant's deletion
- **GIVEN** a tenant being deleted
- **WHEN** a caller who may administer it gets its dump
- **THEN** the answer is 409
