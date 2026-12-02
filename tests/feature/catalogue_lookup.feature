Feature: The router serves a lookup across types
  A client finds aggregates of any served type by text in one call, and gets what a reader of
  the library may read, nothing else and no count of what was left out.

  Background:
    Given Ada has a library with five books, three of genre fiction

  # spec scenario: a lookup across books and authors (rp-service-api)
  Scenario: A lookup answers the book and then the author with their wire keys
    Given Ada has an author "Dune Fan Club"
    When Ada looks up "DUNE"
    Then the answer is 200 with the media type "application/json"
    And the items are "Dune", "Dune Fan Club", in that order
    And each item holds exactly "iri", "type", "rp_path", "id" and "label"
    And the answer holds exactly "items"

  # spec scenario: narrowed to two types (rp-service-api)
  Scenario: A repeated type narrows the lookup to those types
    Given Ada has an author "Dune Fan Club"
    And Ada has a shelf "Dune"
    When Ada looks up "dune" in the types "books" and "shelves"
    Then the items are "Dune", "Dune", in that order
    And the paths of the items are "books", "shelves", in that order

  # spec scenarios: an empty text, a text too long (rp-service-api)
  Scenario Outline: A text outside 1 to 200 characters is refused
    When Ada sends the lookup query "<query>"
    Then the answer is 400 bad-query

    Examples:
      | query         |
      | text=         |
      |               |
      | text=a&text=b |

  Scenario: A text of 201 characters is refused and one of 200 is answered
    When Ada looks up a text of 201 characters
    And Ada looks up a text of 200 characters
    Then the first answer is 400 bad-query and the second is 200

  # spec scenario: an unknown type (rp-service-api)
  Scenario: A type that is no served path is refused naming it
    When Ada looks up "dune" in the types "nosuch"
    Then the answer is 400 bad-query naming "nosuch"

  # spec scenario: a limit out of range (rp-service-api)
  Scenario Outline: A limit outside 1 to 200 or not a number is refused
    When Ada sends the lookup query "text=dune&limit=<limit>"
    Then the answer is 400 bad-query

    Examples:
      | limit |
      | 201   |
      | 0     |
      | many  |

  # spec scenario: the default limit (rp-service-api)
  Scenario: A lookup answers the first 20 when no limit is given
    Given Ada's library holds 30 more books labelled from "Dune 00"
    When Ada looks up "dune"
    Then the answer holds 20 items, from "Dune" to "Dune 18"

  # spec scenario: a lookup in JSON-LD (rp-service-api)
  Scenario: A lookup is JSON only
    When Ada looks up "dune" accepting "application/ld+json"
    Then the answer is 406 not-acceptable

  # spec scenario: an outsider (rp-service-api, rp-catalogue)
  Scenario: An outsider is refused as a listing refuses it
    When Omar looks up "dune"
    Then the answer is 404 and the same as Omar's listing of the books

  # spec scenario: a hidden match (rp-service-api); a hidden book in the lookup (rp-catalogue, DEC-8)
  Scenario: A book the caller may not read is not answered and nothing is counted
    Given Ada has a book "Dune Messiah"
    And Rita is prohibited from reading "Dune Messiah"
    When Rita looks up "dune"
    Then the items are "Dune", in that order
    And the answer holds exactly "items"
    And "Dune Messiah" is nowhere in the answer

  # spec scenario: another tenant's book (rp-catalogue, DEC-8)
  Scenario: A book of another library is not answered
    Given Ada has a second library with the book "Zorro"
    When Ada looks up "zorro"
    Then the items are nothing
