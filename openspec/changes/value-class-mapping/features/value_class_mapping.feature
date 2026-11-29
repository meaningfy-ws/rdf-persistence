# Proposed by the planner, owner away, 2026-11-29; the developer signs the scenarios off.
# Task 1.3 copies this file into tests/feature/value_class_mapping.feature, with its steps.
# The other new spec scenarios are proven by unit tests (design.md#tests).

Feature: A computed value is kept in a book's loaded graph and read back
  As a team that builds on the library service
  I want to keep a value the library computes, such as a loan check, beside the book it is about
  So that it is read back later as the same value, without an IRI made up for it

  # spec: rp-aggregate-store / A value maps to and from a graph / a value in a loaded graph
  Scenario Outline: A loan check comes back from the book's loaded graph
    Given Ada's library holds the book b1
    And a loan check with the status <status> and the findings <findings>
    When the check is loaded as a graph of b1 and b1 is committed with it
    And a new session reads that loaded graph and the check is read from it
    Then the check read equals the check loaded
    And its findings are <findings>

    Examples:
      | status  | findings |
      | overdue | a, b     |
      | ok      | none     |
