Feature: A librarian puts a book through review
  As a librarian of a new library
  I want to create a book, scan it, have it reviewed and see the decision on my open page
  So that one story, told through the screens only, proves the layer from the first form to the history

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  @slow
  Scenario: A librarian puts a book through review
    Given a library with a librarian and a reviewer who may comment
    When the librarian creates the book "Dune" through the generic form
    And the librarian uploads "scan.pdf" of 256 bytes as a scan of it
    And the librarian assigns the reviewer and sends the book to review with "please review"
    And the reviewer comments "Is the genre right?" and accepts the book with "fine"
    Then the librarian's open page shows the book accepted without a reload
    And the history lists "please review" and then "fine"
    And every page visited is accessible
