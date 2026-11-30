# Signed off by the owner, 2026-11-30 (evidence/signoff.md).
# Task 2.7 copies these scenarios verbatim to tests/feature/batch_json_ld.feature, with their steps.
# Each scenario names its requirement: rp-service-api / A batch operation carries a JSON-LD body,
# or / A consumer derives slots on the generic writes.

Feature: A batch takes JSON-LD changes as the single routes do
  A client that writes JSON-LD sends several changes together in JSON-LD, mixed with plain JSON, and
  either every change is stored or none is, and it is told which change stopped it.

  Background:
    Given Ada has a library with the empty shelf "a" and the book "Dune", which has a chapter

  # spec scenario: JSON-LD and JSON operations in one batch
  Scenario: A JSON-LD change and a JSON change go together
    When Ada sends together: a new author written as JSON-LD, then shelf "a" now holds "Dune" as JSON
    Then both changes are stored
    And the author holds what the same author sent alone as JSON-LD would hold

  # spec scenario: a JSON-LD replace in a batch
  Scenario: A book replaced as JSON-LD in a batch keeps its chapter
    When Ada sends together: the book "Dune" written as JSON-LD, naming its chapter, at its version
    Then the change is stored
    And the book "Dune" still holds that chapter

  # spec scenario: a JSON-LD batch operation of a transformed class
  Scenario: A JSON-LD book in a batch gets its derived name
    Given the service derives a book's label from its ISBN and its author's label
    And Ada has the author "Frank Herbert"
    When Ada sends together a new book written as JSON-LD, with ISBN "0441013597" by "Frank Herbert" and no label
    Then the book is stored with the label "0441013597 by Frank Herbert"

  # spec scenario: a malformed JSON-LD operation refuses the batch
  Scenario: A malformed JSON-LD change stops every change
    When Ada sends together two new authors, the second written as JSON-LD with a context fetched from elsewhere
    Then the answer is an invalid body for change 1
    And no new author is stored

  # spec scenario: an unknown content type
  Scenario: A change in an unknown format stops the batch
    When Ada sends together a new author whose format is Turtle
    Then the answer is an invalid body, for no change in particular
    And no new author is stored
