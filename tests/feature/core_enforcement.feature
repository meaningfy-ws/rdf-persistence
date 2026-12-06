Feature: Access is checked below every surface
  # Derives from: EPIC enforcement-in-the-core (D-6, DD-31), rp-access, rp-aggregate-store, rp-service-api.
  # Nothing here goes through a route: code opens the kit's session for a caller and works in it.
  # Ada is the library's librarian; Rita is a reader; Mia may read and comment.

  Background:
    Given a library with the book "b1", made by Ada

  Scenario: a handler acting for a reader cannot create
    Given Rita is a reader of the library
    When a handler run for Rita adds a book
    Then the commit is refused as forbidden
    And the library holds only the book "b1"

  Scenario: a listing through a checked session
    Given the books "b2" and "b3"
    And Ada may not read the book "b1"
    When a session opened for Ada lists the books, one per page
    Then the pages hold "b2" and "b3" only
    And the total is 2

  Scenario: a cascade under a Prohibition
    Given a comment "c1" on the book "b1"
    And Ada may not delete the comment "c1"
    When a session opened for Ada removes the book "b1"
    Then the commit is refused as forbidden
    And the book "b1" and the comment "c1" remain

  Scenario: a reviewer still comments
    Given Mia may read and comment in the library
    When Mia comments on the book "b1" through a session opened for her
    Then the comment is stored
    And a change of the book through the same session is refused as forbidden

  Scenario: system reach
    Given Ada may not read the book "b1"
    When a session opened with no caller reads the book "b1"
    Then the book is read
    And the session's trace names its reach "system"

  Scenario: a hidden book through a caller's session
    Given two books written by "Frank Herbert", "w1" and "w2"
    And Ada may not read the book "w1"
    When a session opened for Ada finds the books written by "Frank Herbert"
    Then only the book "w2" is found

  Scenario: a surface without a route
    Given Rita is a reader of the library
    When code with no route opens a session for Rita and adds a book
    Then the commit is refused as forbidden
    And the library holds only the book "b1"

  # The access scenarios of the REST feature files (tenant_creation, collection_members,
  # catalogue_listing and the unit tests of the router) run unchanged; these three answers are
  # the ones the requirement names.
  Scenario: the REST answers do not change
    Given Rita is a reader of the library
    When Rita adds a book through the REST route
    And an outsider reads the library through the REST route
    And Ada deletes the book "b1" through the REST route
    Then the answers are 403, 404 and 204
