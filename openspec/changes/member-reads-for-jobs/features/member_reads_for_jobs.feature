# Proposed by the planner, 2026-11-29; the developer signs these scenarios off (owner away).
# Task 1.4 copies them into tests/feature/member_reads_for_jobs.feature, with their steps.
# The other new spec scenarios are proven by unit tests (design.md#tests).

Feature: A background job reads collections as the member it acts for
  As a team whose service runs work in the background for its members
  I want a job to read a collection's members with the member's own access
  So that the job and the routes always agree on what the member may see

  Background:
    Given Ada's library holds the books b1, b2 and b3
    And Pia may read the library

  # spec: rp-service-api / Trusted code acts as a principal without a token / a job reads the members of a collection as a member
  Scenario: A job reads the members of a shelf, named and by rule, as Pia
    Given the shelf s1 names b1 and its rule selects b2 and b3
    And Pia may not read b1 or b3
    When a job acting as Pia reads the members of s1
    Then it gets b2
    And the hidden count is 1

  # spec: rp-service-api / Trusted code acts as a principal without a token / a job lists the collections of an aggregate
  Scenario: A job lists the shelves that hold a book
    Given the shelves s1 and s2 both name b2
    When a job acting as Pia reads the shelves of b2
    Then it gets s1 and s2
    And the hidden count is 0

  # spec: rp-service-api / Trusted code acts as a principal without a token / a principal who lost the tenant
  Scenario: A job for a member who has left reads nothing
    Given a job was queued for Pia
    And Ada then removes Pia from the library
    When the job asks to read the library as Pia
    Then it is refused as not found

  # spec: rp-testkit / A test prohibits one aggregate for one principal / one of two collections hidden
  Scenario: One of two shelves is hidden from Pia
    Given the shelves s1 and s2 both name b2
    And a test prohibits Pia from reading s2
    When Pia's collaboration reads the shelves of b2
    Then it gets s1
    And the hidden count is 1

  # spec: rp-testkit / A test prohibits one aggregate for one principal / the members of the hidden collection
  Scenario: The members of the hidden shelf are refused
    Given the shelves s1 and s2 both name b2
    And a test prohibits Pia from reading s2
    When Pia's collaboration reads the members of s2
    Then it is refused as forbidden
