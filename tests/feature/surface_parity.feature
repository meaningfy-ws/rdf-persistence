Feature: Gated SPARQL shows nothing the HTTP API hides
  # Derives from: EPIC gated-sparql-graphql (D-2, D-10, RISK-6), rp-sparql-surface.
  # The toy library of design.md's worked example 1: three books b1, b2, b3. Ada is its editor (a
  # librarian), Rita a reader of the whole tenant, Mia a second librarian added by the scenario.

  Background:
    Given a library tenant with three books and gated SPARQL switched on

  Scenario Outline: the same books as the HTTP API
    Given <caller> of the library
    When the caller lists the books over the HTTP API and finds them over gated SPARQL
    Then both name the same books
    And GraphQL pages the books the HTTP API lists

    Examples:
      | caller                                         |
      | an editor                                      |
      | an editor with a Prohibition of read on a book |

  Scenario: what is stored beyond the HTTP API's rendering is refused or about the graph itself
    Given a scan with a stored file and a shelf
    And Ada left a comment "secret note" on a book for librarians only
    Then each predicate stored beyond the HTTP API's rendering of them is refused, or stated about the graph's own IRI
    And gated SPARQL refuses the key of the stored file
    And no answer of gated SPARQL holds "secret note"

  Scenario: every predicate a query can reach may be asked for, or is kept back on purpose
    Given a scan with a stored file and a shelf
    And Ada left a comment "secret note" on a book for librarians only
    And an agent acting for Ada replaced a book, moved it to review and deleted another
    Then each predicate of the graphs a query reaches may be queried, or is one kept back on purpose

  Scenario: the audit names the users who changed books, until a book is hidden
    Given Mia, a second librarian, created a book
    When Ada asks which users carried out an activity, by graph
    And Ada is barred from reading the book "b1"
    And Ada asks which users carried out an activity, by graph
    Then the first answer names Ada and Mia
    And the second answer holds nothing

  Scenario: the provenance graph shows a reader the activities on books that the event stream replays
    Given Mia, a second librarian, created a book
    And Ada left a comment "a note" on a book for everyone
    When Rita, a reader of the whole tenant, replays the tenant's events and asks gated SPARQL for the activities and the users of the books
    Then SPARQL and the event stream name the same activities on books
    And SPARQL names no activity on a comment
    And the event stream names the comment's activity
    And SPARQL and the event stream name the same users of the books
