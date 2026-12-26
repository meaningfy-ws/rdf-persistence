@manual
Feature: A client developer works from the GraphQL contract, checked by hand
  Run by the lead at the acceptance (task 4.4) on the tutorial's service (examples/toy-library/app.py) and recorded in
  evidence/acceptance.md. The other scenarios of this change are automated, under the scenario
  titles of specs/rp-graphql-surface/spec.md.
  Derives from: EPIC graphql-read-write, demo; design.md D-16, D-17.

  @M1
  Scenario: the demo of the EPIC
    Given the tutorial's service with GraphQL, its writes and its deletes switched on
    And a second terminal that follows the tenant's changes over GraphQL
    When the developer creates a book and reads it back with a typed condition
    And updates only its title
    And sends the same update again with the old version
    And deletes the book
    Then after the update everything but the title is as it was
    And the second update is refused with a conflict
    And the second terminal has shown the create, one replace and the delete

  @M2
  Scenario: a typed client from the printed schema
    Given the how-to page "Generate a typed GraphQL client" and nothing else
    When a developer who has not seen this change follows it on the tutorial's service
    Then the schema is printed, the client is generated and it compiles without an error
    And a query with a misspelt field does not compile
