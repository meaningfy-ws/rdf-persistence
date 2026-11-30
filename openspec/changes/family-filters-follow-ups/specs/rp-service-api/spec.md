## MODIFIED Requirements

### Requirement: Listings are filtered and paged

A listing SHALL accept equality filters and contains filters (`<slot>~=<text>`) on the slots its
class's listing takes (its own and its family's, as "A route serves its class's subclasses as
themselves" says), `limit` from 1 to 200, `offset` from 0 to 9007199254740991 (2^53 − 1), and one
sort key, and SHALL return a page with `items`, `total`, `limit` and `offset`. A `limit` or
`offset` out of its range SHALL answer `400 bad-query`.

#### Scenario: a page of books
- **WHEN** books are listed with `limit=2&offset=2` and no sort key
- **THEN** the page holds the third and fourth books by IRI order, and the total count

#### Scenario: an offset beyond the bound
- **WHEN** books are listed with `offset=9223372036854775758`
- **THEN** the answer is 400 `bad-query`

### Requirement: A route serves its class's subclasses as themselves

The generic route of a class SHALL serve an aggregate stored as a descendant of that class as the
class it is stored as, the most specific class of the route's class and its descendants among its
stored types: a read, the answer of a create or a replace, a listing item and a collection's member
SHALL carry that class's `type` and slots. A listing of a class SHALL include the aggregates of its
descendants. Its filters and sort SHALL take every listable slot of the class, as the class
declares it, unless a concrete class of the family holds it as not listable (internal,
bookkeeping or an owned part), and any other slot listable on a concrete descendant that every concrete class of the
family inducing it induces as listable with the same predicate, range and multiplicity; any other
slot SHALL answer 400 `bad-query`. A filter through references SHALL take these slots on its first
hop only. An equality or contains filter SHALL never match an aggregate without a value for the
slot, `absent` SHALL match it whatever its class, and a sort SHALL place it as an aggregate with no
value. A create SHALL accept a body whose `type` names the route's class or a descendant, single or
in a batch, and SHALL mint the IRI the route reads. For a route whose class has descendants, the
OpenAPI document SHALL give the request bodies, the answers and the listing items as `anyOf` the
concrete classes of the family, and its filter and sort parameters SHALL be the family's; for any
other route it SHALL be unchanged.

#### Scenario: a subclass read through its parent's path
- **GIVEN** a special issue, a kind of magazine with no path of its own, stored under the magazines' path with a theme
- **WHEN** a client reads it through the magazines' path
- **THEN** the body's `type` is `SpecialIssue` and it holds the theme

#### Scenario: the parent's listing
- **GIVEN** the special issue
- **WHEN** a client lists the magazines
- **THEN** the special issue is listed as a special issue and counted in the total

#### Scenario: a filter on the subclass's own slot
- **GIVEN** the special issue with the theme `snow` and a plain magazine
- **WHEN** a client lists the magazines filtered by `theme` equal to `snow`
- **THEN** only the special issue is listed

#### Scenario: absent on the subclass's own slot
- **GIVEN** the special issue with a theme and a plain magazine
- **WHEN** a client lists the magazines with `absent=theme`
- **THEN** only the plain magazine is listed

#### Scenario: a sort on the subclass's own slot
- **GIVEN** the special issue with a theme and a plain magazine
- **WHEN** a client lists the magazines sorted by `theme`
- **THEN** the plain magazine comes first

#### Scenario: the OpenAPI lists the family
- **WHEN** a client reads the OpenAPI document
- **THEN** the magazines' create body is `anyOf` `Magazine` and `SpecialIssue`, its listing takes a `theme` filter, and the books' routes are as before

#### Scenario: a member of a collection
- **GIVEN** a shelf naming the special issue
- **WHEN** a client reads the shelf's members
- **THEN** the special issue is a member, as a special issue

#### Scenario: a subclass created through its parent's path
- **WHEN** a client creates a magazine with a body whose `type` names `SpecialIssue`
- **THEN** the answer is 201, the body is a special issue, and it is read back at its `Location`

#### Scenario: the class's own slot stays filterable
- **GIVEN** a class whose descendant declares one of the class's own slots with another range
- **WHEN** its listing is filtered or sorted on that slot
- **THEN** the filter and the sort apply, typed by the class

#### Scenario: a slot a descendant hides is not filterable
- **GIVEN** a class whose concrete descendant holds one of the class's own slots as internal
- **WHEN** its listing is filtered on that slot
- **THEN** the answer is 400 `bad-query`
