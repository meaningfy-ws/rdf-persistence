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

  # requirement: A listing takes any of several IRIs (rp-service-api), D-34: an IRI given twice
  Scenario: An IRI given twice is listed once and counted once
    When Ada lists the books by the IRIs of "Dune", "Dune" and ""
    Then the page holds "Dune", in that order
    And the total is 1

  # requirement: A listing takes any of several IRIs (rp-service-api), D-34: an IRI of another class
  Scenario: An IRI of another class is not listed
    When Ada lists the books by the IRI of her library
    Then the page holds nothing

  # spec scenario: a hidden IRI (rp-service-api)
  Scenario: A listing leaves out an IRI the caller may not read
    Given Rita is prohibited from reading "Emma"
    When Rita lists the books by the IRIs of "Dune", "Emma" and ""
    Then the page holds "Dune", in that order
    And the total is 1

  # spec scenario: a hidden book in a listing, through the port (rp-catalogue, D-2, DEC-8)
  Scenario: A listing neither shows nor counts a book the caller may not read
    Given Rita is prohibited from reading "Emma"
    When Rita lists the books with ""
    Then the page holds "Beloved", "Candide", "Dune", "Ulysses", in IRI order
    And the total is 4

  # spec scenario: a hidden book by slot value (rp-catalogue, D-15)
  Scenario: A read by slot value leaves out a book the caller may not read
    Given Rita is prohibited from reading "Ulysses"
    When Rita reads the books whose authors hold "Herbert"
    Then the books given are "Dune"

  # spec scenario: another tenant's book (rp-catalogue, D-9, D-15)
  Scenario: A book of another library is not answered
    Given Ada has a second library with the book "Zorro" by "Nabokov"
    When Ada lists the books of the first library by the IRI of "Zorro"
    Then the page holds nothing
    When Ada reads the books of the first library whose authors hold "Nabokov"
    Then the books given are none

  # spec scenario: an outsider (rp-catalogue, D-2, D-9, D-15)
  Scenario Outline: An outsider is refused
    When Omar <read> in Ada's library
    Then the read is refused and nothing is answered

    Examples:
      | read                                         |
      | lists the books                              |
      | lists the books by the IRI of "Dune"         |
      | lists the book summaries                     |
      | reads the books whose authors hold "Herbert" |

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

  # spec scenario: a page of book summaries with two slots (rp-service-api)
  Scenario: A page of summaries with two slots
    When Ada lists the books with "fields=genre,authors&sort=-label&limit=2"
    Then the page holds 2 items
    And each item holds exactly "iri", "type", "label", "rp_path", "id", "genre" and "authors"
    And the total is 5

  # spec scenario: the default summary of a class that marks none (rp-service-api)
  Scenario: A class that marks no summary slot answers its identity and label
    When Ada lists the books with "fields="
    Then each item holds exactly "iri", "type", "label", "rp_path", "id"

  # spec scenario: the class's own summary slots (rp-service-api)
  Scenario: A class answers the summary slots it marks
    Given Ada has the magazine "Wired" and a loan "L1" of it described "to read"
    When Ada lists the loans with "fields="
    Then each item holds exactly "iri", "type", "label", "rp_path", "id", "lends" and "description"

  # spec scenario: a subclass's own slot (rp-service-api)
  Scenario: A subclass's own slot is in the summary of its own items only
    Given Ada has the magazine "Wired" and a special issue "Snow" of the theme "snow"
    When Ada lists the magazines with "fields=theme"
    Then the item "Snow" holds the theme "snow"
    And the item "Wired" holds no theme

  # spec scenarios: summaries in JSON-LD, a nested part, an unknown slot, fields given twice (rp-service-api)
  Scenario Outline: A listing refuses a summary it cannot give
    When Ada requests the books with "<query>" accepting "<accept>"
    Then the answer is <status>
    And the problem names "<named>"

    Examples:
      | query                       | accept              | status | named    |
      | fields=genre                | application/ld+json | 406    | application/json |
      | fields=chapters             | application/json    | 400    | chapters |
      | fields=genre,colour         | application/json    | 400    | colour   |
      | fields=*                    | application/json    | 400    | *        |
      | fields=creator              | application/json    | 400    | creator  |
      | fields=genre&fields=authors | application/json    | 400    | fields   |

  # spec scenario: summaries by IRI (rp-service-api)
  Scenario: A listing by IRI answers summaries on request
    When Ada lists the books by the IRIs of "Emma", "Dune" and "fields=genre"
    Then the page holds "Dune" and "Emma", in IRI order
    And each item holds exactly "iri", "type", "label", "rp_path", "id" and "genre"

  # spec scenario: a hidden book in a summary listing (rp-catalogue, DEC-8)
  Scenario: A summary listing neither shows nor counts a book the caller may not read
    Given Rita is prohibited from reading "Emma"
    When Rita lists the books with "fields="
    Then the page holds "Beloved", "Candide", "Dune", "Ulysses", in IRI order
    And the total is 4

  # spec scenario: another tenant's book in a summary listing (rp-catalogue, D-9)
  Scenario: A summary listing holds no book of another library
    Given Ada has a second library with the book "Zorro" by "Nabokov"
    When Ada lists the books with "fields="
    Then the page holds "Beloved", "Candide", "Dune", "Emma", "Ulysses", in IRI order
    When Ada lists the books of the first library by the IRI of "Zorro" with "fields="
    Then the page holds nothing
