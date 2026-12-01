# Proposed by the planner; signed off by the owner on 2026-12-01, as recommended.
# Task 1.4 copied these scenarios verbatim from openspec/changes/generic-api-client-types/features/, with their steps.
# Requirement: rp-service-api / The router serves an aggregate's referrers.

Feature: The referrers of an aggregate are named by their labels on request
  A client that shows a person what points at an aggregate asks for the referrers once and gets
  each readable referrer's label with it, without reading each referrer.

  Background:
    Given Ada has a library with the author "a1"
    And the books "Dune" and "Emma" are written by "a1"

  # spec scenario: referrers named by their labels
  Scenario: Each referrer comes with its label
    When Ada reads the referrers of "a1" with their labels
    Then she gets the books "Dune" and "Emma", each with its label
    And the store was asked one query more than for the same read without labels

  # spec scenario: labels without the option
  Scenario: Without the option nothing changes
    When Ada reads the referrers of "a1"
    Then she gets the books "Dune" and "Emma"
    And no referrer carries a label

  # spec scenario: a referrer with no label
  Scenario: A comment that names the author has no label
    Given Ada posts a comment on "Dune" that references "a1"
    When Ada reads the referrers of "a1" with their labels
    Then the comment is listed without a label
    And the books keep their labels

  # spec scenario: a hidden referrer is never labelled
  Scenario: A referrer the reader may not read is counted, never named
    Given Bob may read the library but not the book "Emma"
    When Bob reads the referrers of "a1" with their labels
    Then he gets the book "Dune" with its label
    And the hidden count is 1
    And "Emma" is nowhere in the answer

  Scenario Outline: Only the page is labelled, and every page keeps its counts
    Given the book "Solaris" is written by "a1"
    When Ada reads the referrers of "a1" with their labels, a page of <limit> from <offset>
    Then she gets <books>
    And the total is 3 and the hidden count is 0

    Examples:
      | limit | offset | books                        |
      | 2     | 0      | the first two, with labels   |
      | 2     | 2      | the third, with its label    |
      | 2     | 9      | no book, and no label is read |

  # spec scenario: a bad option
  Scenario Outline: An option the route does not take is refused
    When Ada reads the referrers of "a1" with the query "<query>"
    Then the answer is 400 bad-query

    Examples:
      | query                  |
      | with=class             |
      | with=label&with=label  |
      | with=                  |
