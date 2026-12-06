Feature: A service agent acts with at most its user's rights
  # Derives from: EPIC enforcement-in-the-core (D-3, DEC-7), rp-access.
  # The agent "bot" acts through a token whose act claim names it; Ada is the library's librarian
  # and Rita a reader. Each scenario runs through a REST route and through the kit's caller session.

  Background:
    Given a library with the book "b1", made by Ada

  Scenario Outline: an agent limited to reading
    Given the policy lists the agent "bot" with the actions "read"
    When the agent "bot", acting for Ada, reads the book "b1" through <surface>
    And the agent "bot", acting for Ada, replaces the book "b1" through <surface>
    Then the read succeeds
    And the replace is refused as forbidden

    Examples:
      | surface   |
      | REST      |
      | a session |

  # The positive case of the rule: inside both limits, the agent acts.
  Scenario Outline: an agent within its ceiling and its user's rights
    Given the policy lists the agent "bot" with the actions "read, modify"
    When the agent "bot", acting for Ada, replaces the book "b1" through <surface>
    Then the replace succeeds

    Examples:
      | surface   |
      | REST      |
      | a session |

  Scenario Outline: an agent the policy does not name
    When the agent "bot", acting for Ada, reads the book "b1" through <surface>
    Then the read is refused as forbidden

    Examples:
      | surface   |
      | REST      |
      | a session |

  Scenario Outline: never more than the user
    Given the policy lists the agent "bot" with the actions "read, modify"
    When the agent "bot", acting for Rita, replaces the book "b1" through <surface>
    Then the replace is refused as forbidden

    Examples:
      | surface   |
      | REST      |
      | a session |
