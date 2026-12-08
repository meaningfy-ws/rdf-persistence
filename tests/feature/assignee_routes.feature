Feature: A librarian assigns a book over REST
  As a client of the service
  I want to put the assignees of a book and read the changes made to them
  So that no application route is needed for the work the toolkit already does

  # spec: rp-service-api / The router serves the assignees of an aggregate under an assignable workflow / a librarian assigns a reviewer
  Scenario: A librarian assigns a reviewer
    Given a book b1 under an assignable workflow
    When the librarian puts Rita as the assignee of b1 with b1's ETag
    Then the answer is 200 with a new ETag
    And b1's assignments list one assignment naming Rita

  # spec: rp-service-api / The router serves the assignees of an aggregate under an assignable workflow / a stale version is refused
  Scenario: A stale version is refused
    Given a book b1 under an assignable workflow
    And b1 was changed since the caller read it
    When the librarian puts Rita as the assignee of b1 with b1's old ETag
    Then the answer is 409
    And b1's assignments list nothing

  Scenario: A reader takes a book in review in one request
    Given a book b1 in review assigned to Ada
    When Rita takes b1 sending no If-Match
    Then the answer is 200 with a new ETag
    And b1's assignees are Ada and Rita

  Scenario: Taking twice keeps the version
    Given a book b1 in review assigned to Ada
    And Rita took b1
    When Rita takes b1 sending no If-Match
    Then the answer is 200 with the ETag b1 had
    And the answer is the document and ETag of a PUT of the same set
    And b1's assignments name Rita once

  Scenario: Dropping removes the caller only
    Given a book b1 in review assigned to Ada
    And Rita took b1
    When Rita drops b1 sending no If-Match
    Then the answer is 200 with a new ETag
    And b1's assignees are Ada

  Scenario: Dropping when not assigned keeps the version
    Given a book b1 in review assigned to Ada
    When Rita drops b1 sending no If-Match
    Then the answer is 200 with the ETag b1 had
    And b1's assignees are Ada

  Scenario: An If-Match is ignored
    Given a book b1 in review assigned to Ada
    When Rita takes b1 sending a stale If-Match
    Then the answer is 200 with a new ETag
    And b1's assignees are Ada and Rita

  Scenario: A reader with no role on a leaving edge is refused
    Given a book b1 assigned to Ada
    When Rita takes b1 sending no If-Match
    Then the answer is 403
    And b1's assignees are Ada

  Scenario: A caller who sees the book but may not read it is refused
    Given a book b1 in review assigned to Ada
    And Mia holds only the annotator role
    When Mia takes b1 sending no If-Match
    Then the answer is 403
    And b1's assignees are Ada

  Scenario Outline: A caller who sees nothing, or a book that is not stored, is 404
    Given a book b1 in review assigned to Ada
    When <who> takes <book> sending no If-Match
    Then the answer is 404
    And b1's assignees are Ada

    Examples:
      | who  | book              |
      | Omar | b1                |
      | Rita | a book not stored |

  Scenario: A prohibited modify refuses a drop before the no-op
    Given a book b1 in review assigned to Ada
    And Rita took b1
    And modify is prohibited to Rita
    When Rita drops b1 sending no If-Match
    Then the answer is 403
    And b1's assignees are Ada and Rita

  Scenario: An Accept that names no representation is 406 before any write
    Given a book b1 in review assigned to Ada
    When Rita takes b1 asking for a representation that does not exist
    Then the answer is 406
    And b1's assignees are Ada

  Scenario: Declining the assignees family declines taking and dropping
    Given a book b1 in review under a service that declines the assignees family
    When Rita takes b1 sending no If-Match
    Then no route answers and the OpenAPI document holds no assignees/self operation

  Scenario: A workflow that is not assignable has no take route
    Given a book b1 in review under a workflow that is not assignable
    When Rita takes b1 sending no If-Match
    Then no route answers and the OpenAPI document holds no assignees/self operation
