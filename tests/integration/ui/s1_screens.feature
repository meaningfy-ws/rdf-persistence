Feature: One model gives the library its screens
  As a librarian of a new library
  I want lists, forms and details of every class the app registers
  So that I work on the library without a page written for each class

  # spec: rp-react-layer / The layer reads the model from the service / the toy's book
  Scenario: The navigation lists the registered classes
    When the librarian opens the app
    Then the navigation lists the registered classes
    And the page is accessible

  # spec: rp-react-layer / The layer reads the model from the service / the toy's book
  Scenario: Each registered class has a list
    When the librarian opens each class from the navigation
    Then each list shows its heading and "Nothing here yet."
    And the page is accessible

  # spec: rp-react-layer / The layer reads the model from the service / the toy's book
  Scenario: A book is created with a sequel picked by typing
    Given a book "Dune Messiah"
    When the librarian creates the book "Dune" of genre fiction with the sequel picked by typing "Dun"
    Then the detail of "Dune" shows fiction and the sequel as a button
    And the page is accessible

  # spec: rp-react-layer / The layer reads the model from the service / the toy's book
  Scenario: A book is edited and deleted
    Given a book "Dune"
    When the librarian edits the genre of "Dune" to poetry
    Then the detail shows poetry
    When the librarian deletes the book
    Then the list of books no longer has "Dune"

  # spec: rp-react-layer / Screens show only what the caller may do / a referenced author is deleted
  Scenario: An author two books name is not deleted
    Given the author "Herbert" wrote the books "Dune" and "Emma"
    When the librarian deletes the author "Herbert"
    Then the dialog lists the two books, each a button that opens its detail
