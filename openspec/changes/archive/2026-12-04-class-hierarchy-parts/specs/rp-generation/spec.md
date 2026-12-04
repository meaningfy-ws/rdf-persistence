## ADDED Requirements

### Requirement: A slot over a class family is typed as its concrete classes

A generated slot that holds its class inline (an owned part or a nested value, never a reference)
and whose range is a class with at least one concrete descendant in the generated schema (all its
modules) SHALL be typed, in the generated Python, in the generated TypeScript and
in the OpenAPI components, as the union of the range's concrete family: the range first when it is
concrete, then its concrete descendants by name; an abstract or mixin class SHALL NOT be a member.
The range is the slot's induced range, so a `slot_usage` that narrows it narrows the union. A slot
whose range has no concrete descendant SHALL keep the type it has today. A dump of a member
(`model_dump`, `model_dump_json`, with or without `exclude_none`) SHALL carry its own slots and its
class name under `type`, and SHALL validate back as the same member. A part's JSON-LD frame SHALL
nest the members' own owned parts and keep their own references as IRIs.

#### Scenario: the union in Python, TypeScript and OpenAPI
- **GIVEN** the toy's `Book.formats`, ranging over the abstract `Format` with the concrete
  `PrintFormat` and `DigitalFormat`
- **WHEN** the models are generated
- **THEN** the Python field is a list of `PrintFormat | DigitalFormat`, the TypeScript field an
  array of `PrintFormat | DigitalFormat`, and the OpenAPI items `anyOf` the two

#### Scenario: a concrete range keeps its place first
- **GIVEN** the toy's `Chapter.notes`, ranging over the concrete `Note` with the subclass `MarginNote`
- **WHEN** the models are generated
- **THEN** the field is a list of `Note | MarginNote`

#### Scenario: a member declared in an importing module
- **GIVEN** a schema whose range class is declared in one module and a concrete subclass in a
  module that imports it
- **WHEN** the models are generated
- **THEN** the union holds the subclass, and the generated package imports without error

#### Scenario: a dump validates back as the same member
- **GIVEN** a book holding a print format with no `pages` and a digital format of 4 MB
- **WHEN** the book is dumped with `exclude_none` and validated back
- **THEN** it holds a `PrintFormat` with no pages and a `DigitalFormat` of 4 MB, and each dumped
  format carries its `type`

#### Scenario: a reference stays an IRI
- **GIVEN** the toy's `Loan.lends`, a reference over the abstract `LendingItem`, whose kinds are concrete
- **WHEN** the models are generated
- **THEN** the field is typed as today, an IRI string

#### Scenario: a range with no concrete descendant is unchanged
- **GIVEN** the toolkit's own schema, where no inlined slot ranges over a class with a concrete descendant
- **WHEN** the models are generated
- **THEN** the generated toolkit code does not change
