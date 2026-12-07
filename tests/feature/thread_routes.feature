Feature: The thread of an aggregate is served over REST
  As a team that builds on the library service
  I want to read and post the comments on a book through the service
  So that reviewers discuss a book with the routes every client already has

  # spec: rp-service-api / The router serves an aggregate's thread / a reviewer comments on a book
  Scenario: A reviewer comments on a book
    Given Ada's library holds the book b1
    And Pat is granted reviewer
    When Pat posts "Check the dates" to the comments of b1
    Then the answer is 201 and holds the comment "Check the dates"
    When Pat reads the comments of b1
    Then the page holds "Check the dates"

  # spec: rp-service-api / The router serves an aggregate's thread / a reader may not comment
  Scenario: A reader may not comment
    Given Ada's library holds the book b1
    And Rita is granted reader
    When Rita posts "Check the dates" to the comments of b1
    Then the answer is 403
    When Ada reads the comments of b1
    Then the page holds none

  # spec: rp-service-api / The router serves an aggregate's thread / an audience hides a comment from the thread
  Scenario Outline: An audience hides a comment from the thread
    Given Ada's library holds the book b1
    And Rita is granted reader
    And Pat is granted reviewer
    And Pat posts "Staff only" to the comments of b1 with audience librarian
    When <person> reads the comments of b1
    Then the page holds <seen>

    Examples:
      | person | seen         |
      | Rita   | none         |
      | Ada    | "Staff only" |
