## ADDED Requirements

### Requirement: A write body is a bounded JSON object that sets no internal slot

A write body, plain JSON or JSON-LD, SHALL be a JSON object: a body that is not valid JSON, or not
an object, SHALL be refused as an invalid body (422), and a body holding more objects and list
values than the limit `max_document_nodes` (default 10000) SHALL be refused as too large (413
`payload-too-large`), before anything is written. A slot annotated `internal` is written by the
toolkit only: the slots a client writes, and so the slots a write transformer may set, SHALL be the
class's slots other than its internal ones, and a body that gives an internal slot a value SHALL be
refused as an invalid body naming the slot, before anything is written.

#### Scenario: a body that is not a JSON object
- **WHEN** a body `[1, 2]`, or one that is not valid JSON, is read
- **THEN** it is refused as an invalid body; the body `{"label": "x"}` is read as that object

#### Scenario: a body over the bound
- **GIVEN** `max_document_nodes` 3
- **WHEN** a body holding an object whose list holds three objects is read
- **THEN** it is refused as too large, not as an invalid body

#### Scenario: a JSON-LD body that sets an internal slot
- **GIVEN** the scan class, whose `file_key` is internal
- **WHEN** a JSON-LD create body for a scan gives `rp:fileKey` a value
- **THEN** it is refused as an invalid body naming `file_key`, and nothing is written

#### Scenario: the slots a client writes
- **WHEN** the slots a client writes are listed for the book class and for the scan class
- **THEN** the book's hold `label`, `written_by` and `chapters`, and the scan's hold `label` and
  not `file_key`

## MODIFIED Requirements

### Requirement: Listings are filtered and paged

A listing SHALL accept equality filters and contains filters (`<slot>~=<text>`) on the slots its
class's listing takes (its own and its family's, as "A route serves its class's subclasses as
themselves" says), `limit` from 1 to 200, `offset` from 0 to 9007199254740991 (2^53 − 1), and one
sort key, and SHALL return a page with `items`, `total`, `limit` and `offset`. A listing that sends
no `limit` SHALL take 50, and one that sends no `offset` SHALL take 0. A `limit` or `offset` out of
its range SHALL answer `400 bad-query`.

#### Scenario: a page of books
- **WHEN** books are listed with `limit=2&offset=2` and no sort key
- **THEN** the page holds the third and fourth books by IRI order, and the total count

#### Scenario: an offset beyond the bound
- **WHEN** books are listed with `offset=9223372036854775758`
- **THEN** the answer is 400 `bad-query`

#### Scenario: the default page
- **WHEN** a listing request is built with neither `limit` nor `offset`
- **THEN** its `limit` is the integer 50 and its `offset` the integer 0
