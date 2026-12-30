## MODIFIED Requirements

### Requirement: Gated SPARQL shows nothing the HTTP API hides

For every caller, the aggregates a gated SPARQL query finds SHALL be the aggregates the HTTP API
lists for that caller, and no answer SHALL hold a value the HTTP API never shows. No answer SHALL
hold a comment's IRI.

#### Scenario: the same books as the HTTP API
- **GIVEN** <caller> of a library tenant with three books
- **WHEN** the caller lists the books over the HTTP API and finds them over gated SPARQL
- **THEN** both name the same books

  Examples:
    | caller                                          |
    | an editor                                       |
    | an editor with a Prohibition of read on a book  |

#### Scenario: no answer names a comment
- **GIVEN** Ada, an editor from whom nothing is hidden, and a book with a comment
- **WHEN** Ada asks for every object of every statement whose predicate the endpoint serves
- **THEN** no answer holds the comment's IRI

## ADDED Requirements

### Requirement: Gated SPARQL offers no comment activity

Comment activities SHALL be kept in a graph of their own, the comment activity graph
(`rp-messages`), which gated SPARQL SHALL NOT offer: it SHALL be in no caller's dataset. Of a
commit that changed both a comment and something else, a query that reaches the activity records
SHALL find the record without the comment's part.

#### Scenario: a posted comment
- **GIVEN** Ada posted a comment on a book
- **WHEN** <caller> asks who carried out each recorded activity and what each activity generated
- **THEN** the answer holds no statement about the posting of the comment and no comment's IRI

  Examples:
    | caller                                            |
    | Ada, the editor                                   |
    | Rita, a reader of the whole tenant                |
    | an agent acting for Ada within its ceiling        |
    | an editor with a Prohibition of `read` on a book  |

#### Scenario: a reply
- **GIVEN** Ada replied to a comment on a book
- **WHEN** Rita asks for every recorded activity
- **THEN** the answer holds neither the reply's activity nor the IRI of either comment

#### Scenario: a removed comment
- **GIVEN** a comment on a book was posted and then removed
- **WHEN** Rita asks for every invalidation and the entity each one names
- **THEN** the answer holds nothing about the removal of the comment

#### Scenario: a move stored with a comment
- **GIVEN** Ada moved a book to another state and stored a comment with the move
- **WHEN** Rita asks for every statement of the move's activity
- **THEN** the answer holds the move and the book's generation and invalidation
- **AND** the answer holds no comment and no generation of a comment

#### Scenario: the graph named in a query
- **GIVEN** a tenant with a comment activity
- **WHEN** <caller> asks for the statements of the comment activity graph with `GRAPH`
- **THEN** the answer holds no row

  Examples:
    | caller                                      |
    | Ada, the editor                             |
    | Rita, a reader of the whole tenant          |
    | an agent acting for Ada within its ceiling  |

#### Scenario: the graph named with FROM
- **GIVEN** a tenant with a comment activity
- **WHEN** Ada sends a query that reads `FROM` the comment activity graph
- **THEN** the answer is a bad query saying that the service names the dataset
