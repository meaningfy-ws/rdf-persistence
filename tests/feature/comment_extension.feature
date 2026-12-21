Feature: A comment may carry the values the library's own schema adds to it
  As a reviewer
  I want to give my comment a severity
  So that the author sees how serious each remark is

  # Derives from: EPIC model-extension (D-9), rp-discussion.
  # Ada's library holds the book "b1". Its schema extends the comment with an optional severity.
  # Pat is a reviewer of the library.

  Background:
    Given Ada's library holds the book "b1"
    And Pat is a reviewer of the library

  # spec: rp-discussion / A declared extension of the comment adds the consumer's slots / a severity on a comment
  Scenario: A severity on a comment
    Given Pat commented on "b1" without a severity
    When Pat comments on "b1" with the severity "major"
    Then the comment is stored with the severity "major"
    And the thread of "b1" shows the severity "major" on that comment
    And the thread of "b1" shows no severity on the other comment

  # spec: rp-discussion / A declared extension of the comment adds the consumer's slots / a toolkit field sent as an extension value
  Scenario: A toolkit field sent as an extension value
    When Pat comments on "b1" with an extension value for the comment's text
    Then the comment is refused as an invalid body naming "body_value"
    And the thread of "b1" is empty
