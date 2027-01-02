# rp-sparql-surface Specification

## Purpose

Let a caller who may read a whole tenant query it in SPARQL, without reaching anything the HTTP API
hides, a comment or a comment activity.

## Requirements

### Requirement: A gated SPARQL endpoint answers from the graphs the caller may read

A service MAY serve, per tenant, a read-only SPARQL endpoint, off by default. On, it SHALL run a
query on that tenant's data only, over the own graph of each aggregate of a served class that the
policy does not hide from the caller, and the activity records only when nothing is hidden. The
dataset SHALL never hold the registry, the tenant's own record or another tenant's data, and SHALL
always be restricted: a caller who may read no aggregate SHALL get an empty answer.

#### Scenario: an editor queries every book
- **GIVEN** a library tenant with three books and gated SPARQL switched on
- **WHEN** an editor of the tenant asks for the title of every book
- **THEN** the answer holds the three titles

#### Scenario: a hidden book is not in the dataset
- **GIVEN** an editor with a Prohibition of `read` on one book
- **WHEN** the editor asks for the title of every book, and then for the statements of that book's graph by its name
- **THEN** the first answer holds the two other titles and the second holds nothing

#### Scenario: a second graph listed for a book
- **GIVEN** a tenant whose registry lists a second graph for a book, brought by an import
- **WHEN** the dataset is built for an editor who may read the book, and for one from whom it is hidden
- **THEN** neither dataset holds the second graph

#### Scenario: the audit while nothing is hidden
- **GIVEN** an editor from whom nothing is hidden
- **WHEN** the editor asks who carried out each recorded activity
- **THEN** the answer names the users of the tenant's activities

#### Scenario: the audit while a book is hidden
- **GIVEN** an editor with a Prohibition of `read` on one book
- **WHEN** the editor asks who carried out each recorded activity
- **THEN** the answer holds nothing

#### Scenario: comments stay with their audience
- **GIVEN** an editor of a tenant where a librarian left a comment for librarians only on a book
- **WHEN** the editor asks for the text of every statement whose predicate is the comment's body
- **THEN** the answer holds nothing

#### Scenario: the surface is off
- **GIVEN** a service whose gated SPARQL is not switched on
- **WHEN** an editor sends a query
- **THEN** the answer is not found

### Requirement: Gated SPARQL admits only a caller who may read the whole tenant

The endpoint SHALL answer only a verified caller whom the access policy lets read the tenant
itself, through the same check as the HTTP API, an agent within its ceiling included. A caller the
tenant is hidden from SHALL be answered as for an absent tenant; a caller who may read only some
aggregates (to whom the gate shows no tenant) SHALL be answered as for an absent tenant, and a
caller whose reads the policy restricts to some properties SHALL be refused.

#### Scenario: who is admitted
- **GIVEN** gated SPARQL switched on
- **WHEN** <caller> sends a query
- **THEN** the answer is <answer>

  Examples:
    | caller                                      | answer       |
    | a caller without a token                    | unauthorised |
    | an outsider with no grant                   | not found    |
    | a reader granted one book only              | not found    |
    | an agent the policy does not name           | forbidden    |
    | an editor of the tenant                     | the results  |

### Requirement: Gated SPARQL runs only a checked subset of queries

The endpoint SHALL run only `SELECT`, `ASK` and `CONSTRUCT`, sending the store only the query it
writes from what it checked. It SHALL refuse as a bad query, before the store, naming the reason: an
update, `DESCRIBE`, a named dataset, `SERVICE`, a variable or negated predicate, a path that may
match zero steps, a predicate it does not serve, a store extension's IRI, `BASE`, a function but an
XSD cast, and what it cannot check.

#### Scenario: a refused query
- **GIVEN** an editor of a tenant with gated SPARQL switched on
- **WHEN** the editor sends <query>
- **THEN** the answer is a bad query naming <reason>

  Examples:
    | query                                        | reason                          |
    | an insertion of data                         | only queries are run            |
    | a description of a book                     | DESCRIBE is not run             |
    | a query reading from a named graph it names  | the service names the dataset   |
    | a query calling a remote service             | SERVICE is not run              |
    | every statement of every subject             | a predicate must be an IRI      |
    | the storage key of a stored file             | the predicate is not served     |
    | the members of a container                   | a store extension               |
    | a query naming the store's union graph       | a store extension               |
    | a path of zero or more steps                 | a path that may match zero steps |
    | a query declaring a base IRI                 | BASE is not accepted            |

#### Scenario: an injection in a filter value stays a value
- **GIVEN** an editor of a tenant with gated SPARQL switched on
- **WHEN** the editor queries for a title equal to a text that closes the string and adds a pattern
- **THEN** the answer holds no row and nothing else runs

### Requirement: Gated SPARQL bounds what a query costs

The endpoint SHALL refuse, as the settings bound them: a query text over its size, a dataset of
more graphs than its maximum, a query that runs past its time, an answer past its size, and a query
beyond the number running at once, each with the problem of the HTTP API that names the limit.

#### Scenario: a limit
- **GIVEN** an editor of a tenant with gated SPARQL switched on and <setting>
- **WHEN** the editor sends <query>
- **THEN** the answer is <answer>

  Examples:
    | setting                          | query                             | answer                       |
    | a query size of 100 bytes        | a query of 200 bytes              | payload too large            |
    | at most 2 graphs                 | any query on a tenant of 3 books  | a bad query naming 2         |
    | an answer size of 100 bytes      | a construction of every book      | a bad query naming 100 bytes |
    | one query at a time              | a second query while one runs     | service unavailable          |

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

### Requirement: Gated SPARQL offers no comment activity

Comment activities SHALL be kept in a graph of their own, the comment activity graph
(`rp-messages`), which gated SPARQL SHALL NOT offer: it SHALL be in no caller's dataset. Of a
commit that changed both a comment and something else, a query that reaches the activity records
SHALL find the record without the comment's part. This SHALL hold whatever the class of the comment.
The activity of an aggregate with no class SHALL NOT be offered either; its history and the event
stream keep it.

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

#### Scenario: a command that names a comment of an earlier commit
- **GIVEN** a command that names a comment stored before has replaced a book
- **WHEN** Rita asks for every recorded activity
- **THEN** the answer holds the change of the book and no comment's IRI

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
