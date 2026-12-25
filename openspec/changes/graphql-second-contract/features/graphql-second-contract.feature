@manual
Feature: A reader learns that GraphQL is a full API beside REST

  Scenario: from the building blocks to the decision
    Given the built documentation site
    When a reader opens the architecture page and finds the GraphQL building block
    Then one click opens ADR-020
    And another link in the same row opens what the endpoint serves today

  Scenario: from the earlier decision to the new one
    Given the built documentation site
    When a reader opens ADR-006
    Then its status paragraph links to ADR-020
    And its Decision section reads as before

  Scenario: no sentence claims what is not built
    Given the built documentation site
    When a reader reads ADR-020, the GraphQL building block and the ADR-020 line of the decisions page
    Then every sentence on writes, subscriptions or a published schema has the contract as its subject
    And none says that GraphQL or the endpoint already does them

  Scenario: the owner's reading is recorded
    Given the owner has read the architecture page
    When the owner applies the prepared patch and records the reading
    Then "make check-records" passes with the rows ADR-0020 and DR-9 planned
