# Signed off by the developer on 2026-11-28 (evidence/clarity-gate.md). Task 1.7 copies these scenarios
# verbatim to tests/feature/collection_members.feature, with their steps.
# Each scenario names its requirement: rp-service-api / The router serves a collection's members.

Feature: A collection's members are read over the generic API
  A client lists what a collection holds, and what the collections inside it hold, in pages,
  seeing only what it may read, without walking the collections itself.

  Background:
    Given Ada has a library with nesting shelves "root", "mid" and "leaf"
    And the shelf "root" holds the book "b1" and the shelf "mid"
    And the shelf "mid" holds the books "b2" and "b3" and the shelf "leaf"
    And the shelf "leaf" holds the books "b4" and "b5"

  # spec scenario: a shelf's own members
  Scenario: A plain read lists what the shelf itself holds
    When Ada reads the members of the shelf "root"
    Then she gets the book "b1" and the shelf "mid"
    And the total is 2 and the hidden count is 0

  # spec scenario: a deep read of three levels
  Scenario: A deep read lists the books of every level and no shelf
    When Ada reads the members of the shelf "root" deeply
    Then she gets the books "b1", "b2", "b3", "b4" and "b5"
    And the total is 5

  # spec scenarios: a hidden member, a hidden level
  Scenario Outline: What the reader may not read is counted, never shown
    Given Bob may read the library but not the <hidden> "<name>"
    When Bob reads the members of the shelf "root" deeply
    Then he gets the books <listed>
    And the hidden count is 1
    And "<name>" appears nowhere in the answer

    Examples:
      | hidden | name | listed                         |
      | book   | b3   | "b1", "b2", "b4" and "b5"      |
      | shelf  | leaf | "b1", "b2" and "b3"            |

  # spec scenario: paging after the walk
  Scenario: The counts are those of the whole walk on every page
    Given Bob may read the library but not the book "b3"
    When Bob reads the members of the shelf "root" deeply, 2 from the third
    Then he gets the books "b4" and "b5"
    And the total is 4 and the hidden count is 1

  # spec scenario: a deleted member
  Scenario: A member deleted since it was named is left out
    Given Ada has deleted the book "b1"
    When Ada reads the members of the shelf "root"
    Then she gets the shelf "mid"
    And the total is 1 and the hidden count is 0

  # spec scenario: the read right on the collection
  Scenario: Reading the members needs the right to read the shelf
    Given Bob may see the shelf "root" but not read it
    When Bob reads the members of the shelf "root"
    Then Bob is refused as forbidden
