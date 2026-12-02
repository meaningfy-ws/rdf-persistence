Feature: Listings go through the Catalogue and answer as they always did
  A client lists the aggregates of a class with filters, a sort and a page; the Catalogue
  changes how the page is read, never what it holds.

  Background:
    Given Ada has a library with five books, three of genre fiction

  # spec scenario: a paged, filtered and sorted listing (rp-catalogue)
  Scenario: A paged, filtered and sorted listing
    When Ada lists the books with "genre=fiction&sort=label&limit=2&offset=1"
    Then the page holds "Dune" and "Ulysses", in that order
    And the total is 3

  # spec scenario: three books by IRI, with another filter, an unknown IRI (rp-service-api)
  Scenario Outline: A listing takes any of several IRIs
    When Ada lists the books by the IRIs of <books> and "<query>"
    Then the page holds <held>, in IRI order
    And the total is <total>

    Examples:
      | books                              | query         | held                      | total |
      | "Ulysses", "Dune", "Emma"          |               | "Dune", "Emma", "Ulysses" | 3     |
      | "Dune", "no such book"             |               | "Dune"                    | 1     |
      | "Dune", "Emma", "Ulysses"          | genre=fiction | "Dune", "Ulysses"         | 2     |

  # spec scenario: a hidden IRI (rp-service-api)
  Scenario: A listing leaves out an IRI the caller may not read
    Given Rita is prohibited from reading "Emma"
    When Rita lists the books by the IRIs of "Dune", "Emma" and ""
    Then the page holds "Dune", in that order
    And the total is 1

  # spec scenario: not an IRI (rp-service-api)
  Scenario: A listing refuses an id that is not an IRI
    When Ada asks for the books with "id=dune"
    Then the answer is 400

  # spec scenario: too many IRIs (rp-service-api)
  Scenario Outline: A listing takes fifty distinct IRIs and no more
    When Ada asks for the books by <count> distinct IRIs
    Then the answer is <status>

    Examples:
      | count | status |
      | 50    | 200    |
      | 51    | 400    |

  # D-9: fifty percent-encoded IRIs fit the request line of the server
  Scenario: Fifty IRIs fit the request line
    When Ada asks for the books by 50 distinct IRIs
    Then the request line stays under the server's limit
