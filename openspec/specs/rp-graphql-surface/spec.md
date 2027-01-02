# rp-graphql-surface Specification

## Purpose

Let a client find and read a tenant's aggregates, the ones they refer to and what hangs on them
(history, comments, assignments, collections) in one request, change them and discuss and hand over
work where the deployment allows it, and follow their changes, with the HTTP API's checks and refusals.

## Requirements

### Requirement: A GraphQL endpoint serves the schema's aggregates

A service MAY serve, per tenant, a GraphQL endpoint, off by default. On, its types SHALL be built at
start-up from the schema: a type per served class with the plain JSON field names, owned parts
nested, a reference typed as its target. It SHALL answer one aggregate by IRI, and a page of a class
with every condition, order, cursor and refusal of the HTTP API's listing. Mutations SHALL need a
setting of their own.

#### Scenario: a nested read in one query
- **GIVEN** a library tenant with a book that has chapters and an author, and GraphQL switched on
- **WHEN** a reader queries the book with its chapters and its author's name
- **THEN** the response holds the book, its chapters and the author's name, equal to what the HTTP API returns for the book and the author

#### Scenario: a page with filters
- **GIVEN** a library tenant with books whose titles differ
- **WHEN** a reader queries a page of books whose title contains a word, two at a time
- **THEN** the page holds the same books, in the same order, with the same total as the HTTP API's listing with the same filter

#### Scenario: a mutation is refused
- **GIVEN** the GraphQL endpoint of a library tenant, its writes not switched on
- **WHEN** a librarian sends a mutation
- **THEN** the response holds an error and no data, and no aggregate changes

#### Scenario: adding a class adds its type
- **GIVEN** a schema with one more served class than before
- **WHEN** the service starts with GraphQL switched on
- **THEN** the endpoint serves a type and two query fields for that class

#### Scenario: a cursor walk while the data changes
- **GIVEN** a library tenant with five books, read two at a time by the page's cursor
- **WHEN** a book already read is deleted between two pages
- **THEN** each of the other books is on exactly one page

#### Scenario: a condition the listing refuses
- **GIVEN** a reader of a library tenant
- **WHEN** the reader sends a page whose condition the HTTP API's listing refuses
- **THEN** the page is null, with the problem the HTTP API answers

#### Scenario: an empty list of values
- **GIVEN** a reader of a library tenant with books
- **WHEN** the reader pages books whose title is in an empty list
- **THEN** the page is null, with a bad query, and no book is answered

#### Scenario: an item deleted under its page
- **GIVEN** a page of three books being read
- **WHEN** one of them is deleted before its version is read
- **THEN** the page answers the other two

#### Scenario: an item written under its page
- **GIVEN** a page of books being read
- **WHEN** one of them is written after the page read its document
- **THEN** the item's version is the version of the document the page answers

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

### Requirement: A parent class is served with each item's own fields

A class with a concrete class below it SHALL be served as an interface that the concrete classes
implement, and each aggregate or owned part SHALL be answered as its own class, with the fields the
HTTP API answers for it. A concrete parent class SHALL keep its name for its own type.

#### Scenario: a page of mixed classes
- **GIVEN** a library tenant with a magazine and a special issue that has a theme
- **WHEN** a reader pages the magazines and asks for the theme of the special issues
- **THEN** both items are on the page, each with its class name, and the special issue with its theme

#### Scenario: owned parts of two classes
- **GIVEN** a book published in a print format and a digital format
- **WHEN** a reader queries the book's formats, with the pages of the one and the file size of the other
- **THEN** each format is answered with its own field

### Requirement: The model can state a GraphQL name

A hyphen in a model name SHALL be served as an underscore, and a name the model states for GraphQL
SHALL be served as stated. A name GraphQL cannot carry, or that two types or two fields would share,
SHALL stop the start-up, naming the class or slot and how to state another name.

#### Scenario: a name with a hyphen
- **GIVEN** a model with a slot whose name has a hyphen
- **WHEN** a reader queries it with an underscore in its place
- **THEN** the response holds the value the HTTP API answers for that slot, whose JSON key also has an
  underscore

#### Scenario: a clash stops the start-up
- **GIVEN** a model with two slots of a class that would have one GraphQL name
- **WHEN** the service starts with GraphQL switched on
- **THEN** it stops, naming both slots and the annotation that states another name

### Requirement: GraphQL writes aggregates as the HTTP API does

With writing switched on, the endpoint SHALL offer create, update and, for a class under a workflow,
move, for each concrete class a client may write over the HTTP API; with deleting switched on, delete.
Both are off by default; with either on, a request body may be as large as the HTTP API's.
Each SHALL pass the checks of the HTTP API's write and store what it stores, with one activity. A
class the service writes itself SHALL have only its move, when it is under a workflow.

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

### Requirement: A refused mutation carries the HTTP API's problem

A refused mutation SHALL be `null` with an error carrying the problem the HTTP API answers, and
SHALL change nothing. The mutations of a request SHALL run in order, each committed alone, so the
others stand. What the input types refuse SHALL be refused before anything runs.

#### Scenario: a refusal is the HTTP API's refusal
- **GIVEN** a library tenant with writes and deletes switched on
- **WHEN** <caller> sends <write> over the HTTP API and over GraphQL
- **THEN** both answer the same problem, and nothing changes

  Examples:
    | caller      | write                                   |
    | a librarian | a create that breaks a shape            |
    | a librarian | an update on an outdated version        |
    | a librarian | a move on an outdated version           |
    | a librarian | a delete of an author a book refers to  |
    | a reader    | an update of a book                     |

#### Scenario: one refused mutation beside one that succeeds
- **GIVEN** a librarian and a book read at an outdated version
- **WHEN** the librarian updates that book and creates another in one request
- **THEN** the update is null with a conflict, and the other book is stored and answered

### Requirement: An update changes only what it names

An update SHALL take the version the client read, change the slots it names, clear a slot named with
`null` and leave every other slot as the HTTP API's replace of the read document would. An owned part or a list SHALL be replaced whole. A slot
the caller may not read SHALL be kept, and naming it SHALL be refused alike whether or not it holds a
value.

#### Scenario: only the title changes
- **GIVEN** a book with a title, an ISBN and an author
- **WHEN** a librarian updates its title and sets its ISBN to null
- **THEN** the book has the new title, no ISBN and the same author

#### Scenario: a hidden value is kept
- **GIVEN** a book with a value in a slot the editor may not read
- **WHEN** the editor updates the title
- **THEN** the hidden value is as before, and the answer does not mention it

#### Scenario: naming a hidden slot
- **GIVEN** two books, one with a value in a slot the editor may not read and one without
- **WHEN** the editor names that slot in an update of each
- **THEN** both are refused with the same problem, and nothing changes

#### Scenario: a version newer than the one merged
- **GIVEN** an update that has read a book, which another writer then changes
- **WHEN** the update carries the version that writer made
- **THEN** it is refused with a conflict, and the other writer's change stands

### Requirement: GraphQL stores no document too large for the HTTP API

An update or a create SHALL be refused with the HTTP API's problem for a body that is too large, which
names the limit, when its document is larger than the largest body the HTTP API takes. The size SHALL be
that of the compact JSON a client would send to the HTTP API for the same change: for an update, the
document as the caller reads it there, without the root's `id` and `type`, with the change made. An
update on an outdated version SHALL be a conflict, whatever the size.

#### Scenario: a document grown past the limit
- **GIVEN** a book whose document is under the limit
- **WHEN** an update with a small request would make the document one byte larger than the limit
- **THEN** it is refused as the HTTP API refuses the whole document, and nothing is stored

#### Scenario: a document brought back under the limit
- **GIVEN** a stored book whose document is over the limit
- **WHEN** one update leaves it over the limit, and the next brings it under
- **THEN** the first is refused, and the second is stored

#### Scenario: a document the HTTP API cannot read
- **GIVEN** a stored book under the limit whose format is stored only as the abstract class, so that no
  plain JSON read answers it
- **WHEN** one update changes its title, and the next drops its formats
- **THEN** the first is refused with the problem that names the classes to choose from, and the second
  is stored

#### Scenario: a create that repeats a variable
- **GIVEN** a create that uses one variable for two slots
- **WHEN** the request is under the limit and the document it makes is over it
- **THEN** it is refused, and nothing is stored

### Requirement: A client follows a tenant's changes over GraphQL

The endpoint SHALL answer a subscription over server-sent events, one message per activity, with each
changed aggregate the caller may read at that moment. Access SHALL be read again for each message. A
lost right SHALL end the subscription with the problem; the end of the connection's lifetime SHALL
close it without completing it, so that the client connects again. A client that names the last
message it had SHALL get what it missed, or be told that it cannot.

#### Scenario: a change arrives with its aggregate
- **GIVEN** a reader subscribed to a library tenant's changes, asking for the titles of books
- **WHEN** a librarian creates a book
- **THEN** the reader receives one message with the change and the book's title

#### Scenario: the same changes as the event stream
- **GIVEN** a reader with a Prohibition of `read` on one of two books
- **WHEN** both books change
- **THEN** the subscription and the HTTP API's event stream name the same activities and the same book

#### Scenario: access lost while subscribed
- **GIVEN** a reader subscribed to a library tenant's changes
- **WHEN** the reader's grant is removed and a book changes
- **THEN** no message names the book, and the subscription completes with the problem

#### Scenario: a subscription without server-sent events
- **GIVEN** a reader of a library tenant
- **WHEN** the reader sends a subscription and accepts JSON only
- **THEN** the answer is not acceptable

#### Scenario: a client comes back
- **GIVEN** a reader whose subscription closed at the end of its lifetime
- **WHEN** the reader subscribes again, naming the last message it had
- **THEN** it receives the changes made since, each once

### Requirement: A command prints the GraphQL schema

The toolkit SHALL offer a command that writes the schema a service serves, in GraphQL's schema
language, without serving it. The same service SHALL give the same text.

#### Scenario: the printed schema is the served one
- **GIVEN** a service with GraphQL writes switched on
- **WHEN** a developer runs the command on it
- **THEN** the text is the schema the endpoint answers to introspection, mutations included

#### Scenario: a service that does not import
- **GIVEN** a module that fails to import
- **WHEN** a developer runs the command on it
- **THEN** it exits 1 with one line that says why, and writes no file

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

### Requirement: An applied mutation is answered as applied

A mutation that was applied SHALL be answered as applied when its answer cannot be made: with its
identifier and version, and an error that says so and nothing of the cause. This holds once the store
has given back what it holds; until then a failure MAY be answered as an error. A mutation that was
not applied SHALL NOT be answered as applied, also beside one that was.

#### Scenario: an applied mutation whose answer fails
- **GIVEN** a librarian of a library tenant, and a service that fails to make the answer of a book
- **WHEN** the librarian creates a book
- **THEN** the book is stored once, and the answer holds its identifier and version, with an error that says it is applied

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
The update's input SHALL have no field for a filled slot (`rp_derived`) and the update SHALL keep its
stored value; an input left with no field SHALL give no update.

#### Scenario: a file's document is changed and deleted
- **GIVEN** a stored scan, writes and deletes switched on
- **WHEN** a librarian updates its title over GraphQL, and then deletes it
- **THEN** after the update the content is unchanged, and after the delete the document and the content are gone, as over the HTTP API

#### Scenario: the address needs the caller's own right
- **GIVEN** the `content_url` of a scan
- **WHEN** it is fetched without a token
- **THEN** the HTTP API refuses it as it refuses any request without a token

#### Scenario: a filled slot is not in the update
- **GIVEN** a file class that names `description` as filled, and a stored file of it
- **WHEN** a librarian updates its label over GraphQL
- **THEN** the update's input has no field `description`, and the answer holds the new label and the stored description

#### Scenario: a file class with only filled slots
- **GIVEN** a file class whose every slot a client could send is filled
- **WHEN** the schema is built
- **THEN** it has the class's delete and no update for it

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
the model's types. An object of an answer, read with it, SHALL give only triples that the HTTP API's
JSON-LD read of its aggregate holds, when it and each object in it select the type name, and the `id`
where their type has one. This SHALL hold for stored values that their slots allow, where no class or
field has the name of a prefix and the answer has no alias. No answer changes.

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
