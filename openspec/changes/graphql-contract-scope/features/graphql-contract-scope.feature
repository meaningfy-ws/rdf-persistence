@manual
Feature: A reader learns how far the GraphQL contract reaches

  Scenario: from the earlier decision to the new one
    Given the built documentation site
    When a reader opens ADR-020
    Then its status paragraph links to ADR-021
    And its Decision section and its consequence table read as before

  Scenario: no sentence claims what is not built
    Given the built documentation site
    When a reader reads ADR-021, the status paragraph of ADR-020, the two lines of the decisions page and the question "What does GraphQL leave to REST?"
    Then every sentence this change adds that says what GraphQL offers has the contract as its subject
    And none says that GraphQL, the endpoint, the service or the context already gives history, comments, assignments, search or RDF

  Scenario: the same nine things
    Given the built documentation site
    When a reader counts what stays on REST alone in ADR-021 and in the question "What does GraphQL leave to REST?"
    Then each names nine things
    And each of them is one of the nine of "graphql-rest-coverage" DEC-4

  Scenario: the owner's reading is recorded
    Given the owner has read ADR-021, ADR-020, the decisions page and the architecture page
    When the owner applies the prepared patch and records the reading
    Then "make check-records" passes with the rows ADR-0021 and DR-9 planned
