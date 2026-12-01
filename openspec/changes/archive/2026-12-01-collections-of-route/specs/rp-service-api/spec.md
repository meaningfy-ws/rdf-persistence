## ADDED Requirements

### Requirement: The router serves the collections that hold an aggregate

When some aggregate class the router serves mixes in `ReferenceCollection`, for every aggregate
class it serves, service-written ones included, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/collections`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`; when no class does, no such route SHALL exist. The route SHALL take `limit` and `offset` with the listings'
bounds and SHALL answer `400 bad-query` to any other parameter. It SHALL answer, as JSON, a page
with `collections`, `total`, `limit`, `offset` and `hidden_count`. The collections SHALL be those
`Collaboration.collections_of` returns for the aggregate, less those with no stored aggregate,
ordered by IRI, each with its IRI, its class, `by_rule`, and the `rp_path` and `id` it is served at
(both or neither, as for a referrer). `by_rule` SHALL be true when the collection holds the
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
