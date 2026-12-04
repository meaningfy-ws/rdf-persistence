# Acceptance demo of the EPIC class-hierarchy-parts (task 3.1, epic-delivery): the developer runs
# it against the toy library service and the converter, then accepts or lists what is missing.
# Scenarios S1 to S11 of design.md, signed off 2026-12-02. No step definitions: a person runs it.
# Record each run in openspec/changes/archive/2026-12-04-class-hierarchy-parts/evidence/acceptance.md (scenario,
# pass or fail, date, environment).

@manual
Feature: Acceptance demo: a part is the class it is, everywhere
  The developer sees, on the toy library, that a book's formats and a chapter's notes keep their
  kind through every path, and that the rule naming a node's class is one rule.

  Background:
    Given the toy library service runs locally with a library for Ada

  # S1
  Scenario: Both kinds of format round-trip
    Given Ada creates a book with a print format of 300 pages printed by an author and a digital format of 4 MB with one checksum
    When she reads the book
    Then the first format is a print format with 300 pages and the author's IRI
    And the second is a digital format of 4 MB holding its checksum

  # S2
  Scenario: A format stored only as a format is refused on read
    Given a stored book whose format node has been retyped by SPARQL to the format kind only
    When she reads the book
    Then the read fails as stored data that is invalid, naming the book's formats, the format kind and the print and digital formats
    When she runs the how-to's SPARQL update that retypes the part
    Then the book reads again

  # S3
  Scenario: A dumped book validates back as the same formats
    Given a book model with a print format with no pages and a digital format of 4 MB
    When it is dumped leaving out empty values and validated back
    Then it holds a print format with no pages and a digital format of 4 MB
    And each dumped format carries its kind

  # S4
  Scenario: A format that names no kind is refused
    When she creates a book whose one format names no kind and holds 300 pages
    Then the answer is 422 naming the format kind and its print and digital formats
    And no book is stored

  # S5
  Scenario: A format that names its kind is stored as it
    When she creates a book whose one format is a print format of 300 pages
    Then the answer is 201
    And the book read back holds a print format of 300 pages

  # S6
  Scenario: A read then a replace changes nothing
    Given a book with both kinds of format, and a chapter with a note and a margin note on the left side
    When she reads the book as plain JSON and replaces it with that body
    Then the answer is 200
    And the book read back is unchanged, the margin note still on the left side

  # S7
  Scenario: A study shelf is created at its own path only
    When she creates a study shelf at the shelves' path
    Then the answer is 422 naming the study shelves' path
    When she creates a special shelf at the shelves' path
    Then the answer is 201

  # S8
  Scenario: A shelf stored as two kinds is one referrer
    Given a shelf stored as a shelf and a study shelf that names a book
    When she lists the book's referrers
    Then the shelf is listed once as a study shelf, and the total is 1

  # S9
  Scenario: The validators keep their stricter answer
    When she runs the unit tests of the shared most-specific rule and of the aggregate validators
    Then two unrelated kinds give the first by name by default and none in the strict mode
    And a root typed with two unrelated kinds, a mixin pair included, is still refused

  # S10
  Scenario: The converter refuses one role drawn to two kinds
    When she checks the two-association model with the converter's check mode
    Then the check fails naming the class, the role and both target kinds, suggesting an abstract parent
    When she converts the model drawn with one association to the abstract parent
    Then it converts and the role ranges over the parent

  # S11
  Scenario: The generated types name both formats
    When she regenerates the toy's models
    Then the Python, the TypeScript and the contract's components type a book's formats as a print format or a digital format
