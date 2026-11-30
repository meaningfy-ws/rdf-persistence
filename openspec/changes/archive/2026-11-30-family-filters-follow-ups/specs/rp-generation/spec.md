## MODIFIED Requirements

### Requirement: The TypeScript names the family of a served class

For each served aggregate root that has concrete descendants, `rp-generate` SHALL write, in the
TypeScript module that declares the root, `export type <Root>Family = <Root> | <Descendant> …;`, the
root first and its concrete descendants by name, a class that takes the root or a descendant as a
mixin included, importing a descendant from another module as a type. It SHALL write none for a
class without descendants. It SHALL fail, naming both, when the schema declares a class or an enum
with the name of such a type.

#### Scenario: a served class with a subclass
- **GIVEN** the toy's `Magazine`, served at `magazines`, and `SpecialIssue`, a kind of magazine with no path of its own
- **WHEN** the developer regenerates
- **THEN** `books.ts` holds `export type MagazineFamily = Magazine | SpecialIssue;` and no family type for `Book`

#### Scenario: a declared name equal to a family type
- **GIVEN** a schema that declares a class `MagazineFamily` beside a served `Magazine` with a subclass
- **WHEN** the developer regenerates
- **THEN** it fails naming `MagazineFamily` and `Magazine`

#### Scenario: a class that takes the served class as a mixin
- **GIVEN** a served class and a concrete class that takes it as a mixin
- **WHEN** the developer regenerates
- **THEN** the served class's family type lists the mixin user too
