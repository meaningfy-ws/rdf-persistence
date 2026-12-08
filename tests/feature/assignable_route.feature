Feature: A screen lists the principals a tenant may assign
  As a client of the service
  I want to list the people granted on a tenant, with their names
  So that I can offer them where work is assigned, without a route of my own

  Scenario: A screen lists who it may assign
    Given a tenant where Ada is a librarian and Rita a reader, and the identity names Ada
    When Rita gets the assignable principals
    Then the answer is 200
    And the principals are Ada with the name "Ada Lovelace" and the role librarian, then Rita with no name and the role reader
    And no principal carries an email

  Scenario: A kit without an identity
    Given a tenant where Ada is a librarian and Rita a reader, and the kit has no identity
    When Rita gets the assignable principals
    Then the answer is 200
    And no principal carries a name

  Scenario: The identity provider is down
    Given a tenant where Ada is a librarian and Rita a reader, and the identity is down
    When Rita gets the assignable principals
    Then the answer is 200
    And no principal carries a name
    And the principals are Ada, then Rita

  Scenario: A prohibited reader is not listed
    Given a tenant where Ada is a librarian and Rita a reader, and the identity names Ada
    And read is prohibited to Rita
    When Ada gets the assignable principals
    Then the principals are Ada

  Scenario: The list is sorted and paged, and a page costs one call of the port
    Given a tenant where Ada is a librarian and Rita and Mia readers, and the identity names all three
    When Ada gets the assignable principals with the query limit=1&offset=1
    Then the answer is 200
    And the page holds Mia of 3, with limit 1 and offset 1
    And the identity was asked once, for Mia alone

  Scenario: An outsider may not list them
    Given a tenant where Ada is a librarian and Rita a reader, and the identity names Ada
    When Omar gets the assignable principals
    Then the answer is 403 or 404

  Scenario Outline: A bad or extra query key is 400
    Given a tenant where Ada is a librarian and Rita a reader, and the identity names Ada
    When Ada gets the assignable principals with the query <query>
    Then the answer is 400

    Examples:
      | query    |
      | limit=0  |
      | colour=1 |
      | sort=id  |

  Scenario Outline: A service that declines the family or has no assignable workflow has no route
    Given a service <service>
    When Ada gets the assignable principals
    Then no route answers and the OpenAPI document holds no rp-assignable operation

    Examples:
      | service                                         |
      | that declines the assignees family              |
      | whose workflow is not assignable                |
