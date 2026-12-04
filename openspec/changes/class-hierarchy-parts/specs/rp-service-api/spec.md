## MODIFIED Requirements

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
value. A create SHALL accept a body whose `type` names the route's class or a descendant that the
route serves (one whose most specific served root is the route's class), single or in a batch, and
SHALL mint the IRI the route reads. A create whose body, of any media type, names a descendant
served by a route of its own (among its root types, one whose most specific served root is another class) SHALL answer 422
`invalid-body` naming that route's path, and SHALL store nothing. For a route whose class has
descendants, the OpenAPI document SHALL give the create request body as `anyOf` the write forms of
the concrete classes of the family that the route serves (as "A create or replace body asks only
what the client sends" states), the replace request body as `anyOf` the write forms of every
concrete class of the family, the answers and the listing items as `anyOf` the concrete classes
of the family, and its filter and sort parameters SHALL be the family's; for any other route they
SHALL be those of its one class.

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
- **THEN** the magazines' create body is `anyOf` `MagazineWrite` and `SpecialIssueWrite`, their answers `anyOf` `Magazine` and `SpecialIssue`, the listing takes a `theme` filter, and the books' bodies are `BookWrite` and their answers `Book`

#### Scenario: the OpenAPI create body leaves out a subclass served elsewhere
- **WHEN** a client reads the OpenAPI document
- **THEN** the shelves' create body names `ShelfWrite` and `SpecialShelfWrite` and not
  `StudyShelfWrite`, and the shelves' answers include `StudyShelf`

#### Scenario: a member of a collection
- **GIVEN** a shelf naming the special issue
- **WHEN** a client reads the shelf's members
- **THEN** the special issue is a member, as a special issue

#### Scenario: a subclass created through its parent's path
- **WHEN** a client creates a magazine with a body whose `type` names `SpecialIssue`
- **THEN** the answer is 201, the body is a special issue, and it is read back at its `Location`

#### Scenario: a subclass with a path of its own created through its parent's path
- **WHEN** a client creates a shelf with a body whose `type` names `StudyShelf`, alone or as a
  `POST` operation of a batch, or with a JSON-LD body whose root is typed both `SpecialShelf` and
  `StudyShelf`
- **THEN** the answer (or that operation's result) is 422 `invalid-body` naming `study-shelves`,
  and no shelf is stored

#### Scenario: the class's own slot stays filterable
- **GIVEN** a class whose descendant declares one of the class's own slots with another range
- **WHEN** its listing is filtered or sorted on that slot
- **THEN** the filter and the sort apply, typed by the class

#### Scenario: a slot a descendant hides is not filterable
- **GIVEN** a class whose concrete descendant holds one of the class's own slots as internal
- **WHEN** its listing is filtered on that slot
- **THEN** the answer is 400 `bad-query`

## ADDED Requirements

### Requirement: A plain JSON part is typed by the class it names

A plain JSON write SHALL read each owned part as the class its `type` names, the slot's range or
a descendant of it, and SHALL check the part's keys against that class; a part without a `type` is
the range. A part whose class, after this, is abstract (in a plain JSON or a JSON-LD body) SHALL
answer 422 `invalid-body` naming the range and its concrete classes; an abstract class SHALL never
be stored as a part's type. A `type` naming a class outside the range's family SHALL answer 422
`invalid-body`, as it does. A plain JSON read of an aggregate holding a part stored typed none of
its slot's concrete classes SHALL be refused as the `Mapper` refuses it (`StoredDataInvalid`,
500 `internal-error`); the JSON-LD and RDF forms SHALL show the stored data as it is.

#### Scenario: a part without a type over an abstract range
- **WHEN** a client creates a book with `"formats": [{"pages": 300}]`
- **THEN** the answer is 422 `invalid-body` naming `Format`, and nothing is stored

#### Scenario: an empty part over an abstract range
- **WHEN** a client creates a book with `"formats": [{}]`
- **THEN** the answer is 422 `invalid-body` naming `Format`, `DigitalFormat` and `PrintFormat`

#### Scenario: a typed part
- **WHEN** a client creates a book with `"formats": [{"type": "PrintFormat", "pages": 300}]`
- **THEN** the answer is 201 and the book read back holds a print format of 300 pages

#### Scenario: a read then a replace keeps both kinds
- **GIVEN** a book holding a print format and a digital format, and a chapter holding a note and a
  margin note
- **WHEN** a client reads the book as plain JSON and replaces it with that body
- **THEN** the answer is 200 and the book read back is unchanged: both formats (the digital
  format's checksum nested, the print format's `printed_by` an IRI), the note still a `Note`, the
  margin note still a `MarginNote` with its `margin_side`

#### Scenario: a plain JSON read of a part stored as the abstract class
- **GIVEN** a book whose print format is stored typed only `lib:Format`
- **WHEN** a client reads the book as plain JSON
- **THEN** the answer is 500 `internal-error`, and the read as JSON-LD still shows the format typed
  `Format`

#### Scenario: the refusal does not depend on the IRI policy
- **GIVEN** an IRI policy whose part template uses the part's type
- **WHEN** a client creates a book with `"formats": [{}]`
- **THEN** the answer is 422 `invalid-body` naming `Format`, `DigitalFormat` and `PrintFormat`
