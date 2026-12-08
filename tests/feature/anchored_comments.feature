Feature: A comment may be anchored to part of the book it is about
  As a reviewer
  I want to point a comment at a passage of a book's text
  So that the author knows what I mean, even after the text changes

  # Derives from: EPIC model-extension (D-2, DEC-3), rp-discussion.
  # Ada's library holds two books; the first one's description reads "A tale of two shelves. Later, a third."

  Background:
    Given Ada's library holds the books "b1" and "b2"
    And Ada is also a reviewer of the library
    And the description of "b1" reads "A tale of two shelves. Later, a third."

  # spec: rp-discussion / A comment may be anchored to part of its target / a quote in a description
  Scenario: A quote in a description
    When Ada comments on "b1", anchored to its description with the quote "a third"
    Then the comment is stored
    And the thread of "b1" shows the comment with its anchor
    And the target of the comment is "b1"

  # spec: rp-discussion / A comment may be anchored to part of its target / the text changes after the comment
  Scenario: The text changes after the comment
    Given Ada commented on "b1", anchored to its description with the quote "a third"
    When the description of "b1" is replaced by "Nothing is left."
    Then the thread of "b1" shows the comment with its anchor

  # spec: rp-discussion / A comment may be anchored to part of its target / an anchor the toolkit refuses
  Scenario Outline: An anchor the toolkit refuses
    When Ada comments on "b1" with <anchor>
    Then the comment is refused as an invalid body naming <reason>
    And no anchored comment is stored on "b1"

    Examples:
      | anchor                                  | reason                |
      | a source that is another book           | the source            |
      | a selector without an anchored property | the anchored property |
      | a position from 5 to 2                  | start after end       |
      | a quote of spaces only                  | the quoted text       |
      | an anchor on a reply                    | the reply             |

  # spec: rp-discussion / A comment may be committed with the aggregate it comments on / a new aggregate and its comment in one commit
  Scenario: A new book and its comment in one commit
    When Ada adds the book "b9" and, in the same commit, comments on it
    Then the book "b9" is stored
    And the thread of "b9" shows the comment

  # spec: rp-discussion / A comment may be committed with the aggregate it comments on / the commit fails
  Scenario: The commit fails
    When Ada adds the book "b9" and comments on it in a commit that is refused
    Then the book "b9" is not stored
    And the thread of "b9" is empty

  # spec: rp-discussion / A comment may be committed with the aggregate it comments on / a caller who may not create
  Scenario: A caller who may not create
    Given Rita may annotate and read the library but not change it
    When Rita comments on "b1" within her own commit
    Then the commit is refused as forbidden
    And the thread of "b1" is empty
