# Provisionally signed off by the planner for the developer (owner away), 2026-11-29; the owner's
# decisions of 2026-11-29 (DEC-2 changed: the cascade relies on its nested reads too) change no
# scenario: the cascade's is a pin, green before and after.
# Sign-off record of the new spec scenarios. Each is proven by the unit or integration test named
# in design.md#tests; no step definitions are written (no tier overlap).

Feature: A guard that looks in force is in force
  As a team that builds on the library service
  I want every save, cascade and guard context to check what it says it checks
  So that a race or a direct call never stores what the rules refuse

  # spec: rp-reference-collections / A collection may nest collections of its own kind / a new holder races a member-class change (T1, T4)
  Scenario: A shelf's member class changes before the shelf that nests it is saved
    Given the shelf S of books, which no shelf nests
    And Ada starts a save that makes the nesting shelf P hold S
    When Pia changes S to a shelf of authors and her save is stored first
    Then Ada's save is refused as a conflict naming S
    And P does not hold S

  # spec: rp-reference-collections / A collection may nest collections of its own kind / the member class changes between the save's reads (T2)
  Scenario: A shelf's member class changes while the save that nests it is being checked
    Given the shelf S of books, which no shelf nests
    When Ada saves the nesting shelf P holding S
    And Pia's change of S to a shelf of authors is stored right after Ada's save read S
    Then Ada's save is refused as a conflict naming S
    And P does not hold S

  # spec: rp-reference-collections / Deleting a collection ... / a nested collection's member class changes during a cascade (T3)
  Scenario: A nested shelf changes while its holder is deleted with its members
    Given the nesting shelf L1 holding the nested shelf L2 of books
    When Ada deletes L1 with its members
    And Pia changes L2 to a shelf of authors before Ada's delete is applied
    Then Ada's delete is refused as a conflict naming L2
    And L1 and L2 are still stored

  # spec: rp-reference-collections / Deleting a collection ... / a cascade over a member the service writes, called from code (T5)
  Scenario: The application's code deletes a shelf with a member the service writes
    Given the shelf s1 naming the author a1, whose class the service writes
    When the application's own code deletes s1 with its members
    Then it is refused as a bad query naming the class of a1
    And s1 and a1 are still stored

  # spec: rp-service-api / A collection is deleted with its members on request / more members than a commit holds, all of them service-written (T6)
  Scenario: Too many members, all written by the service
    Given a service whose commits hold three roots
    And the shelf s1 of authors naming four authors, a class the service writes
    When Ada deletes s1 with cascade=members
    Then the answer is 413
    And no member was read
    And nothing is deleted

  # spec: rp-aggregate-store / A write guard's context checks what it is given (T7; stage 2, DEC-4)
  Scenario: A guard context built by hand is offered an absence guard
    Given a write guard context built outside any transaction
    When a guard relies on the absence of a holder through it
    Then a programming error says the context checks no absence guard
