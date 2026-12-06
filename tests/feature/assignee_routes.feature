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
