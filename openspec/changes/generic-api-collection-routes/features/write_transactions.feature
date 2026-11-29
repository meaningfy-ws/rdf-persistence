# Provisionally signed off by the lead for the developer (owner away), 2026-11-28 (evidence/signoff.md).
# Task 2.5 copies these scenarios verbatim to tests/feature/write_transactions.feature, with their steps.
# Each scenario names its requirement: rp-service-api / Several aggregates are written in one transaction.

Feature: Several aggregates are written at once, or not at all
  A client changes several aggregates together, such as moving a book from one shelf to another,
  and either every change is stored or none is, and it is told which change stopped it.

  Background:
    Given Ada has a library with the shelf "a" holding the book "b1" and the empty shelf "b"

  # spec scenario: a book moves between two shelves
  Scenario: A book moves in one step
    When Ada sends together: shelf "b" now holds "b1", then shelf "a" now holds nothing
    Then both changes are stored, each with its new version
    And the shelf "b" holds the book "b1"
    And the shelf "a" holds nothing

  # spec scenarios: one stale version refuses all; one forbidden operation refuses all
  Scenario Outline: One refused change stops every change
    Given <condition>
    When <caller> sends together: shelf "b" now holds "b1", then shelf "a" now holds nothing
    Then the answer is <answer> for change 1
    And the shelf "a" holds the book "b1"
    And the shelf "b" holds nothing

    Examples:
      | condition                                      | caller | answer             |
      | the shelf "a" changed since Ada read it        | Ada    | a version conflict |
      | Bob may change the shelf "b" but not "a"       | Bob    | forbidden          |

  # spec scenario: an invalid body in one operation
  Scenario: An invalid new book stops the others
    When Ada sends together three new books, the third without a title
    Then the answer is an invalid body for change 2
    And no new book is stored

  # spec scenario: a cycle made across two operations
  Scenario: Two changes that together make a cycle are refused
    Given the nesting shelves "x" and "y", neither holding the other
    When Ada sends together: shelf "x" now holds "y", then shelf "y" now holds "x"
    Then the answer is an invalid body for change 1
    And neither shelf holds the other

  # spec scenario: one aggregate twice
  Scenario: The same shelf cannot be changed twice at once
    When Ada sends together two changes of the shelf "a"
    Then the answer is an invalid body for change 1
    And the shelf "a" holds the book "b1"

  # spec scenarios: unlink and delete in one batch; unlink, then delete
  Scenario: Removing from holders and deleting is two steps
    Given the shelf "h" holds the author "a1", which nothing else refers to
    When Ada sends together: shelf "h" now holds nothing, then delete the author "a1"
    Then the answer is in use, naming the shelf "h"
    And the shelf "h" holds the author "a1"
    When Ada changes the shelf "h" to hold nothing
    And Ada deletes the author "a1"
    Then the author "a1" is gone

  # spec scenario: too many operations
  Scenario: Too many changes at once are refused whole
    Given a transaction takes at most 2 changes
    When Ada sends together three new books
    Then the answer is too large, for no change in particular
    And no new book is stored
