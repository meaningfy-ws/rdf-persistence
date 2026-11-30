# Proposed by the planner (owner away), 2026-12-01; the owner signs the scenarios off (tasks.md, Open issues).
# Task 1.4 copies these scenarios verbatim to tests/feature/collections_of_route.feature, with their steps.
# Each scenario names its requirement: rp-service-api / The router serves the collections that hold an aggregate.

Feature: The collections that hold an aggregate are read over the generic API
  A client shows, for one aggregate, every collection that holds it, by name or by rule, seeing
  only the collections it may read and how many it may not.

  Background:
    Given Ada has a library with the poetry book "b3"
    And the shelf "s1" names the book "b3"
    And the shelf "s2" holds every poetry book by its rule

  # spec scenario: by name and by rule
  Scenario: Each holder says where to read it and how it holds
    When Ada reads the collections of the book "b3"
    Then she gets the shelves "s1" and "s2", in that order
    And "s1" holds it by name and "s2" by rule
    And each names its class and where the shelf is read
    And the total is 2 and the hidden count is 0

  # spec scenario: a collection that names and selects
  Scenario: A shelf that names the book and selects it is listed once, by name
    Given the shelf "s3" names the book "b3" and holds every poetry book by its rule
    When Ada reads the collections of the book "b3"
    Then "s3" is listed once and holds it by name

  # spec scenario: a hidden holder
  Scenario: A holder the reader may not read is counted, never shown
    Given Bob may read the library but not the shelf "s2"
    When Bob reads the collections of the book "b3"
    Then he gets the shelf "s1"
    And the hidden count is 1
    And the shelf "s2" is nowhere in the answer

  # spec scenario: pages keep their counts
  Scenario Outline: Every page tells the same counts
    Given Bob may read the library but not the shelf "s2"
    And the shelves "s4" and "s5" name the book "b3"
    When Bob reads the collections of the book "b3" with a page of <limit> from <offset>
    Then he gets <shelves>
    And the total is 3 and the hidden count is 1

    Examples:
      | limit | offset | shelves          |
      | 2     | 0      | "s1" and "s4"    |
      | 2     | 2      | "s5"             |
      | 2     | 9      | no shelf         |

  # spec scenario: no aggregate of the route's class
  Scenario Outline: Something that is no book has no book's collections
    When Ada reads the collections of the book "<id>"
    Then the answer is not found

    Examples:
      | id      |
      | nobody  |
      | s1      |

  # spec scenario: a refused query
  Scenario Outline: Only paging is taken
    When Ada reads the collections of the book "b3" with the query "<query>"
    Then the answer is a bad query

    Examples:
      | query        |
      | sort=label   |
      | by_rule=true |
      | limit=0      |
