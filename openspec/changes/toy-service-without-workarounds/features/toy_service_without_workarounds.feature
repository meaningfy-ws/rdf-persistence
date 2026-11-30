Feature: A toy service with no workarounds
  A service built from the toolkit moves its aggregates along their workflow over HTTP, and a
  client in another process signs tokens the toy server accepts, so the toy-service tutorial needs
  no route and no token printing of its own.
  (EPIC toy-service-without-workarounds, issues #552 and #553; DEC-1 to DEC-10.)

  Background:
    Given the toy library served over the testkit's fakes with the review workflow
    And its token signer built from a key file in a fresh folder

  Scenario: the tutorial's review story over the generic route
    Given Ada created a library and added the book "Dune"
    When Ada moves the book to "in_review" with the book's ETag
    And Ada grants Rita the reviewer role on the library
    Then Rita reads the book in "in_review" and her edit of it answers 403
    And Ada's move of the book to "accepted" answers 403
    And Rita's move of the book to "accepted" answers 200
    And the book reads as "accepted"
    And the book's history lists the moves to "in_review" by Ada and to "accepted" by Rita, in that order

  Scenario: a move back needs its comment
    Given a book in "in_review" and Rita a reviewer of the library
    When Rita moves it to "draft" without a comment
    Then the answer is 422 and the book stays in "in_review"
    When Rita moves it to "draft" with the comment "chapter 3 is missing"
    Then the answer is 200 and the book's thread holds the comment

  Scenario: a stale ETag
    Given a book Ada moved to "in_review" after Rita read it
    When Rita moves it to "accepted" with the ETag she read
    Then the answer is 409 and the book stays in "in_review"

  Scenario: a client signs with the shared key file
    Given a second signer built from the same key file
    When it issues a token for Ada
    Then the service accepts the token and lists Ada's libraries

  Scenario: a signer from another key is refused
    Given a signer built from another key file
    When it issues a token for Ada
    Then the service answers 401

  @manual
  Scenario: the tutorial runs as written
    Given the toy model generated from the repository's library fixture
    When a reader follows steps 5 to 7 of the tutorial: app.py, try_it.py, the live server and token.py
    Then try_it.py prints the output the tutorial shows
    And curl with the token from token.py creates a library on the live server
    And after a restart of the server the same token is still accepted
