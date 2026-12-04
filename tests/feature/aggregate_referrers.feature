# Provisionally signed off by the lead for the developer (owner away), 2026-11-28 (evidence/signoff.md).
# Task 1.8 copies these scenarios verbatim to tests/feature/aggregate_referrers.feature, with their steps.
# Each scenario names its requirement: rp-service-api / The router serves an aggregate's referrers.

Feature: What refers to an aggregate is read over the generic API
  A client learns what holds an aggregate before it tries to delete it, seeing only the holders it
  may read and how many it may not.

  Background:
    Given Ada has a library with the author "a1"
    And the books "b1", "b2" and "b3" are written by "a1"

  # spec scenario: a readable referrer
  Scenario: Each holder is named with what holds it and where to read it
    When Ada reads what refers to the author "a1"
    Then she gets the books "b1", "b2" and "b3", each holding it by "written_by"
    And each names where the book is read
    And the total is 3 and the hidden count is 0

  # spec scenario: a referrer stored with two types
  # (stored past the API, which writes one type: the step adds the second type to the stored shelf)
  Scenario: A holder stored with two types is listed once, as its most specific class
    Given the book "b1" is held by a shelf stored as a Shelf and a StudyShelf
    When Ada reads what refers to the book "b1"
    Then the shelf is listed once as a "StudyShelf" read at "study-shelves"
    And the total is 1 and the hidden count is 0

  # spec scenario: a hidden referrer
  Scenario: A holder the reader may not read is counted, never shown
    Given Bob may read the library but not the book "b2"
    When Bob reads what refers to the author "a1"
    Then he gets the books "b1" and "b3"
    And the hidden count is 1
    And the book "b2" is nowhere in the answer

  # spec scenario: pages keep their counts
  Scenario Outline: Every page tells the same counts
    Given Bob may read the library but not the book "b2"
    When Bob reads what refers to the author "a1" with a page of <limit> from <offset>
    Then he gets <books>
    And the total is 2 and the hidden count is 1

    Examples:
      | limit | offset | books             |
      | 1     | 0      | the book "b1"     |
      | 1     | 1      | the book "b3"     |
      | 1     | 5      | no book           |

  # spec scenario: no aggregate of the route's class
  Scenario Outline: Something that is no author has no author's holders
    When Ada reads what refers to the author "<id>"
    Then the answer is not found

    Examples:
      | id      |
      | nobody  |
      | b1      |

  # spec scenario: a filter is refused
  Scenario: The holders cannot be narrowed
    When Ada reads what refers to the author "a1" narrowed to the slot "written_by"
    Then the answer is a bad query

  # error matrix: a comment's link
  Scenario: A comment on the author does not hold it
    Given Ada comments on the author "a1"
    When Ada reads what refers to the author "a1"
    Then the total is 3 and the hidden count is 0
