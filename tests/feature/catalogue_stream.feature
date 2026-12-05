Feature: A listing streams every match as NDJSON
  A client asks for every match of a listing in one answer, one summary to a line, and gets what
  a reader of the same listing may read, page by page, however many there are.

  Background:
    Given Ada has a library with five books, three of genre fiction

  # spec scenarios: all fiction books (rp-service-api); a listing in NDJSON (rp-service-api, modified)
  Scenario: A stream holds every match in order
    When Ada streams the books with "genre=fiction&sort=label"
    Then the answer is 200 with the media type "application/x-ndjson"
    And the stream holds "Beloved", "Dune", "Ulysses", in that order

  # spec scenario: chosen slots (rp-service-api)
  Scenario: A stream holds the slots asked for
    When Ada streams the books with "fields=genre"
    Then each line holds exactly "iri", "type", "label", "rp_path", "id" and "genre"

  # spec scenario: nothing matches (rp-catalogue)
  Scenario: A stream of nothing is empty
    When Ada streams the books with "label=No such book"
    Then the answer is 200 with the media type "application/x-ndjson"
    And the stream holds nothing

  # spec scenario: paging parameters (rp-service-api)
  Scenario Outline: A stream refuses what pages a listing
    When Ada streams the books with "<query>"
    Then the answer is 400 and no line is sent

    Examples:
      | query     |
      | limit=10  |
      | offset=10 |
      | cursor=x  |

  # spec scenario: a bad filter (rp-service-api)
  Scenario: A stream refuses a filter the listing refuses
    When Ada streams the books with "published~=19"
    Then the answer is 400 and no line is sent

  # spec scenario: the stream equals the cursor pages (rp-catalogue)
  Scenario: The stream equals the pages of a cursor walk
    Given Ada's library holds 205 books
    When Ada streams the books with "sort=label"
    And Ada walks the book summaries by cursor with "fields=&sort=label&limit=200"
    Then the stream holds 205 lines, equal to the concatenation of the 2 pages

  # spec scenario: sorted by an enum (rp-catalogue)
  Scenario: A walk and a stream sorted by an enum hold each book once, in the same order
    When Ada streams the books with "sort=genre"
    And Ada walks the book summaries by cursor with "fields=&sort=genre&limit=2"
    Then the stream holds 5 lines, equal to the concatenation of the 3 pages

  # spec scenario: the database is gone before the first line (rp-service-api)
  Scenario: A store failure on the first page is a problem response
    Given the store fails on page 1 of the stream of the books
    When Ada streams the books with ""
    Then the answer is 503 and no line is sent

  # spec scenario: the store fails mid-stream (rp-catalogue)
  Scenario: A store failure after the first page aborts the stream
    Given Ada's library holds 205 books
    And the store fails on page 2 of the stream of the books
    When Ada streams the books with "sort=label"
    Then the stream holds the 200 lines of the first page and no line reports an error

  # spec scenario: a collection's members in NDJSON (rp-service-api); the tenant listing too (D-13)
  Scenario Outline: A route that is no aggregate listing refuses NDJSON
    Given Ada has a shelf
    When Ada reads <route> accepting "application/x-ndjson"
    Then the answer is 406 and no line is sent

    Examples:
      | route                |
      | the tenant listing   |
      | the shelf's members  |

  # spec scenario: a hidden book in the stream (rp-catalogue, DEC-8, RISK-9)
  Scenario: A book the caller may not read is neither streamed nor walked
    Given Rita is prohibited from reading "Emma"
    When Rita streams the books with ""
    And Rita walks the book summaries by cursor with "fields=&limit=2"
    Then the stream holds "Beloved", "Candide", "Dune", "Ulysses", in IRI order
    And the walk holds "Beloved", "Candide", "Dune", "Ulysses", in IRI order
    And "Emma" is nowhere in the stream or the walk

  # spec scenario: another tenant's book (rp-catalogue, DEC-8)
  Scenario: A book of another library is neither streamed nor walked
    Given Ada has a second library with the book "Zorro"
    When Ada streams the books with ""
    And Ada walks the book summaries by cursor with "fields=&limit=2"
    Then "Zorro" is nowhere in the stream or the walk

  # spec scenario: a label holds a line separator (rp-catalogue, D-2)
  Scenario: A line separator in a label is escaped and reads back
    Given Ada's library holds a book labelled with the line separator U+2028
    When Ada streams the books with ""
    Then the stream holds one line per book, the separator written as an escape
    And the book's line parses to its label with the separator

  # spec scenario: an outsider (rp-catalogue, rp-service-api)
  Scenario Outline: An outsider is refused as a listing refuses it
    When Omar <read> the books in Ada's library
    Then the answer is 404 and no line is sent

    Examples:
      | read                                   |
      | streams                                |
      | walks by cursor                        |
