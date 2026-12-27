## MODIFIED Requirements

### Requirement: GraphQL bounds what a request costs

The endpoint SHALL refuse a request body over its size, a query nested deeper, asking more root
fields or carrying more `contains` texts than its maximum, and any read past the most aggregates one
request may read; a page SHALL be bounded as the HTTP API's listing is. Introspection SHALL be
answered for a verified caller whatever the depth bound. An unexpected error SHALL be answered as an
internal error, never with its text.

#### Scenario: a limit
- **GIVEN** a reader of a library tenant with GraphQL switched on and <setting>
- **WHEN** the reader sends <query>
- **THEN** the response is <answer>

  Examples:
    | setting                        | query                                       | answer                                 |
    | a depth of 4                   | a query nested 5 deep                       | an error and no data                   |
    | a depth of 4                   | the standard introspection query            | the schema                             |
    | at most 10 root fields         | 11 aliased pages of books                   | an error and no data, nothing read     |
    | at most 50 contains texts      | 2 aliased pages of books with 26 texts each | an error and no data, nothing read     |
    | at most 2 aggregates           | a page of 2 books with each author          | the third aggregate null, a bad query  |
    | the listing's largest page     | a page larger than it                       | the page null, a bad query             |

#### Scenario: a filter value that tries an injection
- **GIVEN** a reader of a library tenant
- **WHEN** the reader pages books with a title filter whose value closes the string and adds a pattern
- **THEN** the page is empty and no other statement runs

## ADDED Requirements

### Requirement: GraphQL bounds the size of an answer

The endpoint SHALL refuse a query whose answer is over its maximum size, as gated SPARQL refuses one.
A mutation that was applied SHALL be answered as applied whatever the size of the answer: with its
identifier and version, and an error that says so. A subscription SHALL answer a message over the
size with the problem in place of the change, and go on.

#### Scenario: a query with too large an answer
- **GIVEN** a reader of a library tenant whose GraphQL answers hold at most 1000 bytes
- **WHEN** the reader asks for a longer title of a book, or for a short one under many names
- **THEN** the answer is a bad query, with no data

#### Scenario: an applied mutation with too large an answer
- **GIVEN** a librarian of a library tenant whose GraphQL answers hold at most 1000 bytes
- **WHEN** the librarian creates a book with a longer title and asks for that title
- **THEN** the book is stored, and the answer holds its identifier and version, with an error that says it is applied

#### Scenario: a change too large for a message
- **GIVEN** a reader subscribed to the titles of the books of a library tenant whose messages hold at most 1000 bytes
- **WHEN** a book gets a longer title, and then a short one
- **THEN** the first message holds the problem and the identifier of its activity, and the second holds the short title
