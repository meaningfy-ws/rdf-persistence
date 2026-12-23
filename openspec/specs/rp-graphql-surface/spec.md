# rp-graphql-surface Specification

## Purpose

Let a client read a tenant's aggregates and the ones they refer to in one request, with the HTTP
API's access check.

## Requirements

### Requirement: A read-only GraphQL endpoint serves the schema's aggregates

A service MAY serve, per tenant, a GraphQL endpoint, off by default. On, its types SHALL be built at
start-up from the schema: a type per served class with the plain JSON field names, owned parts
nested, a reference typed as its target. It SHALL answer one aggregate by IRI and a page of a class
with the HTTP API's listing filters, and SHALL accept no mutation or subscription. A name GraphQL
cannot carry SHALL stop the start-up, naming the class and slot.

#### Scenario: a nested read in one query
- **GIVEN** a library tenant with a book that has chapters and an author, and GraphQL switched on
- **WHEN** a reader queries the book with its chapters and its author's name
- **THEN** the response holds the book, its chapters and the author's name, equal to what the HTTP API returns for the book and the author

#### Scenario: a page with filters
- **GIVEN** a library tenant with books whose titles differ
- **WHEN** a reader queries a page of books whose title contains a word, two at a time
- **THEN** the page holds the same books, in the same order, with the same total as the HTTP API's listing with the same filter

#### Scenario: a mutation is refused
- **GIVEN** the GraphQL endpoint of a library tenant
- **WHEN** a librarian sends a mutation
- **THEN** the response holds an error and no data, and no aggregate changes

#### Scenario: adding a class adds its type
- **GIVEN** a schema with one more served class than before
- **WHEN** the service starts with GraphQL switched on
- **THEN** the endpoint serves a type and two query fields for that class

### Requirement: GraphQL reads pass the same access check as the HTTP API

Every aggregate in a GraphQL response, a root, a page item or a followed reference, SHALL be read
through the caller's checked session. An aggregate the caller may not read SHALL be `null` with an
error carrying the problem the HTTP API answers for reading it, and the rest of the response SHALL
stand. A tenant hidden from the caller SHALL be answered as for an absent tenant.

#### Scenario: a prohibited book
- **GIVEN** a reader with a Prohibition of `read` on one book
- **WHEN** the reader queries all books of the tenant, and then that book by its IRI
- **THEN** the page omits that book, and the read by IRI is `null` with the problem the HTTP API answers for it

#### Scenario: a hidden reference
- **GIVEN** a reader who may read a book but has a Prohibition of `read` on its author
- **WHEN** the reader queries the book with its author
- **THEN** the book is answered, the author is `null`, and the error names the author's path

#### Scenario: a hidden tenant
- **GIVEN** an outsider with no grant in a tenant
- **WHEN** the outsider sends any query to that tenant's endpoint
- **THEN** the answer is not found, as for an absent tenant

#### Scenario: the same books as the HTTP API
- **GIVEN** an editor with a Prohibition of `read` on one of three books
- **WHEN** the editor lists the books over the HTTP API and pages them over GraphQL
- **THEN** both name the same two books

### Requirement: GraphQL bounds what a request costs

The endpoint SHALL refuse a request body over its size, a query nested deeper than its maximum
depth or asking more root fields than its maximum, and any read past the most aggregates one request may read; a page SHALL be bounded as the
HTTP API's listing is. Introspection SHALL be answered for a verified caller whatever the depth
bound. An unexpected error SHALL be answered as an internal error, never with its text.

#### Scenario: a limit
- **GIVEN** a reader of a library tenant with GraphQL switched on and <setting>
- **WHEN** the reader sends <query>
- **THEN** the response is <answer>

  Examples:
    | setting                        | query                                       | answer                                 |
    | a depth of 4                   | a query nested 5 deep                       | an error and no data                   |
    | a depth of 4                   | the standard introspection query            | the schema                             |
    | at most 10 root fields         | 11 aliased pages of books                   | an error and no data, nothing read     |
    | at most 2 aggregates           | a page of 2 books with each author          | the third aggregate null, a bad query  |
    | the listing's largest page     | a page larger than it                       | the page null, a bad query             |

#### Scenario: a filter value that tries an injection
- **GIVEN** a reader of a library tenant
- **WHEN** the reader pages books with a title filter whose value closes the string and adds a pattern
- **THEN** the page is empty and no other statement runs
