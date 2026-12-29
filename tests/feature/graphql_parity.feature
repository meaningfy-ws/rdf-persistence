Feature: GraphQL does what the HTTP API does
  One row per operation the HTTP API serves for aggregates, and one per refusal. Two tenants hold the
  same data; the same act goes over the HTTP API in one and over GraphQL in the other.
  Run on the store container too, by tests/integration/api/test_graphql_parity_fuseki.py.
  Derives from: EPIC graphql-read-write, success measure; design.md D-4, D-18, D-20, INV-1, INV-7.

  Background:
    Given two library tenants with the same shelves, books, authors and magazines
    And GraphQL switched on

  Scenario Outline: the same reads
    When <caller> asks both surfaces for <read>
    Then both answer the same aggregates, in the same order, with the same total

    Examples: one aggregate
      | caller                                 | read                                  |
      | a reader                               | one book                              |
      | a reader                               | a shelf                               |
      | a reader                               | a special issue, by its parent class  |
      | a reader without the right to a slot   | one book                              |
      | a reader without the right to a slot   | a special issue, by its parent class  |
      | an editor with a Prohibition on a book | one book                              |
      | a caller with a right on one book only | that book                             |

    Examples: each condition alone
      | caller   | read                                                      |
      | a reader | the books of one title                                    |
      | a reader | the books of either of two titles                         |
      | a reader | the books whose title contains a word                     |
      | a reader | the books whose title contains two words                  |
      | a reader | the books with no ISBN                                    |
      | a reader | the books with no title in a language                     |
      | a reader | the books with no author                                  |
      | a reader | the books published on a day                              |
      | a reader | the books of a genre                                      |
      | a reader | the books of an author                                    |
      | a reader | the books by the name of their author                     |
      | a reader | the books by a word in the name of their author           |
      | a reader | the books by a path of two steps                          |
      | a reader | the shelves that nest                                     |
      | a reader | the special issues by their theme                         |
      | a reader | the books of two given IRIs                               |
      | a reader | the books a shelf holds                                   |
      | a reader | the books a shelf and the shelves in it hold              |
      | a reader | the books a shelf does not hold                           |
      | a reader | the books neither a shelf nor the shelves in it hold      |
      | a reader | the books with a text in one of two slots                 |

    Examples: two conditions together
      | caller   | read                                                      |
      | a reader | the books of a word and no ISBN                           |
      | a reader | the books of two titles and an author's name              |
      | a reader | the books of three IRIs that a shelf does not hold        |
      | a reader | the books with a text, of a day                           |
      | a reader | the books a shelf holds deep, by title, last first        |

    Examples: order and pages
      | caller                                 | read                                                    |
      | a reader                               | the books                                               |
      | a reader                               | the authors                                             |
      | a reader                               | the magazines                                           |
      | a reader                               | the books by title, last first                          |
      | a reader                               | the second and third of the books by title              |
      | a reader                               | every page of the books, two at a time, by cursor       |
      | a reader                               | every page of the books by title, last first, by cursor |
      | a reader                               | the magazines by their theme, last first                |

    Examples: what the caller may not read is left out
      | caller                                 | read                                                       |
      | a reader without the right to a slot   | the books                                                  |
      | a reader without the right to a slot   | the authors                                                |
      | a reader without the right to a slot   | the magazines                                              |
      | an editor with a Prohibition on a book | the books they may read                                    |
      | an editor with a Prohibition on a book | the books of the IRIs of the closed book and another       |
      | an editor with a Prohibition on a book | the books of a shelf that holds the closed book            |
      | an editor with a Prohibition on a book | the books that follow the closed book, by its title        |
      | a reader                               | the books of an IRI of the other tenant and one of its own |
      | a reader                               | the books of an author of the other tenant                 |

  Scenario Outline: the same refused reads
    When <caller> asks both surfaces for <read>
    Then both answer the same problem

    Examples: an aggregate the caller may not read, or that is not there
      | caller                                 | read                                                |
      | an editor with a Prohibition on a book | that book                                           |
      | a caller with a right on one book only | another book                                        |
      | a caller with a right on one book only | the books                                           |
      | a reader                               | a book of the other tenant                          |
      | a reader                               | a book that was never stored                        |
      | a reader                               | an author as a book                                 |
      | a reader                               | the books a shelf of the other tenant holds         |
      | a reader                               | the books a shelf of the other tenant does not hold |
      | a reader                               | the books a shelf that was never stored holds       |
      | a reader                               | the books a book holds                              |

    Examples: a request the listing does not take
      | caller   | read                                             |
      | a reader | the books after a cursor, from an offset         |
      | a reader | the books after a cursor of another listing      |
      | a reader | the books after a cursor no listing gave         |
      | a reader | the books published on "not a date"              |
      | a reader | the books of a genre there is not                |
      | a reader | the books of an author who is no IRI             |
      | a reader | the books of an IRI that is none                 |
      | a reader | the books by a path of four steps                |
      | a reader | the books of too many IRIs                       |
      | a reader | the books of too many titles                     |
      | a reader | the books deep in no shelf                       |
      | a reader | the books with a text in no slot                 |
      | a reader | the books with a text in a slot that holds none  |
      | a reader | the books whose title contains nothing           |
      | a reader | a page of no books                               |
      | a reader | a page of fewer than no books                    |
      | a reader | a page from before the first book                |
      | a reader | a page larger than the listing gives             |

    Examples: a slot closed to the caller
      | caller                               | read                                                     |
      | a reader without the right to a slot | the books by that slot's value                           |
      | a reader without the right to a slot | the books by that slot's absence                         |
      | a reader without the right to a slot | the books in the order of that slot                      |
      | a reader without the right to a slot | the books in the reverse order of that slot              |
      | a reader without the right to a slot | the magazines by a sub-class's closed slot               |
      | a reader without the right to a slot | the magazines by a word in a closed slot                 |
      | a reader without the right to a slot | the magazines in the order of a sub-class's closed slot  |
      | a reader without the right to a slot | the magazines with a text in a closed slot               |
      | a reader without the right to a slot | the books by a closed slot of the book they follow       |
      | a reader without the right to a slot | the books by a word in a closed slot of their author     |

  Scenario Outline: the same writes
    When <caller> does <write> on both surfaces
    Then both tenants change alike, with one activity of one kind, and both answer alike

    Examples:
      | caller                                 | write                                       |
      | a librarian                            | a create of a book                          |
      | a librarian                            | a replace, as an update that names every slot |
      | a librarian                            | a move of a book to its next state          |
      | a librarian                            | a delete of a book                          |
      | a caller with a right on one book only | a replace of that book                      |
      | a librarian                            | a create of a special issue, through its parent class |
      | a librarian                            | a move of a book back, with its comment     |

  Scenario Outline: the same refused writes
    When <caller> tries <write> on both surfaces
    Then both refuse it with the same problem, and neither tenant changes

    Examples: a body that breaks a shape
      | caller      | write                               |
      | a librarian | a create that breaks a shape        |
      | a librarian | an update that breaks a shape       |
      | a librarian | a move without the comment it needs |

    Examples: a stale version, or a book referred to
      | caller      | write                                  |
      | a librarian | an update on an outdated version       |
      | a librarian | a move on an outdated version          |
      | a librarian | a delete on an outdated version        |
      | a librarian | a delete of an author a book refers to |

    Examples: no right
      | caller                                 | write                     |
      | a reader                               | a create of a book        |
      | a reader                               | an update of a book       |
      | a reader                               | a move of a book          |
      | a reader                               | a delete of a book        |
      | a caller with a right on one book only | a replace of another book |
      | a caller with a right on one book only | a create of a book, by one who may not read the tenant |
      | a caller with a right on one book only | a delete of another book  |
      | a caller with a right on one book only | a move of another book    |
      | a caller with a right on one book only | a replace that names a closed slot |

    Examples: a value or an act the model does not take
      | caller      | write                                          |
      | a librarian | a create of a book with the ISBN of another    |
      | a librarian | a move to a state no edge leads to             |
      | a librarian | a replace that changes the workflow state      |
      | a librarian | a replace that names an assignee               |
      | a librarian | a replace that names a part that is not stored |

  @row-9 @row-8 @row-24 @row-25
  Scenario Outline: the same writes on one document
    When <caller> does <write> over both surfaces
    Then both tenants change alike, with one activity of one kind, and both answer alike

    Examples:
      | caller      | write                                   |
      | a librarian | a move of a pamphlet the service writes |
      | a librarian | a delete of a shelf with its members    |
      | a librarian | a change of a scan's document           |
      | a librarian | a delete of a scan                      |

  @row-8 @row-24 @row-25
  Scenario Outline: the same refusals of those writes
    When <caller> tries <write> over both surfaces
    Then both refuse it with the same problem, and neither tenant changes

    Examples:
      | caller                                 | write                                  |
      | an editor with a Prohibition on a book | a delete of a shelf with its members   |
      | a caller with a right on the shelf only | a delete of a shelf with its members  |
      | a librarian                            | a change of a scan with an old version |
      | a librarian                            | a delete of a scan with an old version |
      | a reader                               | a change of a scan's document          |
      | a reader                               | a delete of a scan                     |

  @row-x8
  Scenario Outline: what the caller may do
    When <caller> reads <aggregate> over both surfaces
    Then the allowed actions and held roles of GraphQL are those of the HTTP API's two headers

    Examples:
      | caller                                 | aggregate |
      | a reader                               | one book  |
      | an editor                              | one book  |
      | an assignee of a book                  | that book |
      | a caller with a right on one book only | that book |

  @row-22
  Scenario: the address of a file's content
    When a reader reads a scan over GraphQL with its content address
    Then the address is the one the HTTP API serves the content at
    And fetched without a token it is refused

  @row-10 @row-11 @row-12 @row-13 @row-14 @row-15 @row-19
  Scenario Outline: the same lists around one aggregate
    When <caller> reads <list> over both surfaces
    Then both answer the same items, in the same order, with the same counts

    Examples:
      | caller                          | list                             |
      | a reader                        | the moves made of a book         |
      | a reader                        | the members of a shelf           |
      | an editor with two Prohibitions | the members of a shelf           |
      | a reader                        | what refers to a book            |
      | a librarian                     | what refers to a book            |
      | a reader                        | the collections that hold a book |
      | a reader                        | the history of a book            |
      | a reader                        | the comments on a book           |
      | a librarian                     | the comments on a book           |
      | a reader                        | the assignments made of a book   |

  @row-10 @row-11 @row-12 @row-13 @row-14 @row-15 @row-19
  Scenario Outline: the same refused lists
    When <caller> reads <list> over both surfaces
    Then both answer the same problem

    Examples:
      | caller                          | list                             |
      | an editor with two Prohibitions | the moves made of a book         |
      | an editor with two Prohibitions | the members of a closed shelf    |
      | an editor with two Prohibitions | what refers to a book            |
      | an editor with two Prohibitions | the collections that hold a book |
      | an editor with two Prohibitions | the history of a book            |
      | an editor with two Prohibitions | the comments on a book           |
      | an editor with two Prohibitions | the assignments made of a book   |

  @row-16 @row-17 @row-18
  Scenario Outline: the same comments and assignments
    When <caller> makes <act> on a book over both surfaces
    Then both tenants change alike, with one activity of one kind, and both answer alike

    Examples:
      | caller                | act                         |
      | an assignee of a book | a comment for reviewers     |
      | an assignee of a book | a reply                     |
      | a librarian           | an assignment to two others |
      | a librarian           | a take                      |
      | an assignee of a book | a drop                      |

  @row-16 @row-17 @row-18
  Scenario Outline: the same refusals of comments and assignments
    When <caller> attempts <act> on a book over both surfaces
    Then both refuse it with the same problem, and neither tenant changes

    Examples:
      | caller                                 | act                               |
      | a reader                               | a comment                         |
      | a librarian                            | a reply to a comment for others   |
      | a librarian                            | an assignment with an old version |
      | a reader                               | an assignment                     |
      | an editor with a Prohibition on a book | a take                            |
      | an editor with a Prohibition on a book | a drop                            |

  @row-20
  Scenario: who can be assigned
    When a librarian asks both surfaces who can be assigned
    Then both answer the same items, in the same order, with the same counts

  @row-20
  Scenario: who can be assigned is refused alike
    When a caller with a right on one book only asks both surfaces who can be assigned
    Then both answer the same problem

  @row-38
  Scenario Outline: the same lookup
    When <caller> looks up <text> over both surfaces
    Then both answer the same hits, in the same order, page by page

    Examples:
      | caller                                 | text                    |
      | a reader                               | a word                  |
      | a reader without the right to a slot   | a word                  |
      | an editor with a Prohibition on a book | a word                  |
      | a reader                               | a word among the books  |
      | a reader                               | signs of a query        |
      | a reader                               | a string that is closed |
      | a reader                               | the IRI of a book       |
      | an editor with a Prohibition on a book | the IRI of a book       |

  @row-38
  Scenario Outline: the same refused lookup
    When <caller> looks up <text> over both surfaces
    Then both answer the same problem

    Examples:
      | caller                                 | text                          |
      | a reader                               | a text too long               |
      | a reader without the right to a slot   | a word in a class by its name |
      | an editor with a Prohibition on a book | a word, too many hits a page  |
      | a caller with a right on one book only | a word                        |

  @row-39
  Scenario Outline: the same search
    When <caller> searches for <text> over both surfaces
    Then both answer the same hits, in the same order, page by page

    Examples:
      | caller                                 | text                    |
      | a reader                               | a word                  |
      | a reader without the right to a slot   | a word                  |
      | an editor with a Prohibition on a book | a word                  |
      | a reader                               | a word, two hits a page |
      | a reader without the right to a slot   | a word, two hits a page |
      | an editor with a Prohibition on a book | a word, two hits a page |
      | a reader                               | a word among the books  |
      | a reader                               | signs of a query        |
      | a reader                               | a string that is closed |

  @row-39
  Scenario Outline: the same refused search
    When <caller> searches for <text> over both surfaces
    Then both answer the same problem

    Examples:
      | caller                                 | text                          |
      | a reader                               | a text too long               |
      | a reader without the right to a slot   | a word in a class by its name |
      | an editor with a Prohibition on a book | a word, too many hits a page  |
      | a caller with a right on one book only | a word                        |

  Scenario Outline: the same reads by a number
    When a reader asks for the pamphlets by <numbers> over both surfaces
    Then both answer the same aggregates, in the same order, with the same total

    Examples:
      | numbers                        |
      | a whole number                 |
      | two numbers, one of them large |

  Scenario: the same refused follow
    When a caller with a right on one book only tries to follow both surfaces
    Then both refuse to open the stream with the same problem

  Scenario Outline: the same changes followed
    When <caller> follows both surfaces while a librarian writes books
    Then both tell the same activities, in the same order, with the same changes
    And the subscription gives the title of each book it names that is still there
    And the closed book is <named> by either surface

    Examples:
      | caller                      | named     |
      | an editor                   | named     |
      | a reader with a Prohibition | not named |

  Scenario: a book of an answer read as RDF
    When a reader's GraphQL answer of a book, its author and its chapters is read as RDF
    Then it says the book's mapped field, its title in a language, its author and a chapter
    And the HTTP API's JSON-LD of the book and of the author holds every triple

  Scenario Outline: every field of an answer read as RDF
    When every field of <name> of the <collection> that GraphQL answers <caller> is read as RDF
    Then the HTTP API's JSON-LD, read by the same caller, holds every triple

    Examples:
      | caller                               | collection | name    |
      | a reader                             | books      | messiah |
      | a reader                             | books      | ulysses |
      | a reader                             | shelves    | top     |
      | a reader                             | magazines  | issue   |
      | a reader without the right to a slot | magazines  | issue   |
      | a reader without the right to a slot | books      | messiah |

  Scenario: an answer without type names read as RDF
    When a reader's GraphQL answer of a book without its type name is read as RDF
    Then it gives no triple

  Scenario: the same order for each sort
    When a reader asks for the books in each order the listing takes
    Then both answer the books in the same order each time

  Scenario Outline: a value that tries an injection
    When a reader asks both surfaces for books by <place> that closes a string and adds an update
    Then both answer alike, no book among them, and no book has changed

    Examples:
      | place               |
      | a title             |
      | a word of a title   |
      | a day               |
      | a reference         |
      | a path              |
      | an IRI              |
      | a shelf             |
      | a text              |
      | the slots of a text |
      | a cursor            |

  Scenario Outline: a closed slot has no other way in
    When a reader without the right to a slot asks GraphQL for its value through <way>
    Then the answer has no value there, and a reader with the right gets it

    Examples:
      | way                                    |
      | a fragment on a sub-class              |
      | a sub-class's fragment on one magazine |
      | a field of the interface               |
      | a fragment on the interface            |
      | a parent's slot through a sub-class    |
      | a followed reference                   |
      | a followed reference of a part         |
