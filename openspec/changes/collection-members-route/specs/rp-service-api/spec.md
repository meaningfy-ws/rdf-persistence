## ADDED Requirements

### Requirement: The router serves a collection's members

For every class that mixes in `ReferenceCollection`, and for no other, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/members`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`. It SHALL take `deep` (`true` or `false`, default
`false`), `limit` and `offset` with the listings' bounds, and SHALL answer `400 bad-query` to any
other value of `deep` and to any filter, `absent` or `sort` parameter. It SHALL answer a page with
`items`, `total`, `limit`, `offset` and `hidden_count`, as JSON or JSON-LD only. The members SHALL
be those `Collaboration.members` returns for the same collection and `deep`, ordered by IRI, less
those with no stored aggregate; each item SHALL be the member's document in the form of its own
class. `total` SHALL count the members listed over all pages, and `hidden_count` SHALL be the
`hidden_count` of `Collaboration.members`; both SHALL be the same on every page of an unchanged
collection. A member the caller may not read SHALL NOT appear on any page. An `id` whose
aggregate is not of the route's class SHALL answer 404. The OpenAPI document SHALL show the route,
its parameters and its answer for every collection class.

#### Scenario: a shelf's own members
- **GIVEN** a shelf naming two books and a sub-shelf
- **WHEN** a reader with `read` on all of them reads the shelf's members
- **THEN** the page holds the two books and the sub-shelf, by IRI, each as its own class's
  document, with `total` 3 and `hidden_count` 0

#### Scenario: a deep read of three levels
- **GIVEN** nesting shelves `root` naming book b1 and shelf `mid`, `mid` naming books b2 and b3 and
  shelf `leaf`, `leaf` naming books b4 and b5
- **WHEN** a reader reads `root`'s members with `deep=true`
- **THEN** the page holds b1 to b5 and no shelf, with `total` 5

#### Scenario: a hidden member
- **GIVEN** the three-level shelves, and a reader who may not read b3
- **WHEN** the reader reads `root`'s members with `deep=true`
- **THEN** the page holds b1, b2, b4 and b5, `hidden_count` is 1, and b3's IRI is nowhere in the
  answer

#### Scenario: a hidden level
- **GIVEN** the three-level shelves, and a reader who may not read `leaf`
- **WHEN** the reader reads `root`'s members with `deep=true`
- **THEN** the page holds b1, b2 and b3, and `hidden_count` is 1

#### Scenario: paging after the walk
- **GIVEN** the three-level shelves, and a reader who may not read b3
- **WHEN** the reader reads `root`'s members with `deep=true&limit=2&offset=2`
- **THEN** the page holds b4 and b5, `total` is 4 and `hidden_count` is 1, as on the first page

#### Scenario: a collection of collections in a cycle
- **GIVEN** shelves A and B whose member class is `Shelf`, A naming B and B naming A, without
  nesting
- **WHEN** a reader reads A's members with `deep=true`
- **THEN** the answer is 200 and each of A and B is listed once

#### Scenario: a deleted member
- **GIVEN** a shelf naming books b1 and b2, and b2 deleted since
- **WHEN** a reader reads the shelf's members
- **THEN** the page holds b1 only, `total` is 1 and `hidden_count` is 0

#### Scenario: the read right on the collection
- **GIVEN** a shelf, and a caller who may see it but not read it
- **WHEN** the caller reads the shelf's members
- **THEN** the answer is 403 `forbidden`

#### Scenario: refused queries
- **WHEN** a shelf's members are read with `<query>`
- **THEN** the answer is 400 `bad-query`, for each of `deep=yes`, `deep=true&deep=false`,
  `limit=0`, `label=Dune`, `absent=label` and `sort=label`

#### Scenario: only JSON or JSON-LD
- **WHEN** a shelf's members are read with `Accept: text/turtle`
- **THEN** the answer is 406 `not-acceptable`

#### Scenario: no route on a class that is no collection
- **WHEN** a book's members are read
- **THEN** the answer is 404

#### Scenario: the contract shows the route for each collection class
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** it has the members operation under `shelves` and `book-collections`, with `deep`,
  `limit` and `offset`, answering `MemberPage`, and none under `books`
