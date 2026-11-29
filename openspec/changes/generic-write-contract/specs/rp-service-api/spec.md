## ADDED Requirements

### Requirement: A read body goes back unchanged

For every aggregate class written by clients, and for the tenant root, the JSON body a read
answers SHALL be accepted unchanged by the generic replace with the read's `ETag` in `If-Match`,
and as the body of a `PUT` operation of a batch: its `id`, its `type` and the `id` and `type` of
its parts included. `type` SHALL stay writable: a write may name the route's class or one of its
subclasses, by the name or the IRI a read gives, and any other `type` SHALL answer 422
`invalid-body`. The generated class of an aggregate SHALL validate the body a read of that class
answers: a top-level `type` equal to the class's name SHALL be accepted and dropped, and any
other `type` SHALL be refused, unless the class has a field of its own named or aliased `type`.

#### Scenario: a book goes back as it was read
- **GIVEN** a book with a chapter and a note, read as JSON with its `ETag`
- **WHEN** the client replaces the book with the same body and that `ETag`
- **THEN** the answer is 200 and the book describes the same triples as before

#### Scenario: every class written by clients
- **WHEN** each aggregate class written by clients is read and replaced with the body it was read as
- **THEN** every replace answers 200

#### Scenario: the tenant root
- **WHEN** the tenant root is read and replaced with the body it was read as
- **THEN** the answer is 200

#### Scenario: in a batch
- **WHEN** a book's read body is sent as the body of a batch `PUT` operation with its version
- **THEN** the answer is 200 with one result of status 200

#### Scenario: a type of another class
- **WHEN** a client replaces a book with a body whose `type` names `Author`
- **THEN** the answer is 422 `invalid-body` and the book is unchanged

#### Scenario: the generated class takes a read body
- **GIVEN** the body a read of a book answered
- **WHEN** it is validated as the generated `Book`
- **THEN** it gives a `Book`, and validating it as the generated `Author` is refused

### Requirement: A consumer derives slots on the generic writes

`install_service` and `ServiceKit` SHALL take optional write transformers: a mapping from a schema
class name to rules, each called as `(old, body, principal, reader)` and either a plain function or
a coroutine function, where `old` is the stored aggregate as its generated class (`None` on a
create), `body` a copy of the plain JSON body, and `reader` the reader aggregate validators get.
The rules of a class SHALL run on the generic create and replace of an aggregate of that class or
of a class derived from it, and on a batch create or replace of one, after the permission and
version checks and before the body is parsed and validated, most general class first. A rule
SHALL return `None` or a mapping of slot names to JSON values, which SHALL be set on the body,
overwriting what the client sent; the shapes, the write guards and the aggregate validators SHALL
then judge the result. The reader SHALL answer as the writer may read, and its reads SHALL NOT be
relied on at the commit. A rule that raises `InvalidBody` SHALL refuse the write with 422, and a
`RuleRefusal` with the consumer's problem; any other error, a result that is neither `None` nor a
mapping, or a key that is not a slot of the class a client may write SHALL answer 500, naming the
rule. Nothing SHALL be written when a rule refuses. The create and replace of a class with write
transformers SHALL take JSON and JSON-LD bodies, as every class's do. A JSON-LD body SHALL first be
refused as the parse of a JSON-LD body refuses it, else read as the plain JSON body a JSON read of
it would answer, without the IRIs the read minted; the rules SHALL get that plain JSON body, and the
result SHALL be stored as the same body sent as JSON would be. Start-up SHALL refuse a class name
that is not an aggregate root or a parent of one, the tenant root, or a class no generic route
writes, naming it. Without write transformers, writes SHALL behave as before.

#### Scenario: a required slot the client does not send
- **GIVEN** a transformer for `Book` that derives the label from the author the book names
- **WHEN** a client creates a book without a label, naming an author it may read
- **THEN** the answer is 201 and the book is stored with the derived label

#### Scenario: the transformer overwrites the client's value
- **GIVEN** the same transformer
- **WHEN** a client creates a book with a label of its own
- **THEN** the book is stored with the derived label

#### Scenario: a replace gets the stored aggregate
- **GIVEN** the same transformer and a stored book
- **WHEN** a client replaces the book, at its version, with a new author
- **THEN** the transformer gets the stored book, and the label is derived from the new author

#### Scenario: in a batch
- **GIVEN** the same transformer
- **WHEN** a client creates two books in one batch, neither with a label
- **THEN** the answer is 200 and both books are stored with their derived labels

#### Scenario: an author the writer may not read
- **GIVEN** the same transformer, and an author the writer may not read
- **WHEN** the writer creates a book naming that author, without a label
- **THEN** the reader answers no author, nothing is derived, and the answer is 422 `invalid-body`

#### Scenario: a transformer refuses
- **GIVEN** a transformer for `Book` that raises `InvalidBody` with "no author"
- **WHEN** a client creates a book
- **THEN** the answer is 422 with "no author", and nothing is written

#### Scenario: a transformer sets a slot the class does not have
- **GIVEN** a transformer for `Book` that returns a key that is no slot of `Book`
- **WHEN** a client creates a book
- **THEN** the answer is 500 `internal-error`, and nothing is written

#### Scenario: a JSON-LD body is derived as its JSON
- **GIVEN** the transformer that derives the label from the author
- **WHEN** a client creates a book as JSON-LD, with a chapter and without a label, naming an author
  it may read
- **THEN** the transformer gets the plain JSON body, without the IRIs the read minted, the answer
  is 201, and the book is stored with the derived label and the same triples as the same book sent
  as JSON, part IRIs aside

#### Scenario: a JSON-LD replace keeps its named parts
- **GIVEN** the same transformer and a stored book with a chapter
- **WHEN** a client replaces the book as JSON-LD, at its version, naming the chapter's IRI
- **THEN** the transformer gets a body whose chapter keeps that IRI, and the chapter keeps its IRI

#### Scenario: a JSON-LD body the parse refuses
- **GIVEN** the same transformer
- **WHEN** a client creates a book as JSON-LD with a second node that is no part of the book
- **THEN** the answer is 422 `invalid-body`, the transformer is not called, and nothing is written

#### Scenario: a JSON-LD batch operation of a transformed class
- **GIVEN** the same transformer
- **WHEN** a client creates a book in a batch whose operation carries a JSON-LD body without a label
- **THEN** the answer is 200 and the book is stored with the derived label

#### Scenario: a class no generic route writes
- **GIVEN** write transformers registered for the tenant root, or for a class written by the service
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

### Requirement: A batch operation carries a JSON-LD body

A create or a replace operation of a batch SHALL take an optional `content_type`,
`application/json` (when absent) or `application/ld+json`, for every class the batch writes. A
JSON-LD operation body SHALL be read as the single route of its class reads a JSON-LD body: refused
as that route refuses it, read as its plain JSON for a class with write transformers, and then
checked by the shapes, the write guards and the aggregate validators. A refused operation SHALL
refuse the whole batch with the problem its own route would answer and its `Operation-Index`, and
nothing SHALL be written. A `content_type` with any other value SHALL answer 422 `invalid-body`
without `Operation-Index`; a `DELETE` with a `content_type` SHALL answer 422 `invalid-body` with
its `Operation-Index`. The OpenAPI document SHALL show `content_type` and its two values.

#### Scenario: JSON-LD and JSON operations in one batch
- **WHEN** a client sends one batch creating an author as JSON-LD and replacing a shelf as JSON
- **THEN** the answer is 200 with two results, and the author is stored with the triples the same
  author sent to its own route as JSON-LD would have

#### Scenario: a JSON-LD replace in a batch
- **GIVEN** a stored book with a chapter
- **WHEN** a client replaces it in a batch with a JSON-LD body naming the chapter, at its version
- **THEN** the answer is 200 and the chapter keeps its IRI

#### Scenario: a malformed JSON-LD operation refuses the batch
- **WHEN** a client sends a batch of two creates, the second a JSON-LD body with a remote `@context`
- **THEN** the answer is 422 `invalid-body` with `Operation-Index` 1, and nothing is created

#### Scenario: an unknown content type
- **WHEN** a client sends a batch whose operation has `content_type` `text/turtle`
- **THEN** the answer is 422 `invalid-body` without `Operation-Index`, and nothing is written
