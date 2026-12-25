# Proposed by the planner on 2026-12-01, provisional; the owner signs the scenarios off at review.
# Task 1.3 copies these scenarios to tests/feature/write_rule_hidden_referrers.feature, with steps.
# Requirements: rp-service-api / A consumer rule learns that a hidden aggregate refers to the root
# it guards; rp-access / A write rule learns of hidden aggregates only what refers to its own root.

Feature: A rule refuses a write while a hidden aggregate refers to what is written
  A library refuses to change or remove a shelf while any book stands on it, including books
  the person writing may not read, without ever showing those books.

  Background:
    Given a library whose rule refuses to change or remove a shelf that any book stands on
    And Bob may change shelves in the library
    And the shelf "s1" is in the library

  # spec scenario: a hidden aggregate refers to the root (#652's reproduction)
  Scenario Outline: A book Bob may not read still holds the shelf
    Given the book "b2" stands on the shelf "s1"
    And Bob may not read the book "b2"
    When Bob <action> the shelf "s1"
    Then the <action> is refused
    And the shelf "s1" is unchanged
    And the refusal names no book

    Examples:
      | action  |
      | renames |
      | deletes |

  # spec scenario: only readable referrers
  Scenario: A book Bob may read holds the shelf
    Given the book "b1" stands on the shelf "s1"
    And Bob may read the book "b1"
    When Bob renames the shelf "s1"
    Then the rename is refused

  # spec scenario: a hidden referrer by another slot or of another class
  Scenario: A hidden book on another shelf does not hold this one
    Given the book "b3" stands on the shelf "s2"
    And Bob may not read the book "b3"
    When Bob renames the shelf "s1"
    Then the shelf "s1" has its new name

  # rp-access scenario: a value probe stays blind
  Scenario: Guessing a hidden book's isbn tells only that some book holds it
    Given the library refuses a second book with an isbn another book holds
    And the book "b2" has the isbn "978-0"
    And Bob may not read the book "b2"
    When Bob adds a book with the isbn "978-0"
    Then the answer is not the library's isbn refusal
    And no book Bob may not read is named
