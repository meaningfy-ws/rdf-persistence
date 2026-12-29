Feature: GraphQL does what the HTTP API does, around an aggregate too
  The rows this EPIC adds to tests/feature/graphql_parity.feature, by tasks 1.14, 2.14, 3.7, 4.4
  and 5.4. Two tenants hold the same data; the same act goes over the HTTP API in one and over
  GraphQL in the other. Run in memory and on the store container. A tag names the row of
  inputs/assessment.md that the scenario covers.
  Derives from: EPIC graphql-rest-coverage, success measure; design.md D-16, INV-1 to INV-8.

  Background:
    Given two library tenants with the same shelves, books, authors and magazines
    And GraphQL switched on with its writes and deletes

  @row-9 @row-8 @row-24 @row-25
  Scenario Outline: the same writes on one document
    When <caller> does <write> over both surfaces
    Then both tenants hold the same aggregates and the same kinds of activity

    Examples:
      | caller      | write                                              |
      | a librarian | a move of a book the service writes                |
      | a librarian | a delete of a shelf with its members               |
      | a librarian | a change of a scan's title                         |
      | a librarian | a delete of a scan                                 |

  @row-8 @row-24
  Scenario Outline: the same refusals of those writes
    When <caller> does <write> over both surfaces
    Then both refuse with the same problem, and neither tenant changes

    Examples:
      | caller                                 | write                                         |
      | an editor with a Prohibition on a book | a delete of the shelf that holds it, cascaded |
      | a librarian                            | a change of a scan with an old version        |
      | a reader                               | a change of a scan's title                    |

  @row-X8
  Scenario Outline: what the caller may do
    When <caller> reads <aggregate> over both surfaces
    Then the allowed actions and held roles of GraphQL are those of the HTTP API's two headers

    Examples:
      | caller                                 | aggregate            |
      | a reader                               | one book             |
      | an editor                              | one book             |
      | an assignee of a book                  | that book            |
      | a caller with a right on one book only | that book            |

  @row-22
  Scenario: the address of a file's content
    When a reader reads a scan over GraphQL with its content address
    Then the address is the one the HTTP API serves the content at
    And fetched without a token it is refused

  @row-10 @row-12 @row-13 @row-14 @row-15 @row-19
  Scenario Outline: the same lists around an aggregate
    Given a book that was moved, assigned, commented and put on two shelves
    When <caller> asks both surfaces for <list>
    Then both answer the same items, in the same order, with the same counts

    Examples:
      | caller                                 | list                                  |
      | a reader                               | the moves made of the book            |
      | a reader                               | the assignments made of the book      |
      | a reader                               | the history of the book               |
      | a reader                               | the second page of the history        |
      | a reader                               | what refers to the book               |
      | a reader                               | what refers to the book, with labels  |
      | an editor with a Prohibition on a book | what refers to an author of that book |
      | a reader                               | the collections that hold the book    |
      | a reviewer                             | the comments on the book              |
      | a reviewer                             | a comment of an extension, its slots  |
      | an author                              | the comments on the book              |

  @row-11
  Scenario Outline: the members of a collection, typed
    When <caller> asks both surfaces for <members>
    Then both answer the same aggregates, in the same order, with the same total and hidden count

    Examples:
      | caller                                 | members                                   |
      | a reader                               | the members of a shelf                    |
      | a reader                               | the members of a shelf, nested ones too   |
      | a reader without the right to a slot   | the members of a shelf                    |
      | an editor with a Prohibition on a book | the members of the shelf that holds it    |

  @row-10 @row-11 @row-12 @row-13 @row-14 @row-15 @row-19
  Scenario Outline: the same refusals around an aggregate
    When <caller> asks both surfaces for <list>
    Then both refuse with the same problem

    Examples:
      | caller                                 | list                                   |
      | an editor with a Prohibition on a book | the history of the closed book         |
      | an editor with a Prohibition on a book | the comments on the closed book        |
      | an editor with a Prohibition on a book | what refers to the closed book         |
      | a reader                               | the moves made of a book that is not   |
      | a reader                               | the members of a shelf, 201 at a time  |
      | a reader                               | the members of a book                  |
      | a reader                               | the history of a comment               |
      | a caller with a right on one book only | the history of another book            |

  @row-15
  Scenario: no way to a comment for another role
    Given a comment on a book that only reviewers may see
    When an author asks GraphQL for the book's comments, referrers, history and moves made
    Then no answer holds the comment's text

  @row-16 @row-17 @row-18
  Scenario Outline: the same collaboration writes
    When <caller> does <write> over both surfaces
    Then both tenants hold the same aggregates and the same kinds of activity

    Examples:
      | caller      | write                                     |
      | a reviewer  | a comment on a book                       |
      | a reviewer  | a comment on a book for reviewers only    |
      | an author   | a reply to a comment                      |
      | a librarian | an assignment of a book to two editors    |
      | an editor   | a take of a book                          |
      | an editor   | a take of a book, then a drop             |

  @row-16 @row-17 @row-18 @row-20
  Scenario Outline: the same refusals of collaboration
    When <caller> does <act> over both surfaces
    Then both refuse with the same problem, and neither tenant changes

    Examples:
      | caller                                 | act                                         |
      | a reader                               | a comment on a book                         |
      | a librarian                            | an assignment of a book with an old version |
      | a reader                               | an assignment of a book to an editor        |
      | an editor with a Prohibition on a book | a take of the closed book                   |
      | a caller with a right on one book only | the list of who can be assigned             |

  @row-20
  Scenario: who can be assigned
    When a librarian asks both surfaces who can be assigned
    Then both answer the same principals, in the same order, with the same total

  @row-38 @row-39
  Scenario Outline: the same hits
    When <caller> asks both surfaces for <search>
    Then both answer the same hits, in the same order

    Examples:
      | caller                                 | search                                    |
      | a reader                               | a lookup of a label                       |
      | a reader                               | a lookup of a label among books only      |
      | a reader                               | a search for a word                       |
      | a reader                               | a search for a word in a language         |
      | a reader                               | the second page of a search               |
      | an editor with a Prohibition on a book | a search for a word of the closed book    |
      | a reader without the right to a slot   | a search for a word in the protected slot |

  @row-38 @row-39
  Scenario Outline: the same refusals of a search
    When <caller> asks both surfaces for <search>
    Then both refuse with the same problem

    Examples:
      | caller   | search                                      |
      | a reader | a lookup of a text that is too long         |
      | a reader | a search for more words than a search takes |
      | a reader | a search in a language that is no tag       |

  @row-38 @row-39
  Scenario: a hit read as its aggregate
    When a reader searches GraphQL for a word and selects each book's title on its hit
    Then each title is the one a read of that book answers
    And each book read counts in the budget of aggregates

  @I-14
  Scenario: an aggregate of an answer read as RDF
    Given the JSON-LD context the service publishes for the GraphQL names
    When a reader reads a book over GraphQL with its id, its type name, a mapped name, a title in a language, an owned part with its type name, and its author's id, type name and name
    And the book's object is read with the context
    Then every triple of the book is a triple of the HTTP API's JSON-LD read of the book
    And the part's triples match a part of that read by property and value
    And every triple of the author is a triple of the HTTP API's JSON-LD read of the author

  @I-14
  Scenario: an object read without its type name
    Given the JSON-LD context the service publishes for the GraphQL names
    When a reader reads a book over GraphQL with its id and title and no type name
    And the book's object is read with the context
    Then it gives no triple of its fields
