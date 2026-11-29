# Provisionally signed off by the lead for the developer (owner away), 2026-11-28 (evidence/signoff.md).
# Task 1.8 copies these scenarios verbatim to tests/feature/collection_cascade.feature, with their steps.
# Each scenario names its requirement: rp-service-api / A collection is deleted with its members on request.

Feature: A collection is deleted together with its members
  A client deletes a collection and everything it holds in one step, or nothing, never leaving a
  member the caller could not delete, or one still in use elsewhere, half removed.

  Background:
    Given Ada has a library with the shelf "s" holding the books "b1" and "b2"

  # spec scenario: a shelf goes with its books
  Scenario: The shelf and its books go together
    When Ada deletes the shelf "s" with its members at its current version
    Then the shelf "s" and the books "b1" and "b2" are gone

  # spec scenario: a plain delete keeps the members
  Scenario: Without asking for the members, they stay
    When Ada deletes the shelf "s" at its current version
    Then the shelf "s" is gone
    And the books "b1" and "b2" are still stored

  # spec scenario: a member in use refuses the whole cascade
  Scenario: A member held from outside stops everything
    Given the shelf "s2" holds the author "a1"
    And the book "b9", outside the shelf, is written by "a1"
    When Ada deletes the shelf "s2" with its members at its current version
    Then the answer is in use, naming the book "b9" by "written_by"
    And the shelf "s2" and the author "a1" are still stored

  # error matrix: a member held only from inside the cascade
  Scenario: A member held only by another member does not stop it
    Given the shelf "s3" holds the author "a2" and the book "b7" written by "a2"
    When Ada deletes the shelf "s3" with its members at its current version
    Then the shelf "s3", the author "a2" and the book "b7" are gone

  # spec scenario: a member the caller may not delete
  Scenario: A member the caller may not delete stops everything
    Given Bob may delete the shelf "s" and the book "b1" but not the book "b2"
    When Bob deletes the shelf "s" with its members at its current version
    Then the answer is forbidden
    And the shelf "s" and the books "b1" and "b2" are still stored

  # spec scenario: a member the service writes
  Scenario: A member only the service writes stops everything
    Given the shelf "s" also holds a record that only the service writes
    When Ada deletes the shelf "s" with its members at its current version
    Then the answer is a bad query naming the record's class
    And the shelf "s" and the books "b1" and "b2" are still stored

  # spec scenario: an unknown cascade; error matrix rows for the version
  Scenario Outline: A delete with members that is not well asked deletes nothing
    When Ada deletes <target> with <request>
    Then the answer is <answer>
    And the shelf "s" and the books "b1" and "b2" are still stored

    Examples:
      | target           | request                                   | answer                |
      | the shelf "s"    | the members "all" at its current version  | a bad query           |
      | the book "b1"    | its members at its current version        | a bad query           |
      | the shelf "s"    | its members and no version                | a precondition required |
      | the shelf "s"    | its members at an old version             | a version conflict    |
