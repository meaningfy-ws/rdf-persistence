## ADDED Requirements

### Requirement: A listing answers summaries on request

A listing SHALL accept `fields`, a comma-separated list of slots, and SHALL then answer each item
as a summary (capability `rp-catalogue`) whose summary slots are exactly those named; `fields`
with no slot SHALL give the class's summary slots. Filters, sort, paging, `total` and access SHALL
be those of the same listing without `fields`. A slot the class's listing does not take (an owned
part, an internal or bookkeeping slot, or an unknown name) SHALL answer `400 bad-query` naming
it, as a filter on it does; `fields` given more than once SHALL answer `400 bad-query`. A summary
listing SHALL be answered as JSON only (or as the NDJSON
stream); any other `Accept`, JSON-LD included, SHALL answer 406. Its items' keys SHALL follow a
write's answer (`WriteResult`): `iri` the IRI, `type` the class name, `id` the path segment.
`fields` SHALL be a reserved parameter name, as `sort`, `limit`,
`offset` and `absent` are.

#### Scenario: a page of book summaries with two slots
- **GIVEN** three books
- **WHEN** books are listed with `fields=isbn,written_by&limit=2`
- **THEN** the page holds two summaries, each with `iri`, `type`, `label`, `rp_path`, `id`,
  `isbn` and `written_by` and no other slot, and the total is 3

#### Scenario: the class's own summary slots
- **GIVEN** `Loan` marks `lends` and `description` as summary slots
- **WHEN** loans are listed with `fields=`
- **THEN** each item is a summary with `lends` and `description` beside its identity

#### Scenario: the default summary of a class that marks none
- **GIVEN** `Book`, which marks no summary slot
- **WHEN** books are listed with `fields=`
- **THEN** each item holds `iri`, `type`, `label`, `rp_path` and `id`, and no other slot

#### Scenario: summaries in JSON-LD
- **WHEN** books are listed with `fields=isbn` and `Accept: application/ld+json`
- **THEN** the answer is 406 `not-acceptable`

#### Scenario: a nested part
- **WHEN** books are listed with `fields=chapters`
- **THEN** the answer is 400 `bad-query` naming `chapters`

#### Scenario: an unknown slot
- **WHEN** books are listed with `fields=isbn,colour`
- **THEN** the answer is 400 `bad-query` naming `colour`

#### Scenario: fields given twice
- **WHEN** books are listed with `fields=isbn&fields=written_by`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a subclass's own slot
- **GIVEN** a special issue with the theme `snow` and a plain magazine
- **WHEN** magazines are listed with `fields=theme`
- **THEN** the special issue's summary holds `theme` `snow`, and the plain magazine's holds no
  `theme`

### Requirement: A listing takes any of several IRIs

A listing SHALL accept the repeatable parameter `id=<iri>` and SHALL then answer only the
aggregates at those IRIs, the values ORed, combined with every other filter as filters combine,
paged and counted like any listing, as "Many aggregates are read by IRI" (capability
`rp-catalogue`) states. An IRI that names no aggregate of the listing, or one the caller may not
read, SHALL be left out and not counted. A value that is not an IRI, and more than 50 distinct
values, SHALL answer `400 bad-query`. `id` SHALL be a reserved parameter name.

#### Scenario: three books by IRI
- **GIVEN** books b1, b2 and b3 in IRI order, and book b4
- **WHEN** books are listed with `id=<b3>&id=<b1>&id=<b2>`
- **THEN** the page holds b1, b2 and b3 in that order, total 3

#### Scenario: an unknown IRI
- **WHEN** books are listed with `id=<b1>&id=<an IRI that names no aggregate>`
- **THEN** the page holds b1, total 1

#### Scenario: a hidden IRI
- **GIVEN** a caller with a read Prohibition on b2
- **WHEN** the caller lists books with `id=<b1>&id=<b2>`
- **THEN** the page holds b1, total 1, and has no `hidden_count`

#### Scenario: with another filter
- **GIVEN** b1 of genre fiction and b2 of genre poetry
- **WHEN** books are listed with `id=<b1>&id=<b2>&genre=fiction`
- **THEN** the page holds b1, total 1

#### Scenario: summaries by IRI
- **WHEN** books are listed with `id=<b1>&id=<b2>&fields=isbn`
- **THEN** the page holds the summaries of b1 and b2

#### Scenario: not an IRI
- **WHEN** books are listed with `id=dune`
- **THEN** the answer is 400 `bad-query`

#### Scenario: too many IRIs
- **WHEN** books are listed with 51 distinct `id=` values
- **THEN** the answer is 400 `bad-query`, and 50 distinct values are answered 200

### Requirement: A listing pages by cursor

A summary listing (one given `fields`) page that is not the last SHALL carry `next_cursor`, absent
on the last page. A summary listing SHALL accept `cursor=<next_cursor>` and SHALL then answer the
page after the one that gave it, as "A cursor walks a listing without repeating or skipping"
(capability `rp-catalogue`) states; a page reached by cursor SHALL still answer `total` and
`offset`, `total` counted as for any page. A full-body listing SHALL answer as before, with no
`next_cursor`, and SHALL answer `400 bad-query` to `cursor`. A `cursor` given with `offset`, a
cursor the service did not give, and a cursor given with other filters, another sort, another
`fields` or another class than the listing that gave it, or after the service's schema changed,
SHALL answer `400 bad-query`. The same listing with its parameters in another order SHALL accept
the cursor. `cursor` SHALL be a reserved parameter name.

#### Scenario: two pages by cursor
- **GIVEN** books b1 to b5 in IRI order
- **WHEN** books are listed with `fields=&limit=3`, then with
  `fields=&limit=3&cursor=<its next_cursor>`
- **THEN** the first page holds b1 to b3 and a `next_cursor`, and the second holds b4 and b5, no
  `next_cursor`, and `total` 5 and an `offset`

#### Scenario: a full-body listing has no cursor
- **GIVEN** books b1 to b5
- **WHEN** books are listed with `limit=3` and no `fields`
- **THEN** the page holds b1 to b3 as full bodies, with no `next_cursor`

#### Scenario: a cursor on a full-body listing
- **WHEN** books are listed with `limit=3&cursor=<a next_cursor>` and no `fields`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a cursor with an offset
- **WHEN** books are listed with `fields=&cursor=<a next_cursor>&offset=2`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a cursor from another query
- **GIVEN** a `next_cursor` from the books listed with `fields=&genre=fiction`
- **WHEN** books are listed with `cursor=<that cursor>` and `<query>`
- **THEN** the answer is 400 `bad-query`, for each of `fields=&genre=poetry`,
  `fields=isbn&genre=fiction` and `fields=&genre=fiction&sort=label`

#### Scenario: a cursor after the schema changed
- **GIVEN** a `next_cursor` from the books listed with `fields=`, and the service restarted with a
  changed schema
- **WHEN** books are listed with `fields=&cursor=<that cursor>`
- **THEN** the answer is 400 `bad-query`

#### Scenario: the same query in another order
- **GIVEN** a `next_cursor` from the books listed with `fields=isbn&genre=fiction&limit=2`
- **WHEN** books are listed with `limit=2&genre=fiction&cursor=<that cursor>&fields=isbn`
- **THEN** the answer is 200 with the next page

#### Scenario: a made-up cursor
- **WHEN** books are listed with `fields=&cursor=abc`
- **THEN** the answer is 400 `bad-query`

### Requirement: Reserved listing parameters bind HTTP listings only

The reserved parameter names `id`, `fields` and `cursor` SHALL apply to a listing's query
parameters only: `Session.find` and the reader a rule receives SHALL still filter on a listable
slot of that name.

#### Scenario: a slot named cursor
- **GIVEN** a class with a listable string slot named `cursor`, and an aggregate whose `cursor` is
  "x"
- **WHEN** a session finds that class's aggregates with `cursor="x"`
- **THEN** it returns that aggregate's IRI

### Requirement: A listing streams every match as NDJSON

A listing asked with `Accept: application/x-ndjson` SHALL answer 200 with one summary per line,
as `fields` gives it or else with the class's summary slots, for every aggregate the listing's
filters match, in the listing's order, as "The stream gives every match" (capability
`rp-catalogue`) states. The stream SHALL carry no `total` and no `hidden_count`. A stream asked
with `limit`, `offset` or `cursor` SHALL answer `400 bad-query`. A refused query or a refused
caller SHALL be answered with the listing's problem response before any line; a store failure
before the first line SHALL be answered with the listing's problem response (503 when the tenant's
database is gone), and after the first line SHALL abort the connection, with no error line. A
route that is not an aggregate listing (the tenant listing, a collection's members) SHALL answer
`Accept: application/x-ndjson` with 406. The tenant listing SHALL answer JSON to an `Accept` that
admits JSON or JSON-LD, and 406 to one that admits neither.

#### Scenario: all fiction books
- **GIVEN** 450 books, 300 of genre fiction
- **WHEN** books are listed with `genre=fiction&sort=label` and `Accept: application/x-ndjson`
- **THEN** the answer holds 300 lines, each one book summary, in label order

#### Scenario: chosen slots
- **WHEN** books are streamed with `fields=isbn`
- **THEN** each line holds the book's identity and `isbn`

#### Scenario: paging parameters
- **WHEN** books are streamed with `limit=10`, with `offset=10` or with `cursor=<a next_cursor>`
- **THEN** each answer is 400 `bad-query`, and no line is sent

#### Scenario: a bad filter
- **WHEN** books are streamed with `published~=19`
- **THEN** the answer is 400 `bad-query` with a problem response, and no line is sent

#### Scenario: an outsider
- **GIVEN** a caller with no grant in the library
- **WHEN** it streams the library's books
- **THEN** the answer is 404, and no line is sent

#### Scenario: the database is gone before the first line
- **GIVEN** a library whose database is gone
- **WHEN** a reader streams its books
- **THEN** the answer is 503 with a problem response, and no line is sent

#### Scenario: a collection's members in NDJSON
- **WHEN** a shelf's members are read with `Accept: application/x-ndjson`
- **THEN** the answer is 406 `not-acceptable`

### Requirement: The router serves a lookup across types

The router SHALL serve `GET /{tenant_segment}/{t}/rp-lookup`, under the `read` permission on the
tenant that a listing needs, taking `text`, the repeatable `type=<rp_path>` and `limit` from 1 to
200, 20 when not given, and SHALL answer, as JSON only, the `items` of the lookup (capability
`rp-catalogue`), each with `iri` (the IRI), `type` (the class name), `rp_path`, `id` (the path
segment) and `label`, with no `total` and no `hidden_count`; any other `Accept`, JSON-LD
included, SHALL answer 406. An empty or missing `text`, a `text` over 200 characters, a `type`
that is not the `rp_path` of a served type, and a `limit` out of its
range SHALL answer `400 bad-query`. A caller with no grant in the tenant SHALL be answered 404.

#### Scenario: a lookup across books and authors
- **GIVEN** a book labelled "Dune" and an author labelled "Dune Fan Club"
- **WHEN** a reader sends `rp-lookup?text=DUNE`
- **THEN** the items are the book and then the author, each with `iri`, `type`, `rp_path`, `id`
  and `label`

#### Scenario: narrowed to two types
- **GIVEN** a book, an author and a shelf, each labelled "Dune"
- **WHEN** a reader sends `rp-lookup?text=dune&type=books&type=shelves`
- **THEN** the items are the book and the shelf only

#### Scenario: an empty text
- **WHEN** a reader sends `rp-lookup?text=`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a text too long
- **WHEN** a reader sends `rp-lookup` with a `text` of 201 characters
- **THEN** the answer is 400 `bad-query`, and a `text` of 200 characters is answered 200

#### Scenario: an unknown type
- **WHEN** a reader sends `rp-lookup?text=dune&type=nosuch`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a limit out of range
- **WHEN** a reader sends `rp-lookup?text=dune&limit=201`
- **THEN** the answer is 400 `bad-query`

#### Scenario: the default limit
- **GIVEN** 30 books whose labels contain "dune"
- **WHEN** a reader sends `rp-lookup?text=dune`
- **THEN** the items are the first 20 of the ordered answer

#### Scenario: a lookup in JSON-LD
- **WHEN** a reader sends `rp-lookup?text=dune` with `Accept: application/ld+json`
- **THEN** the answer is 406 `not-acceptable`

#### Scenario: an outsider
- **GIVEN** a caller with no grant in the library
- **WHEN** it sends `rp-lookup?text=dune` to the library
- **THEN** the answer is 404

#### Scenario: a hidden match
- **GIVEN** books labelled "Dune" and "Dune Messiah", and a reader with a read Prohibition on
  "Dune Messiah"
- **WHEN** the reader sends `rp-lookup?text=dune`
- **THEN** the items hold "Dune" only, and the answer has no `hidden_count`

### Requirement: The contract shows summaries, cursors, the stream and the lookup

The OpenAPI document SHALL show, on every listing, the parameters `fields`, `id` (repeatable) and
`cursor`, the summary page with its summary item schema and `next_cursor`, and the
`application/x-ndjson` answer; the full-body page schema SHALL be unchanged, with no
`next_cursor`. It SHALL show the `rp-lookup` route with `text`, `type` and `limit` and its
answer. The contract test SHALL cover them.

#### Scenario: the books listing in the document
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** the books listing has `fields`, `id` and `cursor` parameters, its summary page schema
  has `next_cursor`, its full-body page schema has none, and it documents an
  `application/x-ndjson` answer

#### Scenario: the lookup in the document
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** it has the lookup operation with `text`, `type` and `limit`, answering items with `iri`,
  `type`, `rp_path`, `id` and `label`

## MODIFIED Requirements

### Requirement: Plain JSON by default, RDF serialisations on request

Responses SHALL be plain JSON with `id` holding the IRI and a `Link` header to the generated
context. Every route that answers one aggregate (read, create, replace, and the tenant root) SHALL
also return, by `Accept`, JSON-LD (`application/ld+json`), Turtle (`text/turtle`), N-Triples
(`application/n-triples`), N-Quads (`application/n-quads`), TriG (`application/trig`) or RDF/XML
(`application/rdf+xml`); in N-Quads and TriG every triple SHALL be in the named graph the aggregate
was read from. On a tie in `Accept` the order SHALL be JSON, JSON-LD, Turtle, N-Triples, N-Quads,
TriG, RDF/XML. A listing SHALL be served as JSON or JSON-LD, or as NDJSON
(`application/x-ndjson`) as "A listing streams every match as NDJSON" states, and in no other
form; a summary listing and the lookup SHALL be served as JSON only, as "A listing answers
summaries on request" and "The router serves a lookup across types" state. An aggregate that a serialisation cannot express SHALL be answered 406; on a create or a
replace the 406 SHALL come before anything is written. Writes SHALL accept JSON and JSON-LD.

#### Scenario: the same book three ways
- **WHEN** a book is read with `Accept` set to `application/json`, `application/ld+json` and
  `text/turtle`
- **THEN** the three responses describe the same triples

#### Scenario: the same book in every RDF serialisation
- **WHEN** a book is read with `Accept` set to each of Turtle, N-Triples, N-Quads, TriG and RDF/XML
- **THEN** the five responses describe the same triples

#### Scenario: N-Quads name the aggregate's graph
- **WHEN** a book is read with `Accept: application/n-quads`
- **THEN** every quad is in the book's named graph, and no statement about that graph is included

#### Scenario: a listing in N-Quads
- **WHEN** books are listed with `Accept: application/n-quads`
- **THEN** the answer is 406 with a problem response

#### Scenario: a listing in NDJSON
- **WHEN** books are listed with `Accept: application/x-ndjson`
- **THEN** the answer is 200 with media type `application/x-ndjson`, one book summary per line
