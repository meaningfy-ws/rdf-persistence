# Proposed by the planner, 2026-11-29, after the owner's decisions (DEC-2: the root is a named IRI);
# the developer signs the scenarios off.
# Task 1.2 copies this file into tests/feature/value_class_mapping.feature, with its steps.
# The other new spec scenarios are proven by unit tests (design.md#tests).

Feature: A computed value is kept in a book's loaded graph and read back
  As a team that builds on the library service
  I want to keep a value the library computes, such as a loan check, beside the book it is about
  So that it is read back later, at the IRI I gave it, as the same value

  # spec: rp-aggregate-store / A value maps to and from a graph / a value in a loaded graph
  Scenario Outline: A loan check comes back from the book's loaded graph
    Given Ada's library holds the book b1
    And a loan check at the IRI https://example.org/checks/1 with the status <status> and the findings <findings>
    When the check is loaded as a graph of b1 and b1 is committed with it
    And a new session reads that loaded graph and the check is read from it at https://example.org/checks/1
    Then the check read equals the check loaded
    And its findings are <findings>

    Examples:
      | status  | findings |
      | overdue | a, b     |
      | ok      | none     |
