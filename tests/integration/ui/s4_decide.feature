Feature: An assigned reviewer decides on a book
  As a librarian
  I want to assign a reviewer and send the book to review
  So that only the assigned reviewer can accept it or send it back

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  Scenario: The librarian assigns a reviewer and moves the book to review
    Given a book "Dune"
    When the librarian assigns reviewer A on the Assignees page
    And the librarian moves the book to in_review
    Then the detail shows in_review
    And the page is accessible

  # spec: rp-react-layer / Screens show only what the caller may do / an assigned and an unassigned reviewer
  Scenario: Only the assigned reviewer has a move
    Given a book "Dune" assigned to reviewer A and in review
    When reviewer A opens the book
    And reviewer B opens the book
    Then reviewer A has the moves "Move to accepted" and "Move to draft"
    And reviewer B has no move
    And the page is accessible

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  Scenario: The assigned reviewer accepts the book
    Given a book "Dune" assigned to reviewer A and in review
    When reviewer A opens the book
    And reviewer A moves the book to accepted
    Then the detail shows accepted and no move
    And the page is accessible
