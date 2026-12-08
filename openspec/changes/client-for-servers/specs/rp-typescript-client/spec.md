## ADDED Requirements

### Requirement: The client is written to the folder its entry names

When a generation entry sets `typescript-client` to a folder path, `rp-generate` SHALL write
`rp_client.ts`, `rp_client_fake.ts` and, when `react-layer` is set, `rp_react/` into that folder,
each importing the toolkit's service types (`rp_service.ts`) by a path relative to that folder, so
that the entry's TypeScript folder holds no module that imports a runtime package (DEC-1).

#### Scenario: a server-only folder
- **GIVEN** an entry with `typescript = "web/src/domain/generated"` and
  `typescript-client = "web/src/adapters/api/generated"`
- **WHEN** `rp-generate` runs
- **THEN** `rp_client.ts` is in `web/src/adapters/api/generated` and imports `Problem` from
  `"../../../domain/generated/rp_service"`, `web/src/domain/generated` holds no `rp_client.ts`, and
  `tsc --strict` passes on `web/src/domain/generated` with no `node_modules`

#### Scenario: the client in its folder compiles
- **GIVEN** the output of the scenario above and `openapi-fetch` installed
- **WHEN** `tsc --strict` checks `rp_client.ts` and `rp_client_fake.ts` in their folder
- **THEN** it passes

### Requirement: A raw body may be streamed

`bytesBody` SHALL accept, besides a `Blob`, a `ReadableStream` of bytes with its media type and its
length in bytes, and SHALL send it unbuffered with that `Content-Type` and `Content-Length` and
`duplex: "half"`; a `Blob` SHALL be sent as before. `upload` SHALL keep taking a `Blob` (DEC-2).

#### Scenario: a dump restored from a stream
- **GIVEN** the served toy and the bytes of a tenant's dump
- **WHEN** a client restores it with `bytesBody(stream, "application/gzip", length)`, the stream
  giving the bytes in chunks
- **THEN** the restore succeeds and the new tenant lists the dumped books

#### Scenario: a browser's multipart upload passed on as a stream
- **GIVEN** the served toy, a book, and a multipart body with a `file` part of 256 bytes, as a
  stream with its `multipart/form-data; boundary=...` media type and its length
- **WHEN** a client sends it to the scan upload route through `bytesBody`
- **THEN** the upload answers 201 and the content read back equals the 256 bytes

#### Scenario: a stream without its length does not compile
- **WHEN** code calls `bytesBody` with a `ReadableStream` and no media type or no length
- **THEN** `tsc --strict` fails on it

### Requirement: A server may ask the client for a refusal instead of a network error or a call without a token

`createRpClient` SHALL take two options, both off by default, which leave today's behaviour
unchanged when absent: `networkErrorsAs: "api-error"` SHALL turn a network failure (the `TypeError`
`fetch` rejects with) into an `ApiError` of status 503 whose `cause` is the original error, and
SHALL let any other rejection (an abort) through unchanged; `requireToken: true` SHALL refuse a
call that carries no `Authorization` header and gets no token from `token`, with an `ApiError` of
status 401, before any request is sent. `fetch` SHALL stay injectable, so a server can pass one that
sets `cache: "no-store"` (DEC-3).

#### Scenario: a network failure becomes a refusal
- **GIVEN** a client with `networkErrorsAs: "api-error"` over a loopback port nothing listens on
- **WHEN** it reads a book
- **THEN** the call throws an `ApiError` with status 503 whose `cause` is a `TypeError`

#### Scenario: a network failure stays an error by default
- **GIVEN** the same client without `networkErrorsAs`
- **WHEN** it reads a book
- **THEN** the call throws the `TypeError` `fetch` threw

#### Scenario: an aborted call stays an abort
- **GIVEN** a client with `networkErrorsAs: "api-error"` and a call given an aborted signal
- **WHEN** the call runs
- **THEN** it throws the abort error, not an `ApiError`

#### Scenario: no token, no call
- **GIVEN** a client with `requireToken: true` whose `token` gives `undefined`, over an injected
  `fetch` that counts its calls
- **WHEN** it reads a book
- **THEN** the call throws an `ApiError` with status 401 and the injected `fetch` was called 0 times

#### Scenario: a token given, the call sent
- **GIVEN** the same client whose `token` gives a token
- **WHEN** it reads a book of the served toy
- **THEN** the call is sent with `Authorization: Bearer <token>` and answers as without the option

### Requirement: A consumer fakes the service with a fake typed by its paths

`rp_client_fake.ts`, written with `rp_client.ts`, SHALL export `createRpFake<Paths>({ baseUrl })`,
whose `fetch` is given to `createRpClient` in a test. `answer(path, method, status, body, headers?)`
SHALL accept only a path template of `Paths`, a method of that path, a status that operation
documents, and a body of the type documented for that status (a problem document included; none
for a status without content); it SHALL answer every later matching call with that status and body
as JSON, with `ETag` set from `headers.version` and `Location` from `headers.location` as the
service's routes set them. The fake SHALL record each call (method, template, path parameters, the
request), SHALL throw an `Error` naming the method and path for a call no answer matches, and SHALL
keep no other state between calls (DEC-4).

#### Scenario: a documented answer through the client
- **GIVEN** a fake over the toy's `paths` answering `GET /libraries/{t}/books/{aggregate_id}` with 200, a
  book and the version `v1`
- **WHEN** a client over the fake's `fetch` reads book `b1` of tenant `t1`
- **THEN** `orThrow` gives the book, `versionOf` gives `"v1"` quoted, and the fake recorded one call
  with template `/libraries/{t}/books/{aggregate_id}` and parameters `t1`, `b1`

#### Scenario: a create answers its member id
- **GIVEN** a fake answering `POST /libraries/{t}/books` with 201, a book and the location `b9`
- **WHEN** a client creates a book in tenant `t1`
- **THEN** `memberIdOf` gives `b9`

#### Scenario: a problem answer
- **GIVEN** a fake answering a book replace with 409 and a problem document
- **WHEN** a client replaces the book
- **THEN** `orThrow` throws an `ApiError` with status 409 carrying that problem

#### Scenario: an answer the document does not allow does not compile
- **WHEN** a test gives `answer` a path the toy does not serve, a status the operation does not
  document, or a body of another type than the status's
- **THEN** `tsc --strict` fails on each

#### Scenario: a call without an answer
- **GIVEN** a fake with no answer for `DELETE /libraries/{t}/books/{aggregate_id}`
- **WHEN** a client deletes a book
- **THEN** the call throws an `Error` naming `DELETE` and the request's path, and the call is
  recorded

## MODIFIED Requirements

### Requirement: The client keeps the service's version rules

The client runtime SHALL give the version a read or a write returned (`versionOf`, the `ETag` as
sent) and the id a create minted (`memberIdOf`, from `Location`), so that a replace or delete sends
that version in `If-Match`. `versionOf` SHALL throw an `ApiError` when the answer has no `ETag`;
`maybeVersionOf` SHALL give the `ETag` as sent, or `undefined` when there is none (DEC-3).

#### Scenario: a stale write through the client
- **GIVEN** the served toy and two clients that read the same book
- **WHEN** both replace it with the version they read, one after the other
- **THEN** the second call fails with an `ApiError` of status 409 whose problem type is the
  conflict's, and the book holds the first client's change

#### Scenario: an answer without a version
- **GIVEN** the served toy and the answer of a listing, which carries no `ETag`
- **WHEN** a client asks `maybeVersionOf` and then `versionOf` of it
- **THEN** `maybeVersionOf` gives `undefined` and `versionOf` throws an `ApiError`
