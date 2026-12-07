# rp-typescript-client Specification

## Purpose
The generated TypeScript client: a runtime written beside a target's types when its entry sets
`typescript-client`, built from the service's served OpenAPI document, which calls every JSON
operation the service serves and keeps the service's rules for versions, refusals, paging and
uploads, with its types proved to agree with the generated ones.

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
that version in `If-Match`.

#### Scenario: a stale write through the client
- **GIVEN** the served toy and two clients that read the same book
- **WHEN** both replace it with the version they read, one after the other
- **THEN** the second call fails with an `ApiError` of status 409 whose problem type is the
  conflict's, and the book holds the first client's change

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
