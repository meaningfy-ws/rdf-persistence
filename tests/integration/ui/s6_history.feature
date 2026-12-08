Feature: The history and the export of a library
  As a librarian or an administrator
  I want to see how a book moved, find books by words and take the library away
  So that the work can be followed, searched and kept

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  Scenario: The history lists both moves, oldest first
    Given a book "Dune" assigned to the reviewer
    And the librarian moved the book to review with "please review"
    And the reviewer accepted the book with "fine"
    When the librarian opens the book
    Then the history lists "please review" and then "fine"
    And the page is accessible

  # spec: rp-react-layer / Lists page, filter and open through the service / a filtered second page
  Scenario: Books are found by a word of their label
    Given the books "Sunrise", "Dune" and "Emma"
    When the librarian filters the books with the label containing "un"
    Then the list holds "Sunrise" and "Dune" only
    And the page is accessible

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  Scenario: An administrator exports the library
    Given a book "Dune"
    When the administrator exports the library
    Then a download named after the library arrives and is not empty
