Feature: GraphQL does what the HTTP API does
  One row per operation the HTTP API serves for aggregates, and one per refusal. Two tenants hold the
  same data; the same act goes over the HTTP API in one and over GraphQL in the other.
  Delivered as tests/feature/graphql_parity.feature by tasks 1.11, 2.12, 3.6 and 4.3, and run on
  the store container too.
  Derives from: EPIC graphql-read-write, success measure; design.md D-18, INV-1, INV-2, INV-4.

  Background:
    Given two library tenants with the same shelves, books, authors and magazines
    And GraphQL switched on with its writes and deletes

  Scenario Outline: the same reads
    When <caller> asks both surfaces for <read>
    Then both answer the same aggregates, in the same order, with the same total

    Examples: stage 1
      | caller                                    | read                                                   |
      | a reader                                  | one book                                               |
      | a reader                                  | a special issue, by its parent class                   |
      | a reader                                  | the books of one title                                 |
      | a reader                                  | the books of either of two titles                      |
      | a reader                                  | the books whose title contains a word                  |
      | a reader                                  | the books with no ISBN                                 |
      | a reader                                  | the books by the name of their author                  |
      | a reader                                  | the books of two given IRIs                            |
      | a reader                                  | the books a shelf holds                                |
      | a reader                                  | the books a shelf and the shelves in it hold           |
      | a reader                                  | the books a shelf does not hold                        |
      | a reader                                  | the books with a text in one of two slots              |
      | a reader                                  | the books by title, last first                         |
      | a reader                                  | every page of the books, two at a time, by cursor      |
      | an editor with a Prohibition on a book    | the books                                              |
      | a caller with a right on one book only    | that book                                              |

  Scenario Outline: the same refused reads
    When <caller> asks both surfaces for <read>
    Then both answer the same problem

    Examples: stage 1
      | caller                                    | read                                                   |
      | an editor with a Prohibition on a book    | that book                                              |
      | a reader                                  | a book of the other tenant                             |
      | a reader                                  | the books after a cursor, from an offset               |
      | a reader                                  | the books after a cursor of another listing            |
      | a reader                                  | the books published on "not a date"                    |
      | a reader                                  | the books by a path of four steps                      |
      | a reader without the right to a slot      | the books by that slot's value                         |
      | a reader without the right to a slot      | the books in the order of that slot                    |
      | a caller with a right on one book only    | another book                                           |
      | a caller with a right on one book only    | the books                                              |

  Scenario Outline: the same writes
    When <caller> does <write> on both surfaces
    Then both tenants hold the same aggregates
    And both recorded the same kinds of activity by the same agent

    Examples: stage 2
      | caller                                    | write                                                      |
      | a librarian                               | a create of a book with chapters and two kinds of format   |
      | a librarian                               | a replace of a book, as an update that names every slot    |
      | a librarian                               | a move of a book to its next state, with a comment         |
      | a librarian                               | a delete of a book                                         |
      | a caller with a right on one book only    | a replace of that book, as an update that names every slot |

  Scenario Outline: the same refused writes
    When <caller> tries <write> on both surfaces
    Then both answer the same problem
    And neither tenant has changed

    Examples: stage 2
      | caller                                    | write                                                 |
      | a librarian                               | a create of a book that breaks a shape                |
      | a librarian                               | a replace of a book that breaks a shape               |
      | a librarian                               | a replace of a book on an outdated version            |
      | a librarian                               | a move of a book on an outdated version               |
      | a librarian                               | a move of a book to a state no edge leads to          |
      | a librarian                               | a delete of a book on an outdated version             |
      | a librarian                               | a delete of an author a book refers to                |
      | a reader                                  | a create of a book                                    |
      | a reader                                  | a replace of a book                                   |
      | a reader                                  | a delete of a book                                    |
      | a caller with a right on one book only    | a replace of another book                             |
      | a caller with a right on one book only    | a create of a book                                    |

  Scenario Outline: the same changes followed
    Given <caller> follows the changes of both tenants, over each surface
    When a librarian creates, replaces, moves and deletes books in both
    Then both surfaces name the same activities, in the same order, with the same aggregates

    Examples: stage 3
      | caller                                    |
      | a librarian                               |
      | a reader with a Prohibition on a book     |
