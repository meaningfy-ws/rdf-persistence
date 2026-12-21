# rp-typescript-client Specification

## Purpose
The generated TypeScript client: a runtime written, when a target's entry sets `typescript-client`,
in the folder its entry names (beside the target's types by default), built from the service's
served OpenAPI document, which calls every JSON operation the service serves and keeps the
service's rules for versions, refusals, paging and uploads, usable from a server as well as a
browser, with a generated fake typed by the service's own paths for consumer tests, and its types
proved to agree with the generated ones.

## Requirements

### Requirement: A typed client calls every JSON operation the service serves

A consumer SHALL be able to build a TypeScript client from the OpenAPI document its service serves
and the generated `rp_client.ts`, in which every operation of that document is a call typed by its
path, method, parameters, body and JSON answer, and in which a path the document does not hold, a
body of the wrong type or a missing required header SHALL fail to compile under `tsc --strict`.

#### Scenario: the toy's client compiles
- **GIVEN** the toy service's OpenAPI document rendered by openapi-typescript and the toy's
  generated `rp_client.ts`
- **WHEN** `tsc --strict` checks them with a create, a read and a replace of a book
- **THEN** it passes

#### Scenario: misuse does not compile
- **GIVEN** the same client
- **WHEN** code calls a path the toy does not serve, replaces a book without `If-Match`, or sends a
  number as a book's label
- **THEN** `tsc --strict` fails on each

### Requirement: The served document is written without serving it

`rp-openapi <module>:<attribute>` SHALL write the OpenAPI document of the application it names as
JSON, to `--out` or to standard output, and SHALL exit 1 naming the cause when the module does not
import or the attribute is not an application, and 2 on a usage error.

#### Scenario: a consumer writes its document
- **GIVEN** a module whose attribute `app` is a service installed with `install_service`
- **WHEN** `rp-openapi module:app --out openapi.json` runs
- **THEN** `openapi.json` holds the document the service serves at `/openapi.json`

#### Scenario: the module does not import
- **WHEN** `rp-openapi missing:app` runs
- **THEN** it exits 1 and the error line names the module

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

### Requirement: Refusals reach the caller as typed errors

`orThrow` SHALL return the JSON answer of a successful call and SHALL throw an `ApiError` carrying
the status and, when the body is an RFC 9457 problem, the `Problem`, for every refusal.

#### Scenario: Outline of the toy's refusals
- **GIVEN** the served toy
- **WHEN** a client <does>
- **THEN** `orThrow` throws an `ApiError` with status <status> and a problem

  | does | status |
  | replaces a book without `If-Match` | 428 |
  | reads a book never created | 404 |
  | replaces a book holding only `reader` | 403 |
  | creates a book without a label | 422 |

### Requirement: Listings are read page by page

`pages` SHALL yield the items of a cursor-paged listing (a page of `items` with `next_cursor`) one
page at a time, following `next_cursor` until it is absent, and SHALL throw as `orThrow` does when a
page is refused. An offset-paged listing (a thread or an assignment history, without `items`; a
search page, with `items` and `next_offset`) SHALL not compile as an argument of `pages`.

#### Scenario: five books in pages of two
- **GIVEN** a tenant of the served toy with five books
- **WHEN** a client reads its books through `pages` with `limit` 2
- **THEN** it receives pages of 2, 2 and 1 books, each book once

#### Scenario: an offset-paged listing does not compile in `pages`
- **GIVEN** the toy's client
- **WHEN** code passes `pages` a call whose page is offset-paged (no `items`, or `items` with
  `next_offset`)
- **THEN** `tsc --strict` fails on it

### Requirement: Files, threads, assignees and dumps are reached through the client

The client SHALL reach the routes the service serves for comments, assignees, file content and
tenant dump and restore: a file is uploaded as one multipart request through `upload`, file content
and a dump are read as bytes, and a dump is restored through `bytesBody`.

#### Scenario: a file round trip
- **GIVEN** the served toy and a book
- **WHEN** a client uploads 256 bytes as `scan.pdf` for a scan of that book, then reads its content
- **THEN** the content read equals the bytes sent and its media type is `application/pdf`

#### Scenario: a dump restored
- **GIVEN** a tenant with two books
- **WHEN** a client dumps it and a caller allowed to restore restores the dump
- **THEN** the new tenant lists the same two books

#### Scenario: assignees set through the client
- **GIVEN** a book under an assignable workflow and the version its last read returned
- **WHEN** a client sets its assignees with that version and then reads its assignments
- **THEN** the set answers a new version, and the assignments list the principal assigned

#### Scenario: a comment through the client
- **GIVEN** a book and a caller holding a role that may annotate it
- **WHEN** the caller posts a comment and the book's owner reads the thread
- **THEN** the thread holds the comment

### Requirement: The client's types and the generated types agree

For the toy, each schema of the OpenAPI document and the generated TypeScript type of the same name
SHALL be the same type (mutually assignable), except the names checked one way, whose schema SHALL
be assignable to the TypeScript type because the document states a constraint the TypeScript cannot
(`Grant`'s exactly one of a role or an action, and `GrantSet`, which holds grants). A name checked
one way that has become the same type both ways SHALL fail the check, and so SHALL any name listed
as a known difference that has become the same type.

#### Scenario: the toy's types agree
- **GIVEN** the toy's OpenAPI document and its generated TypeScript
- **WHEN** the conformance check runs
- **THEN** every shared name is the same type but `Grant` and `GrantSet`, whose schemas are
  assignable to their TypeScript types, and no name is a known difference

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
