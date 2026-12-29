@manual
Feature: A client works with documents over GraphQL alone, checked by hand
  Run by the lead at the acceptance (task 5.5) on the test library model (tests/fixtures/library)
  and recorded in evidence/acceptance.md. The other scenarios of this change are automated, under
  the scenario titles of specs/rp-graphql-surface/spec.md.
  Derives from: EPIC graphql-rest-coverage, demo; design.md D-5, D-8, D-13.

  @M1
  Scenario: the demo of the EPIC
    Given the library service with GraphQL, its writes and its deletes switched on
    And one GraphQL client, and no call to the HTTP API
    When an editor opens a book and reads which actions are allowed
    And reads who changed it and what refers to it
    And a reviewer writes a comment for reviewers only
    And the editor takes the book, then hands it to someone from the list of assignable people
    And the editor finds the book again through search and reads its title in the same request
    And a librarian deletes a shelf with its members
    Then each step answers without an error
    And an author who reads the book's comments does not see the reviewer's comment
    And the shelf and its members are gone

  @M2
  Scenario: an aggregate read as RDF
    Given the how-to page's section on the JSON-LD context and nothing else
    When a developer who has not seen this change reads a book over GraphQL and gives it to a JSON-LD processor with the published context
    Then the processor gives the book's triples, with the predicates of the model
