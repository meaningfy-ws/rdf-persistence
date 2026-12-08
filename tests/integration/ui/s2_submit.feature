Feature: Submit with a file
  As a librarian
  I want to upload a scan of a book and to be told when a form cannot be saved
  So that the library holds the file and nobody overwrites a change unknowingly

  # spec: rp-react-layer / The layer is proved story by story on a real app / a librarian puts a book through review
  Scenario: A scan of a new book is uploaded
    When the librarian creates the book "Dune" and uploads "scan.pdf" of 256 bytes as a scan of it
    Then the detail of the scan names the book and offers its content
    And the page is accessible

  # spec: rp-react-layer / Forms keep the service's rules / a required value is missing
  Scenario: A book with no label is refused
    When the librarian creates a book with no label
    Then the form says "Label is required" and the librarian stays on it
    And the page is accessible

  # spec: rp-react-layer / Forms keep the service's rules / Outline of the answers a save may get
  Scenario: Two pages edit one book
    Given a book "Dune"
    When two pages open the edit form of "Dune" and each saves a genre in turn
    Then the second page shows "This was changed since you opened it."
    And the page is accessible
