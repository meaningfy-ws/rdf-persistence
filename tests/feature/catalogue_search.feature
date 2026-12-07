Feature: The router serves a search across types
  A client finds aggregates of any served type by the words of a text in one call, and gets what a
  reader of the library may read, nothing else and no count of what was left out.

  Background:
    Given Ada has an empty library

  # spec scenario: a search across books and pamphlets (rp-service-api)
  Scenario: A search answers the book and then the pamphlet with their wire keys
    Given Ada has a book "Dune" described "The desert planet"
    And Ada has a pamphlet "Planets" described "a desert guide"
    When Ada searches "desert planet"
    Then the answer is 200 with the media type "application/json"
    And the items are "Dune", "Planets", in that order
    And each item holds exactly "iri", "type", "rp_path", "id" and "label"
    And the answer holds exactly "items"

  # spec scenario: a window too deep (rp-service-api)
  Scenario: A page that reaches past the first 1,000 matches is refused
    When Ada sends the search query "text=desert&offset=990&limit=20"
    Then the answer is 400 bad-query

  # spec scenario: not a language tag (rp-service-api)
  Scenario: A language that is no tag is refused
    When Ada sends the search query "text=desert&lang=en_GB"
    Then the answer is 400 bad-query

  # the error matrix: the requests the route and the service refuse (rp-service-api)
  Scenario Outline: A request outside the route's rules is refused
    When Ada sends the search query "<query>"
    Then the answer is 400 bad-query

    Examples:
      | query                       |
      | text=                       |
      |                             |
      | text=a&text=b               |
      | text=desert&limit=abc       |
      | text=desert&limit=1&limit=2 |
      | text=desert&offset=-1       |
      | text=desert&type=nosuch     |
      | text=desert&limit=1_0       |
      | text=desert&limit=%2B5      |
      | text=desert&offset=%205     |
      | text=desert&type=           |

  # spec scenario: JSON only (rp-service-api)
  Scenario: A search is JSON only
    When Ada searches "desert" accepting "application/ld+json"
    Then the answer is 406 not-acceptable

  # the error matrix: the database and the store (rp-service-api)
  Scenario Outline: A tenant whose database is gone or a store that is down is answered as a listing is
    Given the tenant's <fault>
    When Ada searches "desert"
    Then the answer is <status> <problem>

    Examples:
      | fault               | status | problem     |
      | database is dropped | 404    | not-found   |
      | store is down       | 503    | unavailable |

  # spec scenario: an outsider (rp-service-api)
  Scenario: An outsider is refused as a listing refuses it
    When Omar searches "desert"
    Then the answer is 404 and the same as Omar's listing of the books

  # spec scenario: a caller who may see the tenant and not read it (rp-service-api)
  Scenario: A reader who may not read the library is forbidden
    Given Rita is prohibited from reading the library
    When Rita searches "desert"
    Then the answer is 403 forbidden

  # spec scenario: a hidden book in the search (rp-catalogue)
  Scenario: A book the caller may not read is not answered and nothing is counted
    Given Ada has a book "Desert" described "d"
    And Ada has a book "Desert Song" described "d"
    And Rita is prohibited from reading "Desert Song"
    When Rita searches "desert"
    And Rita searches "desert" with the limit 1
    Then each answer holds exactly "items", and its items are "Desert"
    And "Desert Song" is nowhere in the answers

  # spec scenario: another tenant's book (rp-catalogue)
  Scenario: A book of another library is not answered
    Given Ada has a second library with the book "Desert"
    When Ada searches "desert"
    Then the items are nothing

  # spec scenario: a search right after a write (rp-catalogue)
  Scenario: A description replaced is found at once
    Given Ada has a book "Dune" described "A planet."
    When Ada replaces the description of "Dune" with "The desert planet"
    And Ada searches "desert planet"
    Then the items are "Dune", in that order
