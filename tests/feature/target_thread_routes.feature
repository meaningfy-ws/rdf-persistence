Feature: A thread is read and posted by its target's IRI
  As a client that holds only the IRI of an aggregate
  I want to read and post its thread without knowing its class or path
  So that a discussion panel needs no route of its own

  # spec: rp-discussion / A thread is read and posted by its target's IRI / the same thread by IRI
  Scenario: The same thread by IRI
    Given Ada's library holds the book b1
    And Pat is granted reviewer
    And Pat posts "First" to the comments of b1
    And Pat posts "Second" to the comments of b1
    When Pat reads the thread of b1 by its IRI
    Then the answer equals the thread of b1 on its own path for Pat
    When Pat reads the thread of b1 by its IRI with limit 1 and offset 1
    Then the answer equals the thread of b1 on its own path for Pat with limit 1 and offset 1

  # spec: rp-service-api / The router serves a thread by its target's IRI / post by IRI, read on the path
  Scenario: A post by IRI is in the thread of the path
    Given Ada's library holds the book b1
    And Pat is granted reviewer
    When Pat posts "Check the dates" to the thread of b1 by its IRI
    Then the answer is 201 with the location of the comments of b1
    And the thread of b1 on its own path holds "Check the dates"

  # spec: rp-service-api / The router serves a thread by its target's IRI / no annotate, no body read
  Scenario Outline: A post is refused before its body is read
    Given Ada's library holds the book b1
    And Rita is granted reader
    And Pat is granted reviewer
    When <person> posts a body over the limit to the thread of b1 by its IRI
    Then the answer is <status>

    Examples:
      | person | status |
      | Rita   | 403    |
      | Pat    | 413    |

  # spec: rp-discussion / A thread is read and posted by its target's IRI / an unknown IRI and a hidden one answer alike
  Scenario: Four causes of not found answer alike
    Given Ada's library holds the book b1
    And Rita is granted reader
    When the thread is read by each of: Rita with an IRI of another tenant, Rita with the tenant itself, Rita with a book that is not stored, Omar who sees nothing with the book b1
    Then every answer is 404 with one body

  # spec: rp-service-api / The router serves a thread by its target's IRI / a target outside the tenant
  Scenario Outline: A target that is missing or repeated is a bad query
    Given Ada's library holds the book b1
    When Ada reads the thread by the query <query>
    Then the answer is 400

    Examples:
      | query                  |
      | none                   |
      | the b1 IRI twice       |

  # E18, E19 and E20 of the error matrix
  Scenario: A caller who may not read the target is refused as on its own path
    Given Ada's library holds the book b1
    And Rita is granted reader
    And read of b1 is prohibited to Rita
    When Rita reads the thread of b1 by its IRI
    Then the answer is 403
    And the answer equals the thread of b1 on its own path for Rita

  Scenario: The body errors are those of the member route
    Given Ada's library holds the book b1
    And Pat is granted reviewer
    When Pat posts a body that is not JSON to the thread of b1 by its IRI
    Then the answer is 415
    When Pat posts the body {} to the thread of b1 by its IRI
    Then the answer is 422

  # D-6: the family is declined as a whole
  Scenario: Declining the comments family declines both routes
    Given a service that declines comments
    And Ada's library holds the book b1
    When Ada reads the thread of b1 by its IRI
    Then the answer is 404

  # E21
  Scenario: A consumer route on the new path stops start-up
    Given a service that adds its own route on rp-comments
    Then start-up refuses it with the hint to decline comments
