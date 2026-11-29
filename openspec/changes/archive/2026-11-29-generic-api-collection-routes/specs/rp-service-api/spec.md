## ADDED Requirements

### Requirement: The router serves an aggregate's referrers

For every aggregate class it serves, service-written ones included, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/referrers`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`. It SHALL take `limit` and `offset` with the listings'
bounds and SHALL answer `400 bad-query` to any other parameter. It SHALL answer, as JSON, a page with
`referrers`, `total`, `limit`, `offset` and `hidden_count`. The referrers SHALL be those
`Collaboration.referrers` returns for the aggregate, one per referrer and slot, ordered by IRI and
then slot, each with its IRI, class and slot, and `referrer_rp_path` and `referrer_id` as "A
referrer says where to read it" states. `total` SHALL count the referrers listed over all pages,
and `hidden_count` SHALL count the referrer aggregates the caller may not read, each once; both
SHALL be the same on every page of an unchanged tenant. A referrer the caller may not read SHALL
NOT appear on any page. An `id` with no stored aggregate of the route's class SHALL answer 404. The
OpenAPI document SHALL show the route for every aggregate class.

#### Scenario: a readable referrer
- **GIVEN** an author and a book the reader may read whose `written_by` names the author
- **WHEN** the reader reads the author's referrers
- **THEN** the page holds one referrer: the book's IRI, class `Book`, slot `written_by`, and the
  `rp_path` and `id` it is served at, with `total` 1 and `hidden_count` 0

#### Scenario: a hidden referrer
- **GIVEN** an author referred to by two books, and a reader who may not read the second
- **WHEN** the reader reads the author's referrers
- **THEN** the page holds the first book only, `hidden_count` is 1, and the second book's IRI is
  nowhere in the answer

#### Scenario: pages keep their counts
- **GIVEN** an author referred to by three books the reader may read
- **WHEN** the reader reads its referrers with `limit=2&offset=2`
- **THEN** the page holds the third book by IRI, `total` is 3 and `hidden_count` 0

#### Scenario: no aggregate of the route's class
- **WHEN** a reader reads the referrers of an `id` under `authors` that holds no author
- **THEN** the answer is 404 `not-found`

#### Scenario: a filter is refused
- **WHEN** a reader reads an author's referrers with `slot=written_by`
- **THEN** the answer is 400 `bad-query`

### Requirement: A collection is deleted with its members on request

For every class that mixes in `ReferenceCollection` and is served with the generic `DELETE`, the
router SHALL take `cascade=members` on `DELETE /{tenant_segment}/{t}/{rp_path}/{id}`, under the same
`delete` permission and `If-Match` rules as the plain delete. It SHALL then delete the collection
and its members as `Collaboration.delete_cascade` does, all or nothing, and answer 204. When a
member is referred to from outside the cascade by a class that refuses deletion while referenced,
it SHALL answer 409 `in-use` as the plain delete's problem, and delete nothing; when the caller may
not delete a member, 403, and delete nothing. When a member is of a class written by the service
(`rp_writes: service`, or a stored file), it SHALL answer `400 bad-query` naming the class, and
delete nothing. `cascade` with any other value, given more than once, or on a class that is no
collection SHALL answer `400 bad-query`. A `DELETE` without `cascade`
SHALL keep the members, as before. The OpenAPI document SHALL show the parameter on the delete
route of every collection class.

#### Scenario: a shelf goes with its books
- **GIVEN** a shelf naming two books, and a caller who may delete all three
- **WHEN** the caller deletes the shelf with `cascade=members` and its current version
- **THEN** the answer is 204, and the shelf and both books are gone

#### Scenario: a member in use refuses the whole cascade
- **GIVEN** a shelf naming an author, and a book outside the shelf whose `written_by` names the author
- **WHEN** the caller deletes the shelf with `cascade=members`
- **THEN** the answer is 409 `in-use` naming the book, and the shelf and the author are unchanged

#### Scenario: a member the caller may not delete
- **GIVEN** a shelf naming two books, and a caller who may delete the shelf and the first book only
- **WHEN** the caller deletes the shelf with `cascade=members`
- **THEN** the answer is 403 and nothing is deleted

#### Scenario: a member the service writes
- **GIVEN** a shelf whose members are of a class written by the service, naming one of them
- **WHEN** the caller deletes the shelf with `cascade=members`
- **THEN** the answer is 400 `bad-query` naming that class, and nothing is deleted

#### Scenario: an unknown cascade
- **WHEN** a caller deletes a shelf with `cascade=all`
- **THEN** the answer is 400 `bad-query` and nothing is deleted

#### Scenario: a plain delete keeps the members
- **GIVEN** a shelf naming a book
- **WHEN** the caller deletes the shelf without `cascade`
- **THEN** the answer is 204 and the book is still stored

### Requirement: Several aggregates are written in one transaction

The router SHALL serve `POST /{tenant_segment}/{t}/rp-transactions`, under `read` on the tenant,
taking a JSON body of 1 to `max_roots` operations, each a create (`POST`, an `rp_path` and a body), a
replace (`PUT`, an `rp_path`, an `id`, an `if_match` and a body) or a delete (`DELETE`, an `rp_path`,
an `id` and an `if_match`) on a served class written by clients. Each operation SHALL be checked
as its own generic route checks it: its permission, its `if_match` (with the `If-Match` header's
syntax and comparison), its body and its class. The service SHALL apply every operation in one
store request, or none. On success it SHALL answer 200 with one result per operation, in order:
its status (201, 200 or 204), its IRI, `rp_path`, `id`, and its new version except for a delete.
On a refusal it SHALL write nothing and answer the problem the operation's own route would answer,
with an `Operation-Index` header holding the operation's 0-based position when the refusal belongs
to one operation. An aggregate named by two operations, an `rp_path` not served or written by the
service, or a body that is not a valid batch SHALL answer 422 `invalid-body`; more than `max_roots`
operations SHALL answer 413 `payload-too-large`. No operation can name the IRI another operation of
the same batch creates: that IRI is minted while the batch is written. The in-use guard reads the
stored data, not the batch: a batch that drops the last link to an aggregate of a class that refuses
deletion while referenced and deletes that aggregate SHALL answer 409 `in-use` and write nothing;
the client sends the unlinks, then the delete. The OpenAPI document SHALL show the route, its body
and its answers.

#### Scenario: a book moves between two shelves
- **GIVEN** shelf `a` naming book `b1`, and shelf `b` naming none
- **WHEN** a caller sends one batch replacing `b` to name `b1` and `a` to name none, each with its
  current version
- **THEN** the answer is 200 with two results of status 200 and their new versions, `b` names `b1`
  and `a` names none

#### Scenario: one stale version refuses all
- **GIVEN** shelves `a` and `b`, and `a` changed since the caller read it
- **WHEN** the caller sends the move with `a`'s old version as the second operation
- **THEN** the answer is 409 `conflict` with `Operation-Index` 1, and both shelves are unchanged

#### Scenario: one forbidden operation refuses all
- **GIVEN** a caller who may modify shelf `b` but not shelf `a`
- **WHEN** the caller sends the move
- **THEN** the answer is 403 with `Operation-Index` 1, and both shelves are unchanged

#### Scenario: an invalid body in one operation
- **WHEN** a caller sends three creates of books whose third has no title
- **THEN** the answer is 422 `invalid-body` with `Operation-Index` 2, and no book is created

#### Scenario: a cycle made across two operations
- **GIVEN** collections `x` and `y` of a class whose collections may hold each other, neither naming the other
- **WHEN** a caller sends one batch replacing `x` to name `y` and `y` to name `x`
- **THEN** the answer is 422 and neither collection changes

#### Scenario: one aggregate twice
- **WHEN** a caller sends a batch replacing shelf `a` twice
- **THEN** the answer is 422 `invalid-body` with `Operation-Index` 1, and `a` is unchanged

#### Scenario: unlink and delete in one batch
- **GIVEN** a shelf `h` naming an author that nothing else refers to, `Author` refusing deletion
  while referenced
- **WHEN** a caller sends one batch replacing `h` to name none, then deleting the author
- **THEN** the answer is 409 `in-use` naming `h`, and `h` and the author are unchanged

#### Scenario: unlink, then delete
- **GIVEN** the same shelf and author
- **WHEN** the caller sends the replace of `h` as one request, then the author's delete
- **THEN** both succeed and the author is gone

#### Scenario: too many operations
- **WHEN** a caller sends one more operation than `max_roots`
- **THEN** the answer is 413 `payload-too-large` without `Operation-Index`, and nothing is written
