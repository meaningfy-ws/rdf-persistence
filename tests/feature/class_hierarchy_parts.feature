# EPIC class-hierarchy-parts (openspec/changes/class-hierarchy-parts): a part is kept, read and
# written as the class it is, and a subclass with a path of its own is created only there.
# Scenarios S1 to S11 of design.md, signed off 2026-12-02 (inputs/qa.md Q-9b).
# Proven over HTTP on the toy library (DEC-8: a book's formats, a chapter's notes, the shelves).
# S2, S3, S9, S10 and S11 are proven below the service, in unit and generator tests (tasks 1.1 to
# 1.4, 2.1, 2.4); the acceptance demo walks them all (tests/manual/class_hierarchy_parts_demo.feature).
# Requirements: rp-service-api / A plain JSON part is typed by the class it names (stage 1);
#               rp-service-api / A route serves its class's subclasses as themselves (stage 2);
# S8 (rp-reverse-references / A session lists the referrers of a resource) is proven over HTTP
# beside the other referrer scenarios, in tests/feature/aggregate_referrers.feature.

Feature: A part is read and written as the class it is
  A client writes a book's formats and a chapter's notes each as its own kind, reads them back as
  that kind, and is told which kinds it may name when it names none.

  # S1, S6 · spec scenario: a read then a replace keeps both kinds (stage 1)
  Scenario: A read then a replace keeps both kinds of format and of note
    Given Ada has a library
    And a book with a print format of 300 pages printed by an author and a digital format with one checksum
    And a chapter of the book with a note and a margin note on the left side
    When Ada reads the book
    And Ada replaces the book with what she read
    Then the replace is accepted
    And the book read back is unchanged
    And its print format has 300 pages and names the author by IRI
    And its digital format holds its checksum nested
    And its note is a plain note and its margin note keeps the left side

  # S4 · spec scenarios: a part without a type, an empty part, over an abstract range (stage 1)
  Scenario Outline: A format that names no kind is refused with the kinds it may name
    Given Ada has a library
    When Ada creates a book with the formats <formats>
    Then the create is refused as an invalid body naming <names>
    And no book is stored

    Examples:
      | formats          | names                                 |
      | [{"pages": 300}] | Format                                |
      | [{}]             | Format, DigitalFormat and PrintFormat |

  # S4 · D-5 step 3, a JSON-LD body: a part typed only as the abstract kind (stage 1)
  Scenario: A linked-data format typed only as a format is refused
    Given Ada has a library
    When Ada creates a book in linked data with a format typed only as a format
    Then the create is refused as an invalid body naming Format, DigitalFormat and PrintFormat
    And no book is stored

  # D-5 step 1: a kind outside the family is refused as it is today (stage 1)
  Scenario: A format that names a kind of note is refused
    Given Ada has a library
    When Ada creates a book with the formats [{"type": "Note"}]
    Then the create is refused as an invalid body naming Format and Note
    And no book is stored

  # S5 · spec scenario: a typed part (stage 1)
  Scenario: A format that names its kind is stored as that kind
    Given Ada has a library
    When Ada creates a book with the formats [{"type": "PrintFormat", "pages": 300}]
    Then the create is accepted
    And the book read back holds a print format of 300 pages

  # S4 · spec scenario: the refusal does not depend on the IRI policy (stage 1)
  Scenario: The refusal is the same when a part's IRI names its kind
    Given the library service runs under a policy whose part IRIs name the part's kind
    And Ada has a library
    When Ada creates a book with the formats [{}]
    Then the create is refused as an invalid body naming Format, DigitalFormat and PrintFormat
    And no book is stored

  # DD-21 · spec scenario: a plain JSON read of a part stored as the abstract class (fix stage)
  Scenario: A plain JSON read of a part stored as the abstract class is refused
    Given Ada has a library
    And a book with a print format of 300 pages printed by an author and a digital format with one checksum
    And a chapter of the book with a note and a margin note on the left side
    And the store holds the book's print format typed only as a format
    When Ada reads the book as plain JSON
    Then the read is refused as an internal error
    When Ada reads the book as linked data
    Then the read shows the print format typed as a format

  # S7 · spec scenario: a subclass with a path of its own created through its parent's path (stage 2)
  Scenario Outline: A study shelf is created only at its own path
    Given Ada has a library
    When Ada creates <how> at the shelves' path
    Then <answer>
    And <stored>

    Examples:
      | how                                                          | answer                                                            | stored                    |
      | a shelf whose kind is study shelf                            | the create is refused as an invalid body naming study-shelves     | no shelf is stored        |
      | a study shelf as one operation of a batch                    | that operation is refused as an invalid body naming study-shelves | no shelf is stored        |
      | a linked-data shelf typed both special shelf and study shelf | the create is refused as an invalid body naming study-shelves     | no shelf is stored        |
      | a shelf whose kind is special shelf                          | the create is accepted                                            | a special shelf is stored |
