# Amendment (#644), owner's answers of 2026-12-01 (Q-12, Q-14, Q-17): proven over HTTP on the toy
# library, which gains SpecialShelf (is_a Shelf, no path) and StudyShelf (is_a Shelf, study-shelves).
# The task copies these scenarios to tests/feature/collection_holder_class.feature, with their steps.
# Requirement: rp-service-api / The router serves the collections that hold an aggregate.
# A holder stored with two types cannot be written through the API (the write path writes one type):
# that case is the unit test T13b, mapped to the scenario "a holder stored as a class and its parent".

Feature: A collection that holds a book is named by its own kind and read where it is served
  A client that lists the collections of a book learns what kind of collection each one is and
  where to read it, also when that kind is a special case of a shelf.

  Background:
    Given Ada has a library with the book "b1"

  # spec scenarios: a holder of a subclass collection; ... with a path of its own
  Scenario Outline: Each holder is named by its own kind and read where the library serves it
    Given a <kind> "h1" names the book "b1"
    When Ada reads the collections of the book "b1"
    Then "h1" is named a <class>
    And "h1" is read at <path>
    And reading "h1" there returns it

    Examples:
      | kind          | class        | path          |
      | shelf         | Shelf        | shelves       |
      | special shelf | SpecialShelf | shelves       |
      | study shelf   | StudyShelf   | study-shelves |
