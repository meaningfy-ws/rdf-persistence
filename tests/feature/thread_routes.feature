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

  # spec: rp-discussion / a thread page names its authors and the roles / the worked example
  Scenario: A page names its authors, the roles a comment may address and the caller's roles
    Given Ada's library holds the book b1
    And Pat is granted librarian
    And the identity names Pat
    And Pat posts "First" to the comments of b1
    And Ada posts "Second" to the comments of b1
    And Pat posts "Third" to the comments of b1
    When Pat reads the comments of b1
    Then the page lists the authors Pat
    And the page offers the roles librarian, reader, reviewer
    And the caller holds librarian
    And the identity was asked once

  # spec: rp-discussion / a thread page names its authors and the roles / the authors of the page only
  Scenario: A page names only the authors of its own comments
    Given Ada's library holds the book b1
    And Pat is granted reviewer
    And the identity names Pat and Ada
    And Pat posts "First" to the comments of b1
    And Ada posts "Second" to the comments of b1
    When Ada reads the comments of b1 with limit 1 and offset 1
    Then the page lists the authors Ada
    And the identity was asked once

  # spec: rp-discussion / a thread page names its authors and the roles / a caller with no role
  Scenario: A caller with no role has no caller roles
    Given Ada's library holds the book b1
    And Rita may read directly
    When Rita reads the comments of b1
    Then the page lists the authors none
    And the caller holds none

  # E14 and E15 of the error matrix
  Scenario Outline: A page is served without names when the identity cannot give them
    Given Ada's library holds the book b1
    And Pat is granted reviewer
    And <identity>
    And Pat posts "First" to the comments of b1
    When Pat reads the comments of b1
    Then the page lists the authors none
    And the page holds "First"

    Examples:
      | identity                 |
      | the identity is down     |
      | the identity is not wired |
      | the identity names nobody |
