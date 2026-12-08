Feature: A reviewer and a librarian discuss a book
  As a reviewer assigned to a book
  I want to comment on it and read the librarian's reply
  So that we settle the book's questions on the book itself

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  Scenario: A reviewer comments and the librarian replies
    Given a book "Dune" assigned to reviewer A
    When reviewer A comments "Is the genre right?"
    And the librarian replies "Yes, it is fiction." to "Is the genre right?"
    Then reviewer A sees "Is the genre right?" followed by "Yes, it is fiction."
    And the page is accessible
