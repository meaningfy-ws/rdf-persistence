Feature: A role may hold only for the aggregate's assignees
  # Derives from: EPIC enforcement-in-the-core (D-9, DD-6), rp-access.
  # Pia and Pol are readers and reviewers of the library; only Pia is assigned to the book "b1".
  # The role "reviewer" holds for assignees only; the workflow edge to "in_review" names it.

  Background:
    Given a library whose workflow edge to "in_review" names the assignee-only role "reviewer"
    And Pia and Pol are readers and reviewers of the library
    And the book "b1" is assigned to Pia

  Scenario: only the assignee approves through the REST route
    When Pol, then Pia, move the book "b1" to "in_review" through the REST route
    Then the answers are 403 and 200

  Scenario: only the assignee approves through a caller's session
    When a session opened for Pia, then one for Pol, changes the book "b1"
    Then the change by Pia is stored and the change by Pol is refused as forbidden

  Scenario: roles held name the condition
    When Pia and Pol read the book "b1" through the REST route
    Then Pia's Held-Roles name "reviewer" and Pol's do not
    And Pia's Allowed-Actions name "modify" and Pol's do not
