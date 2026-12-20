Feature: The history of an aggregate is served over REST
  As a team that builds on the library service
  I want to ask who changed a book
  So that a client shows its history without reading the provenance graphs

  # spec: rp-service-api / An aggregate's history is served in PROV-O / who changed a book
  Scenario: Who changed a book
    Given Ada's library holds the book b1
    And Rita is granted reader
    When Rita asks for the history of b1
    Then the answer is 200 and holds 1 activity, with limit 50 and offset 0

  # spec: rp-service-api / An aggregate's history is served in PROV-O / a history request refused
  Scenario Outline: A history request refused
    Given Ada's library holds the book b1
    When Ada asks for the history of b1 with <query>
    Then the answer is 400

    Examples:
      | query    |
      | limit=201 |
      | sort=id  |
