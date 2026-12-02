## MODIFIED Requirements

### Requirement: The router serves the collections that hold an aggregate

When some aggregate class the router serves mixes in `ReferenceCollection`, for every aggregate
class it serves, service-written ones included, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/collections`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`; when no class does, no such route SHALL exist. The route SHALL take `limit` and `offset` with the listings'
bounds and SHALL answer `400 bad-query` to any other parameter. It SHALL answer, as JSON, a page
with `collections`, `total`, `limit`, `offset` and `hidden_count`. The collections SHALL be those
`Collaboration.collections_of` returns for the aggregate, less those with no stored aggregate,
ordered by IRI, each with its IRI, its class, `by_rule`, and the `rp_path` and `id` it is served at
(both or neither, as for a referrer). Its class SHALL be the most specific of the collection
classes it is stored as (one that none of the others descends from, through `is_a` or a mixin; of
two unrelated ones, the first by schema name), and its `rp_path` SHALL be that of the most specific
served class it descends from or is (of two unrelated ones, the first by schema name), the path at
which the router reads it. `by_rule` SHALL be true when the collection holds the
aggregate by its rule and does not name it, and false otherwise. `total` SHALL count the
collections listed over all pages, and `hidden_count` SHALL be the `hidden_count` of
`collections_of`; both SHALL be the same on every page of an unchanged tenant. A collection the
caller may not read SHALL NOT appear on any page. An `id` with no stored aggregate of the route's
class SHALL answer 404. The OpenAPI document SHALL show the route for every aggregate class of a
schema with collections.

#### Scenario: by name and by rule
- **GIVEN** a poetry book named by shelf s1 and selected by the rule of shelf s2, and a reader who may read all three
- **WHEN** the reader reads the book's collections
- **THEN** the page holds s1 with `by_rule` false and s2 with `by_rule` true, each with its class `Shelf`, `rp_path` `shelves` and `id`, with `total` 2 and `hidden_count` 0

#### Scenario: a collection that names and selects
- **GIVEN** a poetry book that shelf s1 names and whose rule also selects it
- **WHEN** a reader reads the book's collections
- **THEN** the page holds s1 once, with `by_rule` false

#### Scenario: a hidden holder
- **GIVEN** the poetry book of the first scenario, and a reader who may not read s2
- **WHEN** the reader reads the book's collections
- **THEN** the page holds s1 only, `hidden_count` is 1, and s2's IRI is nowhere in the answer

#### Scenario: pages keep their counts
- **GIVEN** a book held by three shelves the reader may read and one it may not
- **WHEN** the reader reads the book's collections with `limit=2&offset=2`
- **THEN** the page holds the third shelf by IRI, `total` is 3 and `hidden_count` is 1

#### Scenario: no aggregate of the route's class
- **WHEN** a reader reads the collections of an `id` under `books` that holds no book
- **THEN** the answer is 404 `not-found`

#### Scenario: a refused query
- **WHEN** a reader reads a book's collections with `sort=label`, with `by_rule=true` or with `limit=0`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a schema without collections
- **GIVEN** a service none of whose served classes mixes in `ReferenceCollection`, whether or not its schema imports `rp_collections`
- **WHEN** a reader reads a stored aggregate's collections
- **THEN** the answer is 404, and the OpenAPI document has no collections operation

#### Scenario: the contract shows the route for each served class
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** it has the collections operation under the path of every served aggregate class, with `limit` and `offset`, answering `CollectionPage`

#### Scenario: a holder of a subclass collection
- **GIVEN** the collection class `SpecialShelf`, derived from `Shelf` with no path of its own, and a book named by a special shelf
- **WHEN** a reader reads the book's collections
- **THEN** the holder's class is `SpecialShelf`, and its `rp_path` is `shelves` with its `id`

#### Scenario: a holder of a subclass collection with a path of its own
- **GIVEN** the collection class `StudyShelf`, derived from `Shelf` and served at `study-shelves`, and a book named by a study shelf
- **WHEN** a reader reads the book's collections
- **THEN** the holder's class is `StudyShelf`, and its `rp_path` is `study-shelves` with its `id`

#### Scenario: a holder stored as a class and its parent
- **GIVEN** a holder whose stored types are `Shelf` and `StudyShelf`
- **WHEN** a reader reads the collections of a book it names
- **THEN** the holder's class is `StudyShelf` and its `rp_path` is `study-shelves`

### Requirement: A referrer says where to read it

Each referrer in the `in-use` problem and in the referrers listing SHALL carry `referrer_rp_path`
and `referrer_id` when its class is, or descends from (through `is_a` or a mixin), a served
aggregate root and its IRI matches the IRI policy's aggregate template, and SHALL carry neither
otherwise. The path SHALL be that of the most specific such root (of two unrelated ones, the first
by schema name), the path at which the router reads the referrer.

#### Scenario: the client follows a referrer
- **GIVEN** an aggregate of a served class that refers to a root
- **WHEN** the root's delete is refused with 409 `in-use`, or its referrers are listed
- **THEN** each named referrer carries `referrer_rp_path` and `referrer_id`, and `GET {tenant_segment}/{t}/{referrer_rp_path}/{referrer_id}` returns that referrer

#### Scenario: a referrer that cannot be located
- **GIVEN** a referrer row whose class neither is nor descends from a served root, or whose IRI does not match the aggregate template
- **WHEN** it is named in the problem or the listing
- **THEN** it carries neither field, and its other members are unchanged

#### Scenario: an unfiltered refusal still names nobody
- **GIVEN** an `InUse` error that no `readable` callable judged
- **WHEN** it is answered
- **THEN** `referrers` is empty and every referrer is counted in `hidden_count`

#### Scenario: a referrer of a subclass with no path of its own
- **GIVEN** a special shelf, of the class `SpecialShelf` that has no path of its own and derives from `Shelf`, naming a book
- **WHEN** the book's referrers are listed
- **THEN** the special shelf carries `referrer_rp_path` `shelves` and its `referrer_id`, and `GET {tenant_segment}/{t}/shelves/{referrer_id}` returns it
