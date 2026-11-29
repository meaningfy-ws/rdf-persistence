# Provisionally signed off by the lead for the developer (owner away), 2026-11-28 (evidence/signoff.md).
# Tasks 1.5 and 1.6 copy these scenarios into tests/feature/assignees.feature, with their steps.
# The other new spec scenarios are proven by unit tests (design.md#tests).

Feature: Assignees are released however the grants change, and a queue shows only what one may read
  As a team that builds on the library service
  I want an assignee to leave the work it can no longer read, whichever way its access went
  So that nobody is named on work they cannot open, and nobody sees work through a queue

  # spec: rp-workflow / A person's queue is one listing / someone's work the caller may partly read
  Scenario: A queue lists only the books the caller may read
    Given Ada's library holds the books b1 and b2
    And Pia and Pol may read the library
    And Ada assigns b1 to Pol
    And Ada assigns b2 to Pol
    And Pia may not read b1
    When Pia lists the books assigned to Pol
    Then the listing holds b2
    And its total is 1

  # spec: rp-workflow / Losing read access releases an assignment / a member removed by the application's own code
  Scenario Outline: The application's own code removes a member
    Given Ada's library holds the books b1
    And Pia and Pol may read the library
    And Ada assigns b1 to Pia and Pol
    When the application replaces the grants without <leaver>'s reading of the library
    Then b1 is assigned to <stays>
    And its last assignment, by Ada, released <leaver>

    Examples:
      | leaver | stays |
      | Pia    | Pol   |
      | Pol    | Pia   |
