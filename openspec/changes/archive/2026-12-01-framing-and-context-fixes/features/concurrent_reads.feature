Feature: Many requests at once never fail on the JSON-LD processor
  As a team whose web page reads one listing as many pages at once
  I want every one of those requests answered
  So that the page never shows nothing because two requests met inside the service

  Background:
    Given Ada's library holds 40 books
    And the service's JSON-LD processor remembers only two contexts at a time

  # spec: rp-service-api / parallel pages of a listing all answer
  Scenario Outline: Parallel pages of a listing all answer
    When Ada asks for 8 pages of 5 books at once as <representation>
    Then every page answers 200
    And the 8 pages together hold the 40 books once each

    Examples:
      | representation |
      | plain JSON     |
      | JSON-LD        |

  # spec: rp-service-api / parallel reads of one book all answer
  Scenario: Parallel reads of one book all answer the same book
    When Ada reads the same book 16 times at once as JSON-LD
    Then every read answers 200
    And every read describes the same book

  # spec: rp-service-api / parallel JSON-LD writes all succeed
  Scenario: Parallel creates written as JSON-LD all succeed
    When Ada creates 8 books at once, each written as JSON-LD
    Then every create answers 201
    And the library holds 48 books
