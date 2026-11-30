## ADDED Requirements

### Requirement: A route serves its class's subclasses as themselves

The generic route of a class SHALL serve an aggregate stored as a descendant of that class as the
class it is stored as, the most specific class of the route's class and its descendants among its
stored types: a read, the answer of a create or a replace, a listing item and a collection's member
SHALL carry that class's `type` and slots. A listing of a class SHALL include the aggregates of its
descendants. Its filters and sort SHALL take any listable slot of the class or a descendant that
every class inducing it induces with the same predicate, range and multiplicity; any other slot
SHALL answer 400 `bad-query`. An equality or contains filter SHALL never match an aggregate without
a value for the slot, `absent` SHALL match it whatever its class, and a sort SHALL place it as an
aggregate with no value. A create SHALL accept a body whose `type` names the route's class or a
descendant, single or in a batch, and SHALL mint the IRI the route reads. For a route whose class
has descendants, the OpenAPI document SHALL give the request bodies, the answers and the listing
items as `anyOf` the concrete classes of the family, and its filter and sort parameters SHALL be
the family's; for any other route it SHALL be unchanged.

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

### Requirement: A replace keeps the class of the aggregate it replaces

A generic replace, through the single route or as a `PUT` operation of a batch, SHALL store the
aggregate as the class it is stored as, the most specific class of the route's class and its
descendants among its stored types. A body that names no `type` SHALL be read as that class, its
slots included. A body whose `type` names any other class SHALL answer 422 `invalid-body` and
change nothing. A route whose class has no descendant SHALL read the store no more than before.

#### Scenario: a subclass replaced without type stays the subclass
- **GIVEN** a special issue, a kind of magazine with no path of its own, stored under the magazines' path
- **WHEN** a client replaces it through the magazines' path with a body that names no `type`
- **THEN** the answer is 200 and the aggregate is still a special issue

#### Scenario: the subclass's own slot without type
- **GIVEN** the special issue
- **WHEN** a client replaces it through the magazines' path with a body that sets its `theme` and names no `type`
- **THEN** the answer is 200 and the special issue holds the new `theme`

#### Scenario: a type naming another class of the family
- **GIVEN** the special issue
- **WHEN** a client replaces it with a body whose `type` names `Magazine`
- **THEN** the answer is 422 `invalid-body` and the special issue is unchanged

#### Scenario: in a batch
- **GIVEN** the special issue
- **WHEN** a batch holds one `PUT` operation of it through the magazines' path, with a body that names no `type`
- **THEN** the answer is 200 with one result of status 200, and the aggregate is still a special issue

## MODIFIED Requirements

### Requirement: A read body goes back unchanged

For every aggregate class written by clients, and for the tenant root, the JSON body a read
answers SHALL be accepted unchanged by the generic replace with the read's `ETag` in `If-Match`,
and as the body of a `PUT` operation of a batch: its `id`, its `type` and the `id` and `type` of
its parts included. `type` SHALL stay writable: a create may name the route's class or one of its
subclasses, a replace only the class the aggregate is stored as, by the name or the IRI a read
gives, and any other `type` SHALL answer 422 `invalid-body`. The generated class of an aggregate
SHALL validate the body a read of that class answers: a top-level `type` equal to the class's name
SHALL be accepted and dropped, and any other `type` SHALL be refused, unless the class has a field
of its own named or aliased `type`.

#### Scenario: a book goes back as it was read
- **GIVEN** a book with a chapter and a note, read as JSON with its `ETag`
- **WHEN** the client replaces the book with the same body and that `ETag`
- **THEN** the answer is 200 and the book describes the same triples as before

#### Scenario: every class written by clients
- **WHEN** each aggregate class written by clients is read and replaced with the body it was read as
- **THEN** every replace answers 200

#### Scenario: the tenant root
- **WHEN** the tenant root is read and replaced with the body it was read as
- **THEN** the answer is 200

#### Scenario: in a batch
- **WHEN** a book's read body is sent as the body of a batch `PUT` operation with its version
- **THEN** the answer is 200 with one result of status 200

#### Scenario: a type of another class
- **WHEN** a client replaces a book with a body whose `type` names `Author`
- **THEN** the answer is 422 `invalid-body` and the book is unchanged

#### Scenario: the generated class takes a read body
- **GIVEN** the body a read of a book answered
- **WHEN** it is validated as the generated `Book`
- **THEN** it gives a `Book`, and validating it as the generated `Author` is refused
