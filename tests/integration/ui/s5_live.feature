Feature: A change by someone else shows on an open page
  As a librarian who keeps a book open
  I want the page to follow the reviewer's decision
  So that I never act on a book that has already moved

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  Scenario: The reviewer accepts a book the librarian has open
    Given a book "Dune" assigned to the reviewer
    And the librarian has the book open
    And the librarian moves the book to review with "please review"
    And the reviewer has the book open
    When the reviewer accepts the book with "fine"
    Then the librarian's page shows the book accepted without a reload
    And the page is accessible
