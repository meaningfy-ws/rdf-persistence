## MODIFIED Requirements

### Requirement: GraphQL writes aggregates as the HTTP API does

With writing switched on, the endpoint SHALL offer create, update and, for a class under a workflow,
move, for each concrete class a client may write over the HTTP API; with deleting switched on, delete.
Both are off by default. Each SHALL pass the checks of the HTTP API's write and store what it stores,
with one activity. A class the service writes itself SHALL have only its move, when it is under a
workflow.

#### Scenario: a write is the HTTP API's write
- **GIVEN** a librarian and two tenants with the same data, writes and deletes switched on
- **WHEN** the librarian does <operation> over the HTTP API in one and over GraphQL in the other
- **THEN** both tenants hold the same aggregates and the same kinds of activity

  Examples:
    | operation                                            |
    | a create of a book                                   |
    | a replace, as an update that names every slot        |
    | a move of a book to its next state                   |
    | a delete of a book                                   |
    | a delete of a shelf with its members                 |

#### Scenario: a caller with a right on one book only
- **GIVEN** a caller who may change one book of a library tenant and may not read the tenant
- **WHEN** the caller updates that book over GraphQL, and then another book
- **THEN** the first is changed as over the HTTP API, and the second is null with the problem the HTTP API answers

#### Scenario: a class the service writes itself
- **GIVEN** a model with a class only the service writes, under a workflow, and one under none
- **WHEN** the service starts with writes and deletes switched on
- **THEN** the schema has the move of the first and no other mutation for either class

#### Scenario: a move whose answer cannot be read
- **GIVEN** a book whose move is stored and whose read after the move fails
- **WHEN** the caller moves the book over GraphQL
- **THEN** the answer says the move is applied and carries the book's id and new version

#### Scenario: a move the HTTP API does not offer
- **GIVEN** a model with a class that has a workflow, below a class the HTTP API serves without one
- **WHEN** the service starts with writes switched on
- **THEN** the schema has no move for that class

## ADDED Requirements

### Requirement: GraphQL deletes a collection with its members

With deleting switched on, the delete of a collection class SHALL take `cascade`, which deletes the
collection's members as the HTTP API's `cascade=members` does, with the same check of each member.
The delete of a class that is no collection SHALL NOT take it.

#### Scenario: a shelf deleted with its books
- **GIVEN** a shelf with two books, deletes switched on
- **WHEN** a librarian deletes the shelf over GraphQL with `cascade`
- **THEN** the shelf and both books are gone, with the activities the HTTP API leaves

#### Scenario: a member the caller may not delete
- **GIVEN** a shelf whose books include one the caller may not delete
- **WHEN** the caller deletes the shelf with its members over GraphQL
- **THEN** nothing is deleted, and the field is null with the problem the HTTP API answers

### Requirement: An aggregate says what its caller may do

Every aggregate type SHALL have the fields `allowed_actions` and `held_roles`. For the same caller
and aggregate they SHALL equal the HTTP API's headers `Allowed-Actions` and `Held-Roles`. An
aggregate that selects either SHALL count once more in the request's budget of aggregates.

#### Scenario: the same actions as the headers
- **GIVEN** a book assigned to a caller whose role comes from the assignment
- **WHEN** the caller reads the book over the HTTP API and over GraphQL with both fields
- **THEN** the two fields hold the names the two headers hold

#### Scenario: the fields count in the budget
- **GIVEN** a budget of five aggregates
- **WHEN** a reader asks for three books with their allowed actions
- **THEN** two books answer them, and the third book's fields carry the refusal of the budget

#### Scenario: after a write in the same request
- **GIVEN** a book whose move changes what the caller may do
- **WHEN** one request moves the book and then asks its allowed actions in a second mutation
- **THEN** the second answers the actions the HTTP API's header holds after the move

### Requirement: GraphQL serves a file's document

A file class SHALL have an update behind the write switch and a delete behind the delete switch, each
the HTTP API's own, and no create. Its type SHALL have `content_url`, the HTTP API's address of the
file's content, which SHALL grant no access by itself. File content SHALL NOT travel over GraphQL.

#### Scenario: a file's document is changed and deleted
- **GIVEN** a stored scan, writes and deletes switched on
- **WHEN** a librarian updates its title over GraphQL, and then deletes it
- **THEN** after the update the content is unchanged, and after the delete the document and the content are gone, as over the HTTP API

#### Scenario: the address needs the caller's own right
- **GIVEN** the `content_url` of a scan
- **WHEN** it is fetched without a token
- **THEN** the HTTP API refuses it as it refuses any request without a token

### Requirement: GraphQL reads what hangs on an aggregate

The endpoint SHALL offer root query fields that take an aggregate's id and answer its history, moves
made, assignments made, referrers, collections, members and comments, each as the HTTP API's route
answers it: the same items, order, counts and refusals. An item that is an aggregate SHALL be read
through the access check of a followed reference and counted in the budget. No field SHALL show a
comment the HTTP API hides from the caller.

#### Scenario: the same lists as the HTTP API
- **GIVEN** two tenants with the same data, and a book that was moved, assigned and commented
- **WHEN** a reader asks both surfaces for <list> of the book
- **THEN** both answer the same items in the same order

  Examples:
    | list                         |
    | the history                  |
    | the moves made               |
    | the assignments made         |
    | what refers to it            |
    | the collections that hold it |
    | the comments                 |

#### Scenario: the members of a shelf, typed
- **GIVEN** a shelf that holds books and a magazine, one of them hidden from the caller
- **WHEN** the caller asks for the shelf's members with the title of each book
- **THEN** the members the HTTP API lists are answered with their own fields, and the hidden count is the HTTP API's

#### Scenario: a comment for another role
- **GIVEN** a comment on a book that only reviewers may see
- **WHEN** an author asks for the book's comments, its referrers and its history over GraphQL
- **THEN** no answer holds the comment's text, and the thread's total is the HTTP API's for that author

#### Scenario: a caller without the right
- **GIVEN** a book the caller may not read
- **WHEN** the caller asks for any of these lists of the book
- **THEN** the field is null with the problem the HTTP API answers

#### Scenario: an aggregate the HTTP API has no such list for
- **GIVEN** a book, which is no collection, and a comment
- **WHEN** a reader asks for the members of the book, and for the history of the comment
- **THEN** each field is null with the not-found problem the HTTP API answers at such an address

#### Scenario: a family the consumer declined
- **GIVEN** a service whose consumer declined the comment routes
- **WHEN** the schema is printed
- **THEN** it has no field to read comments and no mutation to comment

#### Scenario: ten lists in one request
- **GIVEN** a budget of twenty aggregates
- **WHEN** a reader asks for ten lists whose items are read as aggregates
- **THEN** at most twenty aggregates are read, and the rest carry the refusal of the budget

### Requirement: GraphQL writes comments and assignments

With writing switched on, the endpoint SHALL offer mutations to comment or reply, to set an
aggregate's assignees, and to take or drop it oneself, and a query field for who can be assigned.
Each SHALL pass the checks of the HTTP API's route and store what it stores. With writing switched
off the schema SHALL have none of the four mutations.

#### Scenario: a comment is the HTTP API's comment
- **GIVEN** two tenants with the same data, writes switched on
- **WHEN** a reviewer comments on a book for reviewers only, over the HTTP API in one and over GraphQL in the other
- **THEN** both tenants hold the same comment and the same kind of activity, and an author sees it in neither

#### Scenario: an assignment on an old version
- **GIVEN** a book changed since the caller read it
- **WHEN** the caller sets its assignees with the version it read
- **THEN** the field is null with the conflict the HTTP API answers, and the assignees are unchanged

#### Scenario: take and drop
- **GIVEN** a book under a workflow with assignees
- **WHEN** an editor takes the book over GraphQL, and then drops it
- **THEN** the book's assignees and its assignment records are those the HTTP API leaves

#### Scenario: a deployment that does not write
- **GIVEN** a service with GraphQL on and its writes off
- **WHEN** the schema is printed
- **THEN** it has no mutation to comment, assign, take or drop

#### Scenario: who can be assigned
- **GIVEN** a caller who may not read the tenant
- **WHEN** the caller asks who can be assigned
- **THEN** the field is null with the problem the HTTP API answers

### Requirement: A refused mutation in too large an answer keeps its problem without the detail

When the answer of a mutation is over its maximum size, each refused field SHALL be null with an error
that holds only the fixed parts of its problem, its status among them, and says that the detail was
left out. Of what the client sent, such an error SHALL repeat only the field's name in the answer.

#### Scenario: refused comments with too large an answer
- **GIVEN** a caller whose GraphQL answers hold at most 1000 bytes
- **WHEN** one request sends comments that are refused, one of them with a problem longer than that
- **THEN** the answer holds at most 1000 bytes, and each field is null with the status of its problem and no detail

### Requirement: GraphQL has no field for what the service records about an aggregate

The type of an aggregate SHALL have no field for a slot the service writes about the aggregate's graph,
such as when and by whom it was created, except its `version`: the HTTP API's document has none of them.
A slot of the model's own SHALL keep its field, whatever its name. A page SHALL still be ordered by the
times of creation and last change, as the HTTP API's listing is.

#### Scenario: the fields that had no value
- **GIVEN** a model with a class that carries the service's records, and one with slots of its own named `created`, `modified`, `creator` and `contributor`
- **WHEN** the schema is built
- **THEN** the type of the first class has none of the four fields, and the type of the second has all four

### Requirement: GraphQL looks up and searches across classes

The endpoint SHALL offer a lookup by label and a full-text search across classes, with the HTTP API's
arguments, bounds, hits and order. A hit SHALL lead to a typed aggregate, read through the access
check of a followed reference and counted in the budget.

#### Scenario: the same hits as the HTTP API
- **GIVEN** two tenants with the same books and authors
- **WHEN** a reader searches both surfaces for a word
- **THEN** both answer the same hits in the same order

#### Scenario: a hit read as its aggregate
- **GIVEN** a book that matches a word
- **WHEN** a reader searches for the word and selects the book's title on the hit
- **THEN** the answer holds the title, and the book counts in the budget

#### Scenario: a text the HTTP API refuses
- **GIVEN** a search text longer than the HTTP API takes
- **WHEN** a reader sends it over GraphQL
- **THEN** the field is null with the problem the HTTP API answers

### Requirement: The service publishes a JSON-LD context for the GraphQL names

With GraphQL on, the service SHALL serve one public JSON-LD context for the field and type names of
the model's types. An object of an answer that selects the type name, and the `id` where its type has
one, on itself and on each object in it, read with that context, SHALL give only triples that the
HTTP API's JSON-LD read of its aggregate holds. This SHALL hold for stored values that their slots
allow, in a model that gives no class and no field the name of a prefix. No answer changes.

#### Scenario: an aggregate of an answer read as RDF
- **GIVEN** a book read over GraphQL with its id, its type name, a field whose name is mapped and a title in a language
- **WHEN** the object is read with the published context by a JSON-LD processor
- **THEN** every triple it gives is a triple of the HTTP API's JSON-LD read of the book

#### Scenario: two classes with a field of one name
- **GIVEN** a model where two classes name a field alike and mean two properties
- **WHEN** an object of each is read with its type name and the published context
- **THEN** each gives the property of its own class

#### Scenario: GraphQL switched off
- **GIVEN** a service with GraphQL off
- **WHEN** the context's address is fetched
- **THEN** it is not found
