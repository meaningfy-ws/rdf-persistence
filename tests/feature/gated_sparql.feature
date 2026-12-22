Feature: A gated SPARQL endpoint answers from the graphs the caller may read
  # Derives from: EPIC gated-sparql-graphql (D-4, D-5), rp-sparql-surface.
  # The toy library of design.md's worked example 1: three books b1, b2, b3, each with a title. Ada is
  # its editor (she reads and modifies the whole tenant); Omar has no grant. The store is the toolkit's
  # fake, which evaluates the query text over the dataset the toolkit sends it.

  Background:
    Given a library tenant with three books and gated SPARQL switched on

  Scenario: an editor queries every book
    When Ada asks for the title of every book
    Then the answer holds the three titles

  Scenario: a hidden book is not in the dataset
    Given Ada has a Prohibition of read on the book "b1"
    When Ada asks for the title of every book
    And Ada asks for the statements of the graph of the book "b1" by its name
    Then the first answer holds the titles of "b2" and "b3"
    And the second answer holds nothing

  Scenario: the audit while nothing is hidden
    When Ada asks who carried out each recorded activity
    Then the answer names Ada

  Scenario: the audit while a book is hidden
    Given Ada has a Prohibition of read on the book "b1"
    When Ada asks who carried out each recorded activity
    Then the answer holds nothing

  Scenario: comments stay with their audience
    Given Ada left a comment "secret note" on the book "b1" for librarians only
    When Ada asks for the text of every statement whose predicate is the comment's body
    Then the answer holds nothing

  Scenario: the surface is off
    Given gated SPARQL is not switched on
    When Ada asks for the title of every book
    Then the answer is not found

  Scenario Outline: who is admitted
    Given the policy names the agent "bot" with the actions "read"
    And Pat is granted read on the book "b2" only
    When <caller> sends a query
    Then the answer is <answer>

    # The spec's row for "a reader granted one book only" says forbidden; the gate answers not found
    # first, as for an absent tenant: a grant on one book shows the caller nothing of the tenant (a divergence of task 1.6, for the lead to record).
    Examples:
      | caller                                      | answer       |
      | a caller without a token                    | unauthorised |
      | an outsider with no grant                   | not found    |
      | a reader granted one book only              | not found    |
      | an agent the policy does not name           | forbidden    |
      | an agent within its ceiling                 | the results  |
      | an editor of the tenant                     | the results  |

  Scenario Outline: a refused query
    When Ada sends <query>
    Then the answer is a bad query naming <reason>
    And the store ran no query

    Examples:
      | query                                        | reason                                |
      | an insertion of data                         | only a SPARQL SELECT, ASK or CONSTRUCT |
      | a description of a book                      | DESCRIBE is not run                   |
      | a query reading from a named graph it names  | the service names the dataset         |
      | a query calling a remote service             | SERVICE is not run                    |
      | every statement of every subject             | a predicate must be an IRI            |
      | the storage key of a stored file             | is not served                         |
      | the members of a container                   | names a store extension               |
      | a query naming the store's union graph       | names a store extension               |
      | a path of zero or more steps                 | a path that may match zero steps      |
      | a query declaring a base IRI                 | BASE is not accepted                  |

  Scenario: an injection in a filter value stays a value
    When Ada queries for a title equal to a text that closes the string and adds a pattern
    Then the answer holds nothing

  Scenario Outline: a limit
    Given gated SPARQL is served with <setting>
    When Ada sends <query>
    Then the answer is <answer>

    Examples:
      | setting                    | query                             | answer                       |
      | a query size of 100 bytes  | a query of 200 bytes              | payload too large            |
      | at most 2 graphs           | any query on a tenant of 3 books  | a bad query naming 2         |
      | an answer size of 100 bytes | a construction of every book     | a bad query naming 100 bytes |
      | one query at a time        | a second query while one runs     | service unavailable          |
