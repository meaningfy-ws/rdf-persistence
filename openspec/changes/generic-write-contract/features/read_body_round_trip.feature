# Not yet signed off: awaiting the developer (evidence/signoff.md, tasks.md 0.12).
# Task 1.3 copies these scenarios verbatim to tests/feature/read_body_round_trip.feature, with their steps.
# Each scenario names its requirement: rp-service-api / A read body goes back unchanged.

Feature: What a client reads it can send back
  A client reads an aggregate, changes nothing or one field, and sends the body back as it got it,
  through the replace, a batch or its generated class, without removing anything first.

  Background:
    Given Ada has a library with the book "Dune", which has a chapter with a note

  # spec scenario: a book goes back as it was read
  Scenario: A book goes back as it was read
    When Ada reads the book "Dune"
    And Ada sends the body she read back as the book's replacement
    Then the replacement is accepted
    And the book "Dune" is as it was

  # spec scenario: every class written by clients
  Scenario: Every kind of aggregate a client writes goes back
    Given one aggregate of each kind a client writes
    When Ada reads each one and sends its body back
    Then every replacement is accepted

  # spec scenario: the tenant root
  Scenario: The library's own record goes back
    When Ada reads the library's own record and sends it back
    Then the replacement is accepted

  # spec scenario: in a batch
  Scenario: A read body goes back in a batch
    When Ada sends the body she read of "Dune" as the one change of a batch
    Then the batch is accepted

  # spec scenario: a type of another class
  Scenario: A body that names another kind is refused
    When Ada sends the book "Dune" back saying it is an author
    Then the answer is an invalid body
    And the book "Dune" is as it was

  # spec scenario: the generated class takes a read body
  Scenario: The generated class takes what a read gave
    When Ada reads the book "Dune"
    Then the body she read is a valid Book
    And it is not a valid Author
