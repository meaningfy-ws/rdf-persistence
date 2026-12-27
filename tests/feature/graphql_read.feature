Feature: GraphQL reads what the HTTP API reads, within its bounds
  # Derives from: EPIC gated-sparql-graphql (D-8, D-9), rp-graphql-surface.
  # The toy library: three books b1 "Dune", b2 "Emma", b3 "Ulysses"; Ada is its editor, Omar an outsider.

  Background:
    Given a library tenant with three books and GraphQL switched on

  Scenario: a nested read in one query
    Given a book with chapters and an author
    When Ada queries the book with its chapters and its author's name
    Then the response holds what the HTTP API returns for the book and the author

  Scenario: a page with filters
    Given a fourth book "Dune Messiah"
    When Ada pages the books whose title contains "u", two at a time
    Then the page holds the books, the order and the total of the HTTP API's listing with that filter

  Scenario: a mutation is refused
    When Ada sends a mutation
    Then the response holds an error and no data
    And no aggregate changes

  Scenario: adding a class adds its type
    Given a schema with one more served class, "Series"
    When the service starts with GraphQL switched on
    Then the endpoint serves the type "Series" and the query fields "series" and "seriesPage"

  Scenario: a prohibited book
    Given Ada is barred from reading the book "b1"
    When Ada pages all books and reads the book "b1" by its IRI
    Then the page omits the book "b1"
    And the read by IRI is null with the problem the HTTP API answers for it

  Scenario: a hidden reference
    Given a book with chapters and an author
    And Ada is barred from reading that author
    When Ada queries the book with its chapters and its author's name
    Then the book is answered, the author is null and the error names the author's path

  Scenario: a hidden tenant
    When Omar, an outsider, sends a query to the tenant and to an absent tenant
    Then both are answered not found, alike

  Scenario: the same books as the HTTP API
    Given Ada is barred from reading the book "b1"
    When Ada lists the books over the HTTP API and pages them over GraphQL
    Then both name the same two books

  Scenario Outline: a limit
    Given GraphQL bounded to <setting>
    And two books "rdf one" and "rdf two", each with an author
    When Ada sends <query>
    Then the response is <answer>

    Examples:
      | setting                    | query                               | answer                                |
      | a depth of 4               | a query nested 5 deep               | an error and no data                  |
      | a depth of 4               | the standard introspection query    | the schema                            |
      | at most 10 root fields     | 11 aliased pages of books           | an error and no data, nothing read    |
      | at most 50 contains texts  | 2 pages with 26 texts each          | an error and no data, nothing read    |
      | at most 2 aggregates       | a page of 2 books with each author  | the third aggregate null, a bad query |
      | the listing's largest page | a page larger than it               | the page null, a bad query            |

  Scenario: a filter value that tries an injection
    When Ada pages books with a title filter whose value closes the string and adds a pattern
    Then the page is empty and no other statement runs
