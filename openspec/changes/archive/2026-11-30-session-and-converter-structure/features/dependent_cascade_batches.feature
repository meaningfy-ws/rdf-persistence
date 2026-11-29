# Traces: rp-aggregate-store "Deleting a whole deletes its dependent parts" (batch scenarios);
# design.md#test-design S3, S4. Delivered as two more scenarios of tests/feature/dependent_aggregates.feature.
Feature: Deleting audits through a change committed in batches
  A change too large for one commit can be committed in batches. Each batch stands alone: a batch
  that fails says how many went before it, and the batches before it stay.

  Scenario: A later batch whose deletion grows too large stops there
    Given a change may hold at most 2 aggregates
    And audits "A1" and "A2" have no results
    And audit "A3" has results "R1" and "R2"
    When one change deletes "A1", "A2" and "A3" and is committed in batches
    Then the commit is refused as too large, giving the limit 2
    And the refusal says 1 of 2 batches was committed before it
    And "A1" and "A2" are deleted
    And "A3", "R1" and "R2" remain

  Scenario: A result written in a batch after its audit's batch is refused
    Given a change may hold at most 1 aggregate
    And audit "A1" exists
    When one change deletes "A1", then adds result "R3" of "A1", and is committed in batches
    Then the commit is refused because "A1" is not found
    And the refusal says 1 of 2 batches was committed before it
    And "A1" is deleted
    And "R3" is not stored
