## ADDED Requirements

### Requirement: A listing filter takes any of several values of one slot

An HTTP listing SHALL read an equality parameter sent more than once (`<slot>=<a>&<slot>=<b>`, a
path such as `written_by.label` included) as one filter matching an aggregate that holds any of
the values, combined with every other filter as filters combine, counted once in `total` and
paged like any listing. Each value SHALL be typed as a single value is; one value that is not a
value of the slot SHALL answer `400 bad-query`. More than 50 distinct values of one parameter
SHALL answer `400 bad-query`. Repeated contains (`<slot>~=`) and `absent` parameters SHALL keep
their meaning. `Session.find` with a list of values, and a collection's rule, SHALL still need
every value (capability `rp-aggregate-store`).

#### Scenario: two genres
- **GIVEN** books of genre fiction, nonfiction and poetry
- **WHEN** books are listed with `genre=fiction&genre=poetry`
- **THEN** the page holds the fiction and the poetry books, and `total` is their sum

#### Scenario: two values of a multivalued slot
- **GIVEN** "Dune" by Herbert, "Ulysses" by Joyce and Herbert, and "Emma" by Austen
- **WHEN** books are listed with `authors=Herbert&authors=Joyce`
- **THEN** the page holds "Dune" and "Ulysses" once each, total 2

#### Scenario: with another filter
- **GIVEN** the same books, "Dune" and "Ulysses" of genre fiction
- **WHEN** books are listed with `authors=Herbert&authors=Austen&genre=fiction`
- **THEN** the page holds "Dune" and "Ulysses", total 2

#### Scenario: one bad value
- **WHEN** books are listed with `published=1922-02-02&published=soon`
- **THEN** the answer is 400 `bad-query`

#### Scenario: too many values
- **WHEN** books are listed with 51 distinct `genre=` values
- **THEN** the answer is 400 `bad-query`, and 50 distinct values are answered 200

#### Scenario: find still needs every value
- **GIVEN** the same books
- **WHEN** a session finds books with `authors=["Herbert", "Joyce"]`
- **THEN** it returns "Ulysses" only

### Requirement: A listing sorts by an aggregate's creation and modification times

Every listing (full, summary, NDJSON stream, and by cursor) SHALL take the sort keys `created`,
`-created`, `modified` and `-modified`, ordering by the time the aggregate was first committed or
last committed (an aggregate never changed since its creation by its creation time), ties broken
by IRI as for any sort key. A summary listing SHALL take `created` and
`modified` in `fields` and SHALL then show each as an ISO 8601 date-time; an aggregate never
changed since its creation SHALL show no `modified`. They SHALL NOT be filter
keys: a filter on either SHALL answer `400 bad-query`. A full document, a full-body item and a
JSON-LD answer SHALL NOT carry them. When the listed class has a listable slot of the same name,
that slot SHALL be the one sorted and shown.

#### Scenario: newest first
- **GIVEN** books b1, b2 and b3 created one after another
- **WHEN** books are listed with `sort=-created`
- **THEN** the page holds b3, b2, b1

#### Scenario: last changed first
- **GIVEN** the same books, and b1 changed after b3 was created, b2 and b3 never changed
- **WHEN** books are listed with `sort=-modified`
- **THEN** the page holds b1, b3, b2

#### Scenario: shown in summaries
- **WHEN** books are listed with `fields=isbn,created&sort=created`
- **THEN** each item holds `isbn` and `created`, a date-time, in creation order

#### Scenario: never changed
- **GIVEN** a book created and never changed
- **WHEN** books are listed with `fields=modified`
- **THEN** its item has no `modified`

#### Scenario: by cursor
- **GIVEN** books b1 to b5 created one after another
- **WHEN** books are listed with `fields=&sort=-created&limit=2`, then by each `next_cursor`
- **THEN** the pages hold b5, b4; b3, b2; b1, with none repeated or skipped

#### Scenario: not a filter
- **WHEN** books are listed with `created=2026-12-06T00:00:00Z`
- **THEN** the answer is 400 `bad-query`

#### Scenario: documents unchanged
- **WHEN** books are listed with `sort=created` and no `fields`
- **THEN** no item has `created` or `modified`

### Requirement: A listing filters by the collections that hold its aggregates

When the service's schema has reference collections, every listing SHALL take
`held_by=<collection>` and `not_held_by=<collection>`, each an absolute or compact IRI given at
most once, and `deep` (`true` or `false`, default `false`). `held_by` SHALL keep only the
aggregates the collection holds, and `not_held_by` only those it does not hold, as
`Collaboration.members` returns them for the caller and the same `deep`: named or by rule, and
with `deep` those of its sub-collections. Both MAY be given together. They SHALL combine with the
other filters, `id`, sort, paging, `total`, `fields`, the stream and the cursor as any filter
does. A cursor SHALL stay valid when the collection's members change between two pages. A value
that is not an IRI, either given twice, `deep` with another value or without `held_by` or
`not_held_by`, a collection that is not a reference collection, and either parameter on a service
without collections SHALL answer `400 bad-query`. A collection the caller can see nothing of, or
that does not exist, SHALL answer 404, and one it may see but not read SHALL answer 403, as the
members route does.

#### Scenario: not in a collection
- **GIVEN** shelf X naming book a and holding book b by its rule, and books a, b and c
- **WHEN** books are listed with `not_held_by=<X>`
- **THEN** the page holds c only, total 1

#### Scenario: held, sorted
- **GIVEN** the same shelf and books
- **WHEN** books are listed with `held_by=<X>&sort=-label`
- **THEN** the page holds b and a, in that order, total 2

#### Scenario: with sub-collections
- **GIVEN** X naming sub-shelf Y, which names book c
- **WHEN** books are listed with `not_held_by=<X>&deep=true`, then with `not_held_by=<X>`
- **THEN** the first page holds no book, and the second holds c

#### Scenario: a hidden member
- **GIVEN** X naming books a and b, and a caller who may not read b
- **WHEN** the caller lists books with `held_by=<X>`
- **THEN** the page holds a, total 1

#### Scenario: a cursor across a change of membership
- **GIVEN** a `next_cursor` from books listed with `fields=&not_held_by=<X>&limit=1`
- **WHEN** a book is added to X, then books are listed with the same query and that cursor
- **THEN** the answer is 200 with the next page

#### Scenario: deep alone
- **WHEN** books are listed with `deep=true`
- **THEN** the answer is 400 `bad-query`

#### Scenario: not a collection
- **WHEN** books are listed with `held_by=<a book>`
- **THEN** the answer is 400 `bad-query`

#### Scenario: an unknown collection
- **WHEN** books are listed with `held_by=<an IRI that names nothing>`
- **THEN** the answer is 404

## MODIFIED Requirements

### Requirement: A listing answers summaries on request

A listing SHALL accept `fields`, a comma-separated list of slots, and SHALL then answer each item
as a summary (capability `rp-catalogue`) whose summary slots are exactly those named; `fields`
with no slot SHALL give the class's summary slots. Filters, sort, paging, `total` and access SHALL
be those of the same listing without `fields`. `created` and `modified` SHALL be accepted as
"A listing sorts by an aggregate's creation and modification times" states. Any other slot the
class's listing does not take (an owned part, an internal or bookkeeping slot, or an unknown name)
SHALL answer `400 bad-query` naming it, as a filter on it does; `fields` given more than once SHALL
answer `400 bad-query`. A summary listing SHALL be answered as JSON only (or as the NDJSON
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

#### Scenario: a bookkeeping slot other than the stamps
- **WHEN** books are listed with `fields=creator`
- **THEN** the answer is 400 `bad-query` naming `creator`

#### Scenario: fields given twice
- **WHEN** books are listed with `fields=isbn&fields=written_by`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a subclass's own slot
- **GIVEN** a special issue with the theme `snow` and a plain magazine
- **WHEN** magazines are listed with `fields=theme`
- **THEN** the special issue's summary holds `theme` `snow`, and the plain magazine's holds no
  `theme`

### Requirement: Reserved listing parameters bind HTTP listings only

The reserved parameter names `id`, `fields`, `cursor`, `held_by`, `not_held_by` and `deep` SHALL
apply to a listing's query parameters only: `Session.find` and the reader a rule receives SHALL
still filter on a listable slot of that name.

#### Scenario: a slot named cursor
- **GIVEN** a class with a listable string slot named `cursor`, and an aggregate whose `cursor` is
  "x"
- **WHEN** a session finds that class's aggregates with `cursor="x"`
- **THEN** it returns that aggregate's IRI
