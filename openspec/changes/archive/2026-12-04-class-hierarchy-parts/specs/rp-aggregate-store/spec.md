## ADDED Requirements

### Requirement: An owned part is read as the class it is stored as

The `Mapper` SHALL read an owned part, and on the value path a nested value, as the most specific
of its stored `rdf:type` classes that belong to the concrete family of the slot's range (the
range when concrete, and its concrete descendants). A part with no stored type SHALL be read as
the range when the range is concrete and has no descendant. Any other part (typed outside the
family, typed only as an abstract class, or untyped over a range with descendants) SHALL raise
`StoredDataInvalid` naming the owner class, the slot, the node, its stored types and the classes
allowed. The `Mapper` SHALL write a part with the type of its own class, as it does.

#### Scenario: both kinds round-trip
- **GIVEN** a book holding a print format of 300 pages printed by author a1, and a digital format
  with a file size and one checksum
- **WHEN** it is written to a graph and read back
- **THEN** the formats are a `PrintFormat` with 300 pages and the IRI of a1, and a `DigitalFormat`
  with its file size and its checksum

#### Scenario: a part typed only as the abstract class
- **GIVEN** a stored book whose format node is typed only `lib:Format`
- **WHEN** the book is read
- **THEN** the read raises `StoredDataInvalid` naming `Book.formats`, `lib:Format`, `PrintFormat`
  and `DigitalFormat`

#### Scenario: a part typed outside the family
- **GIVEN** a stored book whose format node is typed `lib:Note`
- **WHEN** the book is read
- **THEN** the read raises `StoredDataInvalid` naming `Book.formats` and the allowed classes

#### Scenario: a part with two types of the family
- **GIVEN** a stored chapter whose note node is typed `lib:Note` and `lib:MarginNote`
- **WHEN** the book is read
- **THEN** the note is a `MarginNote`
