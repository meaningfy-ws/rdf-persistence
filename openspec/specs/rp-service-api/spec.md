# rp-service-api Specification

## Purpose
The HTTP service a consumer installs: one generic router for every aggregate type, plain JSON with JSON-LD and RDF on request, versioned writes, filtered and paged listings, a published contract, and the hooks a consumer uses to enforce its own rules.

## Requirements

### Requirement: One generic router serves every aggregate type

The router SHALL serve `/{tenant_segment}/{t}/{rp_path}` (list, create) and
`/{tenant_segment}/{t}/{rp_path}/{id}` (read, replace, delete) for every aggregate root of the
application schema, read at run time, with no generated routes and no generated Python classes on
this path; for a service-written root (annotated `rp_writes: service`, or mixing in `StoredFile`)
it SHALL serve only the list and the read. It SHALL mint the IRI on create and refuse a client-sent
one. Bodies SHALL be validated with the generated shapes.

#### Scenario: a new class in the model
- **WHEN** the toy schema gains an aggregate root `Shelf` with `rp_path: shelves` and the
  application restarts
- **THEN** `/libraries/{t}/shelves` serves it with no code added

### Requirement: Plain JSON by default, RDF serialisations on request

Responses SHALL be plain JSON with `id` holding the IRI and a `Link` header to the generated
context. Every route that answers one aggregate (read, create, replace, and the tenant root) SHALL
also return, by `Accept`, JSON-LD (`application/ld+json`), Turtle (`text/turtle`), N-Triples
(`application/n-triples`), N-Quads (`application/n-quads`), TriG (`application/trig`) or RDF/XML
(`application/rdf+xml`); in N-Quads and TriG every triple SHALL be in the named graph the aggregate
was read from. On a tie in `Accept` the order SHALL be JSON, JSON-LD, Turtle, N-Triples, N-Quads,
TriG, RDF/XML. A listing SHALL be served as JSON or JSON-LD, or as NDJSON
(`application/x-ndjson`) as "A listing streams every match as NDJSON" states, and in no other
form; a summary listing and the lookup SHALL be served as JSON only, as "A listing answers
summaries on request" and "The router serves a lookup across types" state. An aggregate that a serialisation cannot express SHALL be answered 406; on a create or a
replace the 406 SHALL come before anything is written. Writes SHALL accept JSON and JSON-LD.

#### Scenario: the same book three ways
- **WHEN** a book is read with `Accept` set to `application/json`, `application/ld+json` and
  `text/turtle`
- **THEN** the three responses describe the same triples

#### Scenario: the same book in every RDF serialisation
- **WHEN** a book is read with `Accept` set to each of Turtle, N-Triples, N-Quads, TriG and RDF/XML
- **THEN** the five responses describe the same triples

#### Scenario: N-Quads name the aggregate's graph
- **WHEN** a book is read with `Accept: application/n-quads`
- **THEN** every quad is in the book's named graph, and no statement about that graph is included

#### Scenario: a listing in N-Quads
- **WHEN** books are listed with `Accept: application/n-quads`
- **THEN** the answer is 406 with a problem response

#### Scenario: a listing in NDJSON
- **WHEN** books are listed with `Accept: application/x-ndjson`
- **THEN** the answer is 200 with media type `application/x-ndjson`, one book summary per line

### Requirement: Writes are versioned

Every read SHALL return the aggregate's version as `ETag`; every update and delete SHALL require
`If-Match`, answering 428 without it or when it is neither `*` nor a list of entity tags, and 409
when it is stale. `If-Match` SHALL use strong comparison (RFC 9110): a weak tag SHALL never match,
`*` SHALL match any current version, and a list SHALL match when one of its tags is the current
version. Errors SHALL be RFC 9457 problem responses.

#### Scenario: a stale replace
- **WHEN** a book is replaced with `If-Match` holding an old version
- **THEN** the answer is 409 with a problem response and the book is unchanged

#### Scenario: any version
- **WHEN** a book is replaced with `If-Match: *`
- **THEN** the replace is applied to the current version

#### Scenario: a list of versions
- **WHEN** a book is deleted with `If-Match` listing an old version and the current one
- **THEN** the book is deleted

#### Scenario: a weak tag
- **WHEN** a book is replaced with `If-Match` holding its current version as a weak tag
- **THEN** the answer is 409 and the book is unchanged

### Requirement: Listings are filtered and paged

A listing SHALL accept equality filters and contains filters (`<slot>~=<text>`) on the slots its
class's listing takes (its own and its family's, as "A route serves its class's subclasses as
themselves" says), `limit` from 1 to 200, `offset` from 0 to 9007199254740991 (2^53 − 1), and one
sort key, and SHALL return a page with `items`, `total`, `limit` and `offset`. A listing that sends
no `limit` SHALL take 50, and one that sends no `offset` SHALL take 0. A `limit` or `offset` out of
its range SHALL answer `400 bad-query`.

#### Scenario: a page of books
- **WHEN** books are listed with `limit=2&offset=2` and no sort key
- **THEN** the page holds the third and fourth books by IRI order, and the total count

#### Scenario: an offset beyond the bound
- **WHEN** books are listed with `offset=9223372036854775758`
- **THEN** the answer is 400 `bad-query`

#### Scenario: the default page
- **WHEN** a listing request is built with neither `limit` nor `offset`
- **THEN** its `limit` is the integer 50 and its `offset` the integer 0

### Requirement: Listings filter by a case-insensitive substring

A listing SHALL accept `<slot>~=<text>` on a string-ranged slot, and `Session.find` SHALL accept
`Contains(text=<text>)`, matching a case-insensitive substring, combinable with other filters,
with paging and totals unchanged; an aggregate SHALL be listed and counted once however many of
its values match. On a non-string slot, or with an empty text, it SHALL answer `400 bad-query`.
The OpenAPI document SHALL show a `<slot>~` query parameter for each string-ranged slot of a
listed type, and for no other slot.

#### Scenario: a substring in any case
- **GIVEN** books labelled "Dune", "Children of Dune" and "Emma"
- **WHEN** listing `label~=DUNE`
- **THEN** two books are returned, total 2

#### Scenario: a non-string slot
- **WHEN** listing `published~=19`
- **THEN** the answer is 400 `bad-query`

#### Scenario: combined filters
- **GIVEN** "Dune" of genre fiction and "Children of Dune" of genre nonfiction
- **WHEN** listing `label~=dune&genre=fiction`
- **THEN** only "Dune" is returned, total 1

#### Scenario: an empty text
- **WHEN** listing `label~=`
- **THEN** the answer is 400 `bad-query`

#### Scenario: an item matching on several values is listed once
- **GIVEN** books whose authors are "Herbert"; "Austen"; "Joyce" and "Herbert"; and "Morrison"
- **WHEN** listing `authors~=E&limit=2`
- **THEN** the page holds two distinct books and the total is 3

#### Scenario: the contract shows a contains parameter per string slot
- **WHEN** the OpenAPI document of the books listing is read
- **THEN** it has `label~`, `description~`, `isbn~` and `authors~` parameters, and no `published~`
  or `genre~`

### Requirement: The contract is published

The service SHALL publish an OpenAPI document generated by a hook over the schema, with LinkML
bookkeeping stripped but for a bookkeeping slot the class requires, and the JSON-LD context at a
fixed path. A listing's page SHALL be documented as the page's position (`PagePosition`: total,
limit, offset, cursor) and the page's own items, so each listing's items are typed as its own. A
contract test SHALL check that the service's answers keep to that document: no server error, and
every status, media type and JSON body documented.

#### Scenario: the document lists the routes
- **WHEN** the OpenAPI document is fetched
- **THEN** it describes the routes of every aggregate type and their error responses

#### Scenario: the service keeps to its document
- **WHEN** the contract test sends generated requests to every operation of the toy service
- **THEN** every answer has a documented status and media type, and every JSON body is valid against its schema

#### Scenario: a listing page holds only its own items
- **GIVEN** the toy's served document
- **WHEN** a listing's page schemas are read
- **THEN** each builds on `PagePosition`, not on `Page`, and declares its own `items`

### Requirement: A test can choose the ids the service draws

`install_service` SHALL take an optional `id_source`, through which every tenant and object id is
drawn. Without it, ids SHALL be drawn from a cryptographic generator.

#### Scenario: a drawn tenant id clashes
- **GIVEN** a service installed with an `id_source` that returns an existing tenant's id first and a
  fresh id second
- **WHEN** a tenant is created
- **THEN** it is created with the fresh id, and the existing tenant is unchanged

#### Scenario: no id source
- **GIVEN** a service installed without `id_source`
- **WHEN** two tenants are created
- **THEN** their ids differ and have the length the IRI policy sets

### Requirement: A consumer enforces its own rules on tenant writes

`install_service` SHALL take optional grant validators and root validators. Grant validators SHALL
run on every replacement of a tenant's grant set; root validators SHALL run when a tenant is created
(the creator, who gets the first grant, is the caller), its root is replaced or it is renamed. Each SHALL run before the write; a validator that raises
`InvalidBody` SHALL refuse the write with a 422 problem and nothing SHALL be written. Two writes at
one version SHALL NOT both succeed.

#### Scenario: the last owner is kept
- **GIVEN** a grant validator that refuses a grant set with no `owner`
- **WHEN** an administrator replaces the grants with a set that has no `owner`
- **THEN** the answer is 422, and the record keeps its grants and its version

#### Scenario: two concurrent removals of two owners
- **GIVEN** a tenant with two owners at version `v1`, and that validator
- **WHEN** two grant writes at `v1` each remove a different owner
- **THEN** one succeeds and the other gets 409, and an owner remains

#### Scenario: a root rule on create
- **GIVEN** a root validator that refuses an end date before the start date
- **WHEN** a tenant is created with such a root
- **THEN** the answer is 422, and no database, bucket or access record exists for it

### Requirement: Reads tell the caller what it may do

A read of a tenant's root or of an aggregate SHALL answer an `Allowed-Actions` header listing,
from `read, modify, delete, administer` in that order, the actions the routes on what it read
would allow the caller: on a tenant, `delete` SHALL be listed only when the caller may
`administer` (deleting a tenant needs `administer`); on an aggregate, `administer` SHALL NOT be
listed. Each item of the tenant listing SHALL carry the tenant's list in `allowed_actions`. A
refused read SHALL carry no such header.

#### Scenario: a member reads the tenant and a book
- **GIVEN** a caller whose tenant role permits `read`, `modify` and `delete`
- **WHEN** it reads the tenant and then one of its books
- **THEN** the tenant's `Allowed-Actions` is `read, modify` and the book's is `read, modify, delete`
- **AND** the tenant's item in the listing has `allowed_actions` `[read, modify]`

#### Scenario: a librarian reads the tenant
- **GIVEN** a caller whose tenant role permits all four actions
- **WHEN** it reads the tenant
- **THEN** `Allowed-Actions` is `read, modify, delete, administer`

### Requirement: Some roots are written only through a session

The router SHALL NOT serve the generic create, replace and delete of an aggregate root annotated
`rp_writes: service` or mixing in `StoredFile`, and the OpenAPI document SHALL NOT describe them; the read of one aggregate and the listing SHALL be served as for
any root. The consumer SHALL be able to write such a root through a session in its own routes.

#### Scenario: a stored file cannot be rewritten by a client
- **GIVEN** the served toy library and a `Scan` stored by a session
- **WHEN** a caller with `modify` sends `PUT`, `POST` or `DELETE` to the generic scan routes
- **THEN** the answer is 405 and the scan is unchanged
- **AND** `GET` of the scan and the scan listing still answer 200

#### Scenario: any root can opt in
- **GIVEN** a root without `StoredFile` annotated `rp_writes: service`
- **WHEN** the OpenAPI document is fetched
- **THEN** it describes the root's read and listing and no create, replace or delete

#### Scenario: the consumer's route writes it
- **GIVEN** a root annotated `rp_writes: service`
- **WHEN** the consumer's own route opens `kit.session(...)` and adds, replaces and removes an aggregate of it
- **THEN** each write is committed and versioned as for any root

### Requirement: Listing filters type their values inline

In the OpenAPI document, the schema of a listing's filter parameter SHALL be the slot's item schema
written inline, or a reference to an enum's component schema, and SHALL NOT point into a property
of another schema; TypeScript generated from the document by `openapi-typescript` SHALL type-check
in strict mode.

#### Scenario: a multivalued slot's filter
- **GIVEN** the toy `Book` with the multivalued string slot `authors`
- **WHEN** the OpenAPI document is generated
- **THEN** the `authors` filter's schema is `{"type": "string"}`
- **AND** no parameter schema in the document holds a `$ref` containing `/properties/`

#### Scenario: the consumer's TypeScript compiles
- **WHEN** `openapi-typescript` runs on the toy service's OpenAPI document
- **THEN** `tsc --noEmit --strict` accepts its output

### Requirement: A key clash is a problem of its own type

A write refused because it would break a unique key across aggregates SHALL be answered 409 with
a problem response whose type is `{base}problems/key-conflict`, distinct from the version
conflict's type, and, like every refusal, without a detail. The OpenAPI document SHALL list the
type.

#### Scenario: a create with a taken key
- **GIVEN** a stored book with an ISBN
- **WHEN** a client creates another book with that ISBN through the generic router
- **THEN** the answer is 409 with the problem type ending `problems/key-conflict`, and no book is
  added

#### Scenario: a stale replace stays a version conflict
- **WHEN** a book is replaced with `If-Match` holding an old version and another book's ISBN
- **THEN** the answer is 409 with the problem type ending `problems/conflict`

### Requirement: The service is installed with its migrations folder

`install_service` SHALL take the folder of the consumer's migration files as a required argument,
SHALL refuse to build the service when that folder or the toolkit's own does not form one line of
versions ending at the running schema's version, and SHALL answer a request for the data of a
tenant whose migration failed at start-up (its aggregates, files and listings, and a rename,
which writes its root) with status 503 and the problem `tenant-behind`.

#### Scenario: a chain that forks
- **GIVEN** a migrations folder with two files leaving the same version
- **WHEN** the library service is installed
- **THEN** it fails, naming both files, and serves nothing

#### Scenario: a tenant set aside
- **GIVEN** a library service that set one tenant aside at start-up
- **WHEN** a reader lists that tenant's books
- **THEN** the answer is 503 with the problem type `tenant-behind`

### Requirement: A delete refused while referenced is a problem of its own type

A generic delete refused because the aggregate's class refuses deletion while referenced SHALL be
answered 409 with a problem response whose type is `{base}problems/in-use`, distinct from the
version conflict's and the key conflict's types. Instead of a detail, it SHALL carry `referrers`
(one item per readable referrer and slot, with its IRI, class and slot, naming at most
`max_named_referrers` referrer aggregates), `more_count` (readable referrer aggregates left out
by that cap) and `hidden_count` (referrer aggregates the caller may not read). A refusal no
`readable` callable judged SHALL name no referrer and count every referrer aggregate in
`hidden_count`. The OpenAPI document SHALL list the type and document the delete route of
such a class with that problem.

#### Scenario: the in-use problem
- **GIVEN** `Author` annotated `refuse` and a `Book` the caller may read referring to it
- **WHEN** the client deletes the author through the generic router
- **THEN** the answer is 409 with the problem type ending `problems/in-use`, `referrers` naming
  the book by IRI, class `Book` and slot `written_by`, `more_count` 0 and `hidden_count` 0

#### Scenario: a stale delete stays a version conflict
- **GIVEN** a referenced `Author`
- **WHEN** it is deleted with `If-Match` holding an old version
- **THEN** the answer is 409 with the problem type ending `problems/conflict`

#### Scenario: the contract
- **WHEN** a client reads the OpenAPI document
- **THEN** the delete route of `Author` lists a 409 answer whose schema is the in-use problem, and
  the delete route of `Book` does not

### Requirement: A consumer enforces its own rules on the writes of any root

`install_service` and `ServiceKit` SHALL take optional aggregate validators: a mapping from a schema
class name to rules, each called as `(old, new, principal, reader)` and either a plain function or a
coroutine function. The rules of a class SHALL run on every guarded add and replace of a root of that
class or of a class derived from it: the generic API's writes, a unit of work's commit, a message-bus
handler and a workflow transition. They SHALL run before anything is written; a rule that raises
`InvalidBody` SHALL refuse the write with a 422 problem carrying its message, and nothing SHALL be
written. The reader SHALL give the classes of a stored aggregate by IRI, and SHALL answer an
aggregate the writer may not read as unknown. Start-up SHALL refuse a class name that is not an
aggregate root of the schema or a parent of one, naming it. Restore and migrations SHALL NOT run the
rules. With no aggregate validators, writes SHALL behave as before.

#### Scenario: a refused create
- **GIVEN** a validator for `Shelf` that refuses two members of one kind
- **WHEN** a client creates a `Shelf` with two such members
- **THEN** the answer is 422 with the validator's message, and nothing is written

#### Scenario: a refused replace
- **GIVEN** the same validator and a stored `Shelf`
- **WHEN** a client replaces it, at its version, with two members of one kind
- **THEN** the answer is 422, and the stored version is unchanged

#### Scenario: a derived class
- **GIVEN** a validator registered for a class that is a parent of the root class `Shelf`
- **WHEN** a client creates a `Shelf` the validator refuses
- **THEN** the answer is 422

#### Scenario: a write that is not the generic API
- **GIVEN** the same validator
- **WHEN** code commits a unit of work that adds a `Shelf` the validator refuses
- **THEN** the commit raises `InvalidBody`, and nothing is written

#### Scenario: an async rule reads a referenced class
- **GIVEN** an async validator that refuses a `Shelf` naming two members whose classes are equal, as the reader gives them
- **WHEN** a client creates such a `Shelf`
- **THEN** the answer is 422

#### Scenario: a reference the writer may not read
- **GIVEN** a member the writing client may not read
- **WHEN** the validator asks the reader for its classes
- **THEN** it gets none, as for an IRI that names no aggregate

#### Scenario: a class name that is not a root
- **GIVEN** aggregate validators registered for a class name that is neither a root nor a parent of one
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

#### Scenario: no validators
- **GIVEN** no aggregate validator for `Shelf`
- **WHEN** a `Shelf` is written
- **THEN** it is written as before

### Requirement: A consumer's route reads If-Match through the public API

`expected_version` and `matched_version` SHALL be importable from `rdf_persistence` and SHALL apply
the generic routes' rules: one strong tag gives its version; a missing header is the 428 problem;
a weak tag, a list or `*` is refused as the generic routes refuse it.

#### Scenario: one strong tag
- **WHEN** a consumer calls `rdf_persistence.expected_version('"v1"')`
- **THEN** it gets `v1`

#### Scenario: no If-Match
- **WHEN** a consumer calls `rdf_persistence.expected_version(None)`
- **THEN** the generic routes' 428 problem is raised

### Requirement: A consumer builds a workflow state IRI through the public API

`state_iri` SHALL be importable from `rdf_persistence` and listed in its `__all__`, and the
workflow how-to SHALL import it from there.

#### Scenario: the top-level import
- **WHEN** a consumer runs `from rdf_persistence import state_iri`
- **THEN** it gets the function the collaboration services use

### Requirement: A listing filters on an absent slot

A listing SHALL accept the repeatable parameter `absent=<slot>` and SHALL return only the
aggregates with no value for that slot, combined with every other filter, paged and counted like
any listing. `absent` SHALL be a reserved parameter name, as `sort`, `limit` and `offset` are.

#### Scenario: one absent, one present
- **GIVEN** two books, one with an optional slot set and one without
- **WHEN** a caller lists books with `absent=<that slot>`
- **THEN** only the second is returned and the total is 1

#### Scenario: a multivalued slot
- **GIVEN** a book with one value of a multivalued slot and a book with none
- **WHEN** a caller lists with `absent=<that slot>`
- **THEN** only the book with none is returned

#### Scenario: an unknown slot
- **WHEN** a caller lists with `absent=nosuch`
- **THEN** the answer is the 400 bad-query problem naming the slot

### Requirement: A consumer rule reads an aggregate its root references

The reader an aggregate validator receives SHALL give, through `aggregate(iri)`, the aggregate at
`iri` decoded as its generated class, as the write's transaction leaves it. It SHALL give None
for an IRI that is not a readable aggregate of the tenant for the writer, or that the transaction
has removed. When the aggregate is read from the store, the commit SHALL fail with a conflict
naming it if its version changes before the commit is applied. The reader's `classes_of` SHALL
behave as before, except that it answers empty for an aggregate the transaction has removed.

#### Scenario: a rule compares a referenced value
- **GIVEN** a validator for `Loan` that refuses a loan naming a book whose title is "forbidden"
- **WHEN** a client creates a loan naming such a book
- **THEN** the answer is 422 with the validator's message, and nothing is written

#### Scenario: an unreadable reference
- **GIVEN** the writer may not read the book a loan names
- **WHEN** the validator asks the reader for that book
- **THEN** it gets None

#### Scenario: a reference in the same transaction
- **GIVEN** a unit of work that adds a book and then a loan naming it
- **WHEN** the loan's validator asks for the book
- **THEN** it gets the book as added, and no version guard is recorded for it

#### Scenario: a reference removed in the same transaction
- **GIVEN** a unit of work that removes a book and then writes a loan naming it
- **WHEN** the loan's validator asks for the book
- **THEN** it gets None

#### Scenario: the reference changes before the commit
- **GIVEN** a validator read a stored book at one version
- **WHEN** the book is replaced before the loan's commit is applied
- **THEN** the commit fails with a conflict naming the book, and the loan is not written

### Requirement: A consumer refuses the delete of a root

`install_service` and `ServiceKit` SHALL take optional delete validators: a mapping from a schema
class name to rules, each called as `(old, principal, reader)`, either a plain function or a
coroutine function, checked at start-up as aggregate validators are. The rules of a class SHALL
run on every removal of a root of that class, or of a class derived from it, through a
transaction, cascades included, before anything is removed. A rule that raises `Refused` (a
`Conflict`) SHALL refuse the removal: the generic route answers 409 with the problem type
`refused` and the rule's message as its detail, nothing in the transaction is removed or written.
A `Conflict` of the store passes as the version conflict it is, with no detail, and any other
exception from the rule is an error of the rule. Restore,
migrations and tenant deletion SHALL NOT run them. With no delete validators, removals SHALL
behave as before.

#### Scenario: a refused delete
- **GIVEN** a delete validator for `Book` that refuses while the book is on loan
- **WHEN** a client deletes a book on loan, at its version
- **THEN** the answer is a 409 `refused` problem with the validator's message, and the book is still stored at that version

#### Scenario: an allowed delete
- **GIVEN** the same validator
- **WHEN** a client deletes a book that is not on loan
- **THEN** the book is removed

#### Scenario: a refusal inside a cascade
- **GIVEN** a delete validator that refuses one member of a cascade
- **WHEN** the cascade's transaction is committed
- **THEN** it is refused with the member's message, and nothing is removed

#### Scenario: a bad key
- **WHEN** a service starts with a delete validator keyed by a name that is not an application class a root derives from
- **THEN** start-up fails, naming the key

### Requirement: A listing filters through references

A listing SHALL accept a filter whose name is a path, `<reference>.<slot>` (equality) or
`<reference>.<slot>~` (contains), crossing at most three references, each a listable reference to
an aggregate root in the listing's database, the next segment being a listable slot of its range
class. It SHALL return the aggregates for which some referenced aggregate, read in its own graph,
satisfies the last segment, paged and counted like any listing; a crossed aggregate hidden from
the caller by a read Prohibition SHALL NOT satisfy it. Each path filter SHALL be satisfied independently. A path that names
an unknown slot, a slot that is not a reference, more than three references or an empty segment,
and a path given to `absent` or `sort`, SHALL be refused as a bad query.

#### Scenario: one reference
- **GIVEN** two books, one written by an author labelled "Frank Herbert" and one by another author
- **WHEN** a caller lists books with `written_by.label=Frank Herbert`
- **THEN** only the first book is returned and the total is 1

#### Scenario: two references
- **GIVEN** a book whose sequel_of points to a book written by an author labelled "Frank Herbert"
- **WHEN** a caller lists books with `sequel_of.written_by.label=Frank Herbert`
- **THEN** that book is returned

#### Scenario: a multivalued reference is listed once
- **GIVEN** a display featuring two books, both written by author A
- **WHEN** a caller lists displays with `features.written_by=<A's IRI>`
- **THEN** the display is returned once and the total counts it once

#### Scenario: a hidden referenced aggregate
- **GIVEN** a book written by an author the caller has a read Prohibition on
- **WHEN** the caller lists books with `written_by.label=<that author's label>`
- **THEN** the book is not returned and the total does not count it

#### Scenario: a statement in another graph
- **GIVEN** an aggregate whose own graph states a label for an author, which the author's graph does not hold
- **WHEN** a caller lists books with `written_by.label=<that label>`
- **THEN** no book is returned

#### Scenario: a path that is not one
- **WHEN** a caller lists books with `isbn.x=1`, `nosuch.label=x`, `written_by..label=x` or a path of four references
- **THEN** the answer is the 400 bad-query problem

### Requirement: A referrer says where to read it

Each referrer in the `in-use` problem and in the referrers listing SHALL carry `referrer_rp_path`
and `referrer_id` when its class is, or descends from (through `is_a` or a mixin), a served
aggregate root and its IRI matches the IRI policy's aggregate template, and SHALL carry neither
otherwise. The path SHALL be that of the most specific such root (of two unrelated ones, the first
by schema name), the path at which the router reads the referrer.

#### Scenario: the client follows a referrer
- **GIVEN** an aggregate of a served class that refers to a root
- **WHEN** the root's delete is refused with 409 `in-use`, or its referrers are listed
- **THEN** each named referrer carries `referrer_rp_path` and `referrer_id`, and `GET {tenant_segment}/{t}/{referrer_rp_path}/{referrer_id}` returns that referrer

#### Scenario: a referrer that cannot be located
- **GIVEN** a referrer row whose class neither is nor descends from a served root, or whose IRI does not match the aggregate template
- **WHEN** it is named in the problem or the listing
- **THEN** it carries neither field, and its other members are unchanged

#### Scenario: an unfiltered refusal still names nobody
- **GIVEN** an `InUse` error that no `readable` callable judged
- **WHEN** it is answered
- **THEN** `referrers` is empty and every referrer is counted in `hidden_count`

#### Scenario: a referrer of a subclass with no path of its own
- **GIVEN** a special shelf, of the class `SpecialShelf` that has no path of its own and derives from `Shelf`, naming a book
- **WHEN** the book's referrers are listed
- **THEN** the special shelf carries `referrer_rp_path` `shelves` and its `referrer_id`, and `GET {tenant_segment}/{t}/shelves/{referrer_id}` returns it

### Requirement: A service no longer referenced is freed

A service built by `install_service` and no longer referenced by the caller SHALL be freed by
garbage collection once the caches of linkml-runtime's `SchemaView` and of FastAPI's dependency
models are cleared; no cache of the Python `typing` module SHALL hold its kit.

#### Scenario: three services dropped
- **GIVEN** three services built from the toy schema and dropped
- **WHEN** the `SchemaView` and FastAPI caches are cleared and garbage is collected
- **THEN** none of their kits is still in memory

### Requirement: Services built from one schema file share one parse

A service kit (built by `install_service` or by constructing `ServiceKit`) SHALL take its schema
view from a process-wide cache keyed by the schema file's resolved path and content, so services
built from one unchanged file in one process share one parsed view until the cache is next
emptied. The cache SHALL hold at most
eight views and SHALL be emptied by the testkit's `release_memory`. A file with other content
SHALL give a new view; a missing or unreadable file SHALL raise as `load_schema` does. Building
and using a service SHALL NOT modify the view or any module it imports. The views the generator
loads SHALL NOT come from this cache.

#### Scenario: two services from one file
- **WHEN** two services are built from the toy schema in one process
- **THEN** both kits hold the same view object

#### Scenario: the file changes
- **GIVEN** a service built from a schema file
- **WHEN** the file is rewritten with other content at once and another service is built from it
- **THEN** the second kit holds a new view

#### Scenario: many schema files
- **WHEN** services are built from nine different schema files in one process
- **THEN** the cache holds eight views, and a service from the first file loads it again

#### Scenario: a service in use
- **GIVEN** a service built from a cached view
- **WHEN** it runs its start-up migrations, creates, reads, lists, replaces and deletes an
  aggregate, runs a workflow transition,
  archives and restores a tenant, and serves one event
- **THEN** the view's modification count, every module it holds and its induced slots are
  unchanged

#### Scenario: the generator's view
- **WHEN** the generator loads the toy schema
- **THEN** it gets a view that no service shares

### Requirement: A whole's delete removes its dependent parts

The generic delete of an aggregate SHALL remove its dependent parts (capability
`rp-aggregate-store`) with the caller's delete right on that aggregate only, whatever the caller's
rights on the parts. A cascade above `max_roots` SHALL answer 413 `payload-too-large`; a refusing
part referred to from outside SHALL answer 409 `in-use`, naming no aggregate the caller may not
read. A create or replace of a dependent part whose whole does not exist SHALL answer 422
`invalid-body` naming the pointer slot and store nothing (the whole is a value of the body, not the
target of the URL: requirement "A reference in a write body names a stored aggregate of its class");
a replace that changes the pointer SHALL answer 409 `conflict`. Any refusal SHALL name a part only when the caller may read
it, and otherwise the whole. The OpenAPI document SHALL list the 422 on the create and replace
routes of a dependent class and the 413 on the delete route of a whole's class. A whole's parts
are listed through the existing listing filter on the pointer slot; no new route is added.

#### Scenario: the caller holds delete on the whole only
- **GIVEN** a caller with delete on audit A1 and no grant on its results
- **WHEN** it deletes A1 through the generic router
- **THEN** the answer is 204 and A1's results are gone

#### Scenario: a part posted for a deleted whole
- **GIVEN** audit A1 deleted
- **WHEN** a client posts a result with `of_audit` A1
- **THEN** the answer is 422 with the problem type ending `problems/invalid-body`, naming `of_audit`, and no result is stored

#### Scenario: a part moved to another whole
- **WHEN** a client replaces result R1 with `of_audit` changed
- **THEN** the answer is 409 with the problem type ending `problems/conflict`

#### Scenario: a whole's parts listed
- **WHEN** a client lists `audit-results` filtered on `of_audit` A1
- **THEN** it receives A1's results only

### Requirement: A consumer rule refuses a write with its own problem

`install_service` and `ServiceKit` SHALL take optional `refusal_problems`, any iterable of
generated classes that extend `Problem`, a generator included, and SHALL register every class it
yields; start-up SHALL refuse one that does not extend `Problem`, naming it. A write rule SHALL be
able to raise `RuleRefusal(problem)` with an instance of a registered class whose status is the
integer 409 or 422. The write SHALL then be refused before anything is written, and every write
that runs the rules SHALL answer with that problem: its status, type, title, detail and every
extra field. A refusal whose problem is not of a registered class, or whose status is not the
integer 409 or 422 (a float or a boolean included), SHALL be answered as the 500 internal-error
problem and logged once, naming the rule's problem class or its status, with the refusal's
traceback, which names the rule (D-22); a refusal that is answered SHALL NOT be logged as an
error. In-process, the commit SHALL raise the `RuleRefusal`.
The OpenAPI document SHALL list each registered class as a component schema, and the 409 and 422
answers of the generic create and replace routes and every operation's `default` answer SHALL
accept it beside their problem schema; start-up SHALL refuse a registered class whose name is
already a component, or is another registered class's, or is `HTTPValidationError` or
`ValidationError`, naming it. A definition a registered class brings in its `$defs` SHALL be
listed once as a component: when its name is already a component of the routes or brought by
another registered class, start-up SHALL go on if the two bodies are equal, and SHALL refuse
otherwise, naming the definition and the class that brought it; a definition named
`HTTPValidationError` or `ValidationError` SHALL be refused likewise. The models of the
application's own routes are not checked. With no registered class the document SHALL be unchanged.

#### Scenario: a refusal with a consumer problem type
- **GIVEN** a registered problem class `HeldKeyProblem` with an extra slot `holder`, and a write rule for `Book` that raises `RuleRefusal(HeldKeyProblem(type=T, title="Key held", status=409, detail=d, holder=h))`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is 409 with problem type `T`, detail `d` and `holder` `h`, and nothing is written

#### Scenario: a 422 refusal
- **GIVEN** the same class and a rule that refuses with status 422 and problem type `T`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is 422 with problem type `T` and the rule's detail

#### Scenario: an unregistered problem class
- **GIVEN** a rule that raises `RuleRefusal` with an instance of a `Problem` subclass not in `refusal_problems`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is the 500 internal-error problem, with none of the rule's fields, and the log names the class

#### Scenario: a status outside 409 and 422
- **GIVEN** a rule that refuses with a registered class and status 403
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is the 500 internal-error problem, and nothing is written

#### Scenario: a status equal to 409 but not an integer (S2)
- **GIVEN** a rule that refuses with a registered class built with `model_construct` and status `409.0`, or `True`
- **WHEN** a client creates a `Book` the rule refuses
- **THEN** the answer is the 500 internal-error problem, and exactly one error record names the status

#### Scenario: registered through a generator (S1)
- **GIVEN** `refusal_problems` given as a generator of registered classes
- **WHEN** the service starts and a rule refuses with one of them at 409
- **THEN** the answer is that problem; and a generator yielding a class that does not extend `Problem` stops the start-up, naming it

#### Scenario: a class that is not a problem
- **GIVEN** `refusal_problems` naming a class that does not extend `Problem`
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

#### Scenario: the document lists the problem
- **GIVEN** the registered problem class `HeldKeyProblem`
- **WHEN** a client reads `/openapi.json`
- **THEN** `HeldKeyProblem` is a component schema with `holder`
- **AND** the 409 and 422 answers of the create and replace of every aggregate class, and every `default` answer, accept `HeldKeyProblem` or their former problem schema
- **AND** no other answer changes

#### Scenario: a registered name that is already a component
- **GIVEN** a registered `Problem` subclass named like an aggregate class of the schema
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

#### Scenario: two registered classes share an equal definition
- **GIVEN** two registered `Problem` subclasses whose `$defs` both hold an equal `Status` definition
- **WHEN** the service starts and a client reads `/openapi.json`
- **THEN** it starts, and `Status` is one component schema that both classes refer to

#### Scenario: two registered classes bring different definitions of one name
- **GIVEN** two registered `Problem` subclasses whose `$defs` hold `Status` with different bodies
- **WHEN** the service starts
- **THEN** it refuses to start, naming `Status` and the second class

#### Scenario: a definition named like a component, with another body
- **GIVEN** a registered `Problem` subclass whose `$defs` hold a definition named like an aggregate class of the schema
- **WHEN** the service starts
- **THEN** it refuses to start, naming the definition and the class

#### Scenario: two distinct classes with one name
- **GIVEN** two distinct registered `Problem` subclasses both named `HeldKeyProblem`
- **WHEN** the service starts
- **THEN** it refuses to start, naming `HeldKeyProblem`

#### Scenario: a name FastAPI uses
- **GIVEN** a registered `Problem` subclass named `HTTPValidationError`
- **WHEN** the service starts
- **THEN** it refuses to start, naming the class

### Requirement: A consumer rule finds the aggregates that hold a value

The reader an aggregate validator receives SHALL give, through `find(cls, **equals)`, the IRIs of
the aggregates of `cls` in the write's tenant whose slots equal `equals`, in IRI order, with the
filters `Session.find` takes, except that, each before any query and in this order, no keyword at
all SHALL raise `ValueError`, a dotted slot path SHALL raise `BadQuery`, a `None` value SHALL raise
`TypeError` naming the slot, an empty list SHALL raise `ValueError`, and a value not of the slot's
type SHALL raise `BadQuery`, before the class is checked to be a root, whose
message names the slot and the class and quotes the value bounded in length.
It SHALL leave out an aggregate the writer may not read, one the transaction has removed, and one
the transaction has added or replaced earlier. It SHALL read the store as committed, and no version
guard is recorded.

#### Scenario: another aggregate holds the value
- **GIVEN** a stored `Book` with isbn `v`, and a rule for `Book` calling `reader.find(Book, isbn=v)`
- **WHEN** a client creates another `Book` with isbn `v`
- **THEN** the rule receives the stored book's IRI

#### Scenario: another tenant holds the value
- **GIVEN** a `Book` with isbn `v` stored only in another tenant
- **WHEN** the rule calls `reader.find(Book, isbn=v)` during a create in this tenant
- **THEN** it receives no IRI

#### Scenario: the writer may not read the holder
- **GIVEN** a stored `Book` with isbn `v` that the writer may not read
- **WHEN** the rule calls `reader.find(Book, isbn=v)`
- **THEN** it receives no IRI

#### Scenario: the holder was removed in the same transaction
- **GIVEN** a unit of work that removes the stored `Book` with isbn `v` and then adds another with isbn `v`
- **WHEN** the second book's rule calls `reader.find(Book, isbn=v)`
- **THEN** it receives no IRI

#### Scenario: the key moved away in the same transaction
- **GIVEN** a unit of work that replaces the stored `Book` B1 at isbn `v` with isbn `w`, then adds B2 with isbn `v`
- **WHEN** B2's rule calls `reader.find(Book, isbn=v)`
- **THEN** it receives no IRI, and the commit stores both books

#### Scenario: a None value
- **WHEN** a rule calls `reader.find(Book, isbn=None)`
- **THEN** it raises `TypeError` naming `isbn`, before any query

#### Scenario: no slot at all (S3)
- **WHEN** a rule calls `reader.find(Book)`
- **THEN** it raises `ValueError`, before any query, in the real reader and in the testkit's fake

#### Scenario: a long value of the wrong type (S5)
- **WHEN** a rule calls `reader.find(Book, pages="x" * 10000)` on an integer slot
- **THEN** it raises `BadQuery` naming `pages` and `Book`, whose message is under 300 characters

### Requirement: A consumer registers a rule for its generated class

`aggregate_rules(cls, *rules)` and `delete_rules(cls, *rules)` SHALL be importable from
`rdf_persistence` and SHALL give the `(class name, rules)` entry of the validators mapping, typed so
that a write rule takes `cls` as its new value and `BaseModel | None` as its old value (the stored
root may be of a class `cls` does not derive from), and a delete rule takes `cls`. A rule
registered this way SHALL receive an instance of `cls` as its new value. A mapping keyed by class
name SHALL keep working.

#### Scenario: a typed rule
- **GIVEN** a rule `def check(old: BaseModel | None, new: Book, principal, reader) -> None`
- **WHEN** it is registered as `dict([aggregate_rules(Book, check)])`
- **THEN** mypy accepts it with no `cast`, and the rule receives a `Book`

#### Scenario: a rule for another class
- **GIVEN** a rule typed for `Loan`
- **WHEN** it is registered with `aggregate_rules(Book, rule)`
- **THEN** mypy reports an argument type error

### Requirement: A consumer reads a workflow state's name through the public API

`state_name(workflow, iri)` SHALL be importable from `rdf_persistence` and SHALL give the name of
the state whose IRI `state_iri(workflow, name)` builds. It SHALL raise `ValueError`, naming the IRI
and the workflow, for an IRI that is not the IRI of one of the workflow's states.

#### Scenario: the inverse of state_iri
- **WHEN** a consumer calls `state_name(w, state_iri(w, "draft"))`
- **THEN** it gets `"draft"`

#### Scenario: an IRI that is not a state
- **WHEN** a consumer calls `state_name(w, iri)` with an IRI of another workflow, or of no state of `w`
- **THEN** it raises `ValueError`

### Requirement: A language tag is never dropped

A value of a language-string slot SHALL keep every language tag through store, read, write and
every document form; the toolkit SHALL NOT rewrite a tag, and a tag is compared without regard to
case (BCP 47), since the store and JSON-LD processing may lower-case it: plain JSON and JSON-LD SHALL show each value as a value object
`{"@value": …, "@language": …}`, a plain-JSON write SHALL accept value objects for it, and an RDF
serialisation SHALL show tagged literals. A write whose value object carries a malformed language
tag SHALL be refused as an invalid body. A read through the mapper (a Python session, a write
guard, the relay) that meets a tagged literal in a slot not ranged `lang_string` SHALL be refused
as stored data that cannot be decoded, naming the class and the slot, and SHALL write nothing, as
SHALL such a read meeting an untagged literal in a language-string slot; the
API's GET of such a value keeps its behaviour. A listing filter `=` or `~` on a language-string
slot SHALL be refused as a bad query.

#### Scenario: a read-modify-write keeps the tags
- **GIVEN** a stored book whose `titles` are `"Dune"@en` and `"Dune"@FR`
- **WHEN** it is read in a session, another slot is changed and it is written back
- **THEN** the stored graph is isomorphic to the original apart from the changed slot, both tags
  kept, compared without regard to case

#### Scenario: every format shows each title with its language
- **GIVEN** that book
- **WHEN** it is read as plain JSON, as JSON-LD and as Turtle
- **THEN** plain JSON and JSON-LD show `titles` as the value objects
  `{"@value": "Dune", "@language": "en"}` and `{"@value": "Dune", "@language": "FR"}`, in any order,
  and Turtle shows `"Dune"@en` and `"Dune"@FR`

#### Scenario: a malformed language tag in a write
- **GIVEN** a plain-JSON or JSON-LD body whose `titles` is `[{"@value": "Dune", "@language": "en\n"}]`
- **WHEN** it is written
- **THEN** it is refused as an invalid body naming `titles`, before anything is stored

#### Scenario: an untagged literal in a language-string slot
- **GIVEN** a stored book whose `titles` holds the untagged `"Dune"`, stored before the slot was a
  language string
- **WHEN** it is read in a session
- **THEN** the read is refused naming `Book` and `titles`, and the store is unchanged

#### Scenario: a plain-JSON write of value objects
- **GIVEN** a plain-JSON body whose `titles` is `[{"@value": "Dune", "@language": "en"}]`
- **WHEN** it is written
- **THEN** the store holds `"Dune"@en`; the same body with `"titles": ["Dune"]` is refused as an
  invalid body

#### Scenario: a tagged literal in a string slot
- **GIVEN** a stored book whose `subtitle`, ranged `string`, holds `"Arrakis"@en`
- **WHEN** it is read in a session, or by a write guard
- **THEN** the read is refused naming `Book` and `subtitle`, and the store is unchanged

#### Scenario: a listing filter on a language-string slot
- **GIVEN** books with `titles`
- **WHEN** they are listed with `?titles=Dune`
- **THEN** the request is refused as a bad query naming `titles`

### Requirement: A listing filter reads a compact IRI as a body does

An equality filter of an aggregate listing on a slot that holds IRIs (a `uri` slot, or a
reference to an aggregate, alone or at the end of a path) SHALL read its value with the generated
JSON-LD context, as a JSON body reads a value of that slot: a compact IRI whose prefix the context
declares SHALL match the full IRI it expands to. Any other value SHALL be matched as written. A
value that is not an IRI once read SHALL answer `400 bad-query`, as before. Contains filters,
absent filters, sort keys, enum slots, `Session.find` and membership rules SHALL NOT expand. The
OpenAPI document SHALL say, in the description of each equality filter on an IRI slot, that it
takes a compact IRI with the schema's prefixes.

#### Scenario: the status a read answered
- **GIVEN** a book in the state whose IRI the API answers as `review:draft`
- **WHEN** books are listed with `workflow_status=review:draft`
- **THEN** the book is listed and counted

#### Scenario: the full IRI still matches
- **GIVEN** the same book
- **WHEN** books are listed with `workflow_status` set to the state's full IRI
- **THEN** the book is listed and counted

#### Scenario: at the end of a path
- **GIVEN** a book whose sequel is in the state `review:draft`
- **WHEN** books are listed with `sequel_of.workflow_status=review:draft`
- **THEN** the book is listed

#### Scenario: values matched as written
- **WHEN** books are listed with `workflow_status` set to `foo:bar`, `urn:isbn:0441013597` or `http://example.org/x`
- **THEN** the answer is 200 with no book listed, total 0

#### Scenario: an undeclared prefix round-trips
- **GIVEN** a book written with `sequel_of` set to `foo:bar`, a prefix the schema does not declare
- **WHEN** books are listed with `sequel_of=foo:bar`
- **THEN** that book is listed and counted

#### Scenario: not an IRI
- **WHEN** books are listed with `workflow_status=draft`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a string slot is not expanded
- **GIVEN** a book labelled `review:draft`
- **WHEN** books are listed with `label=review:draft`
- **THEN** that book is listed

#### Scenario: the filter's documentation
- **WHEN** the OpenAPI document is generated
- **THEN** the description of the `workflow_status` filter says it takes a compact IRI
- **AND** the description of the `label` filter does not

### Requirement: A consumer authorises a further aggregate by IRI

`kit.authorise(checked, iri, action)` SHALL answer an `Authorised` for the same principal, global
roles and tenant access as `checked`, whose `checked_target` is `iri`, when the access `checked`
holds lets the caller take `action` on `iri`. It SHALL refuse as `require_aggregate` does, with no
route path or aggregate id: `NotFound` when `iri` is not the tenant or one of its aggregates, or the
caller can see nothing of it; `Forbidden` when a Prohibition forbids `action` or the caller may see
but not take it. It SHALL read no store: the access is the one `checked` holds. It SHALL raise
`ValueError` for an `Authorised` that `require_application` answered.

#### Scenario: authorise a member of a batch
- **GIVEN** an `Authorised` for a member on a batch aggregate of tenant T, and the IRI of another aggregate of T the member may read
- **WHEN** the consumer authorises READ on that IRI
- **THEN** it gets an `Authorised` whose `checked_target` is that IRI and whose principal is the member

#### Scenario: a prohibited member is refused
- **GIVEN** an `Authorised` for a member on tenant T, and an aggregate of T on which a Prohibition forbids the member READ
- **WHEN** the consumer authorises READ on that aggregate's IRI
- **THEN** it raises `Forbidden`

#### Scenario: an aggregate of another tenant
- **GIVEN** an `Authorised` for a member on tenant T
- **WHEN** the consumer authorises READ on an aggregate IRI of tenant U
- **THEN** it raises `NotFound`

#### Scenario: an application authorisation
- **GIVEN** an `Authorised` answered by `require_application`
- **WHEN** the consumer authorises any action on any IRI with it
- **THEN** it raises `ValueError` naming `require_application`

### Requirement: The router serves a collection's members

For every class that mixes in `ReferenceCollection`, and for no other, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/members`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`. It SHALL take `deep` (`true` or `false`, default
`false`), `limit` and `offset` with the listings' bounds, and SHALL answer `400 bad-query` to any
other value of `deep` and to any filter, `absent` or `sort` parameter. It SHALL answer a page with
`items`, `total`, `limit`, `offset` and `hidden_count`, as JSON or JSON-LD only. The members SHALL
be those `Collaboration.members` returns for the same collection and `deep`, ordered by IRI, less
those with no stored aggregate; each item SHALL be the member's document in the form of its own
class. `total` SHALL count the members listed over all pages, and `hidden_count` SHALL be the
`hidden_count` of `Collaboration.members`; both SHALL be the same on every page of an unchanged
collection. A member the caller may not read SHALL NOT appear on any page. An `id` whose
aggregate is not of the route's class SHALL answer 404. The OpenAPI document SHALL show the route,
its parameters and its answer for every collection class.

#### Scenario: a shelf's own members
- **GIVEN** a shelf naming two books and a sub-shelf
- **WHEN** a reader with `read` on all of them reads the shelf's members
- **THEN** the page holds the two books and the sub-shelf, by IRI, each as its own class's
  document, with `total` 3 and `hidden_count` 0

#### Scenario: a deep read of three levels
- **GIVEN** nesting shelves `root` naming book b1 and shelf `mid`, `mid` naming books b2 and b3 and
  shelf `leaf`, `leaf` naming books b4 and b5
- **WHEN** a reader reads `root`'s members with `deep=true`
- **THEN** the page holds b1 to b5 and no shelf, with `total` 5

#### Scenario: a hidden member
- **GIVEN** the three-level shelves, and a reader who may not read b3
- **WHEN** the reader reads `root`'s members with `deep=true`
- **THEN** the page holds b1, b2, b4 and b5, `hidden_count` is 1, and b3's IRI is nowhere in the
  answer

#### Scenario: a hidden level
- **GIVEN** the three-level shelves, and a reader who may not read `leaf`
- **WHEN** the reader reads `root`'s members with `deep=true`
- **THEN** the page holds b1, b2 and b3, and `hidden_count` is 1

#### Scenario: paging after the walk
- **GIVEN** the three-level shelves, and a reader who may not read b3
- **WHEN** the reader reads `root`'s members with `deep=true&limit=2&offset=2`
- **THEN** the page holds b4 and b5, `total` is 4 and `hidden_count` is 1, as on the first page

#### Scenario: a collection of collections in a cycle
- **GIVEN** shelves A and B whose member class is `Shelf`, A naming B and B naming A, without
  nesting
- **WHEN** a reader reads A's members with `deep=true`
- **THEN** the answer is 200 and each of A and B is listed once

#### Scenario: a deleted member
- **GIVEN** a shelf naming books b1 and b2, and b2 deleted since
- **WHEN** a reader reads the shelf's members
- **THEN** the page holds b1 only, `total` is 1 and `hidden_count` is 0

#### Scenario: the read right on the collection
- **GIVEN** a shelf, and a caller who may see it but not read it
- **WHEN** the caller reads the shelf's members
- **THEN** the answer is 403 `forbidden`

#### Scenario: refused queries
- **WHEN** a shelf's members are read with `<query>`
- **THEN** the answer is 400 `bad-query`, for each of `deep=yes`, `deep=true&deep=false`,
  `limit=0`, `label=Dune`, `absent=label` and `sort=label`

#### Scenario: only JSON or JSON-LD
- **WHEN** a shelf's members are read with `Accept: text/turtle`
- **THEN** the answer is 406 `not-acceptable`

#### Scenario: no route on a class that is no collection
- **WHEN** a book's members are read
- **THEN** the answer is 404

#### Scenario: the contract shows the route for each collection class
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** it has the members operation under `shelves` and `book-collections`, with `deep`,
  `limit` and `offset`, answering `MemberPage`, and none under `books`

### Requirement: The router serves an aggregate's referrers

For every aggregate class it serves, service-written ones included, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/referrers`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`. It SHALL take `limit` and `offset` with the listings'
bounds, and `with=label` at most once, and SHALL answer `400 bad-query` to any other parameter or
`with` value. It SHALL answer, as JSON, a page with `referrers`, `total`, `limit`, `offset` and
`hidden_count`. The referrers SHALL be those `Collaboration.referrers` returns for the aggregate,
one per referrer and slot, ordered by IRI and then slot, each with its IRI, class and slot, and
`referrer_rp_path` and `referrer_id` as "A referrer says where to read it" states. With
`with=label`, each referrer of the page SHALL also carry `referrer_label`: the value its root states
for the `label` slot in its own graph, the lexically first when it states several, and no
`referrer_label` when it states none; all the labels of a page SHALL be read in one store query,
and none when the page is empty. Without `with=label`, no referrer SHALL carry `referrer_label`.
`total` SHALL count the referrers listed over all pages, and `hidden_count` SHALL count the
referrer aggregates the caller may not read, each once; both SHALL be the same on every page of an
unchanged tenant. A referrer the caller may not read SHALL NOT appear on any page, nor its label.
An `id` with no stored aggregate of the route's class SHALL answer 404. The OpenAPI document SHALL
show the route for every aggregate class, with its `with` parameter.

#### Scenario: a readable referrer
- **GIVEN** an author and a book the reader may read whose `written_by` names the author
- **WHEN** the reader reads the author's referrers
- **THEN** the page holds one referrer: the book's IRI, class `Book`, slot `written_by`, and the
  `rp_path` and `id` it is served at, with `total` 1 and `hidden_count` 0

#### Scenario: a hidden referrer
- **GIVEN** an author referred to by two books, and a reader who may not read the second
- **WHEN** the reader reads the author's referrers
- **THEN** the page holds the first book only, `hidden_count` is 1, and the second book's IRI is
  nowhere in the answer

#### Scenario: pages keep their counts
- **GIVEN** an author referred to by three books the reader may read
- **WHEN** the reader reads its referrers with `limit=2&offset=2`
- **THEN** the page holds the third book by IRI, `total` is 3 and `hidden_count` 0

#### Scenario: no aggregate of the route's class
- **WHEN** a reader reads the referrers of an `id` under `authors` that holds no author
- **THEN** the answer is 404 `not-found`

#### Scenario: a filter is refused
- **WHEN** a reader reads an author's referrers with `slot=written_by`
- **THEN** the answer is 400 `bad-query`

#### Scenario: referrers named by their labels
- **GIVEN** an author whom the books labelled "Dune" and "Emma" name through `written_by`, both readable by the reader
- **WHEN** the reader reads the author's referrers with `with=label`
- **THEN** the two referrers carry `referrer_label` "Dune" and "Emma", and the store was asked exactly one query more than without `with=label`

#### Scenario: a referrer with no label
- **GIVEN** an author named in the references of a comment the reader may see (a comment has no label slot)
- **WHEN** the reader reads the author's referrers with `with=label`
- **THEN** the comment is listed without `referrer_label`, and the other referrers keep theirs

#### Scenario: a hidden referrer is never labelled
- **GIVEN** an author referred to by two books, and a reader who may not read the second
- **WHEN** the reader reads the author's referrers with `with=label`
- **THEN** the second book's label and IRI are nowhere in the answer, and `hidden_count` is 1

#### Scenario: labels without the option
- **WHEN** a reader reads an author's referrers without `with`
- **THEN** no referrer carries `referrer_label`

#### Scenario: a bad option
- **WHEN** a reader reads an author's referrers with `with=class`, or with `with=label` twice
- **THEN** the answer is 400 `bad-query`

### Requirement: A collection is deleted with its members on request

For every class that mixes in `ReferenceCollection` and is served with the generic `DELETE`, the
router SHALL take `cascade=members` on `DELETE /{tenant_segment}/{t}/{rp_path}/{id}`, under the same
`delete` permission and `If-Match` rules as the plain delete. It SHALL then delete the collection
and its members as `Collaboration.delete_cascade` does, all or nothing, and answer 204. When a
member is referred to from outside the cascade by a class that refuses deletion while referenced,
it SHALL answer 409 `in-use` as the plain delete's problem, and delete nothing; when the caller may
not delete a member, 403, and delete nothing. When a member the cascade would delete is of a class
written by the service (`rp_writes: service`, or a stored file), it SHALL answer `400 bad-query`
naming the class, and delete nothing; the refusal SHALL be `Collaboration.delete_cascade`'s, so the
route SHALL NOT read the members before it. `cascade` with any other value, given more than once, or on a class that is no
collection SHALL answer `400 bad-query`. A `DELETE` without `cascade`
SHALL keep the members, as before. The OpenAPI document SHALL show the parameter on the delete
route of every collection class.

#### Scenario: a shelf goes with its books
- **GIVEN** a shelf naming two books, and a caller who may delete all three
- **WHEN** the caller deletes the shelf with `cascade=members` and its current version
- **THEN** the answer is 204, and the shelf and both books are gone

#### Scenario: a member in use refuses the whole cascade
- **GIVEN** a shelf naming an author, and a book outside the shelf whose `written_by` names the author
- **WHEN** the caller deletes the shelf with `cascade=members`
- **THEN** the answer is 409 `in-use` naming the book, and the shelf and the author are unchanged

#### Scenario: a member the caller may not delete
- **GIVEN** a shelf naming two books, and a caller who may delete the shelf and the first book only
- **WHEN** the caller deletes the shelf with `cascade=members`
- **THEN** the answer is 403 and nothing is deleted

#### Scenario: a member the service writes
- **GIVEN** a shelf whose members are of a class written by the service, naming one of them
- **WHEN** the caller deletes the shelf with `cascade=members`
- **THEN** the answer is 400 `bad-query` naming that class, and nothing is deleted

#### Scenario: more members than a commit holds, all of them service-written
- **GIVEN** a shelf of authors, a class written by the service, naming more members than `max_roots` allows
- **WHEN** the caller deletes the shelf with `cascade=members`
- **THEN** the answer is 413 and no member's head was read

#### Scenario: an unknown cascade
- **WHEN** a caller deletes a shelf with `cascade=all`
- **THEN** the answer is 400 `bad-query` and nothing is deleted

#### Scenario: a plain delete keeps the members
- **GIVEN** a shelf naming a book
- **WHEN** the caller deletes the shelf without `cascade`
- **THEN** the answer is 204 and the book is still stored

### Requirement: Several aggregates are written in one transaction

The router SHALL serve `POST /{tenant_segment}/{t}/rp-transactions`, under `read` on the tenant,
taking a JSON body of 1 to `max_roots` operations, each a create (`POST`, an `rp_path` and a body), a
replace (`PUT`, an `rp_path`, an `id`, an `if_match` and a body) or a delete (`DELETE`, an `rp_path`,
an `id` and an `if_match`) on a served class written by clients. Each operation SHALL be checked
as its own generic route checks it: its permission, its `if_match` (with the `If-Match` header's
syntax and comparison), its body and its class. The service SHALL apply every operation in one
store request, or none. On success it SHALL answer 200 with one result per operation, in order:
its status (201, 200 or 204), its IRI, `rp_path`, `id`, and its new version except for a delete.
On a refusal it SHALL write nothing and answer the problem the operation's own route would answer,
with an `Operation-Index` header holding the operation's 0-based position when the refusal belongs
to one operation. An aggregate named by two operations, an `rp_path` not served or written by the
service, or a body that is not a valid batch SHALL answer 422 `invalid-body`; more than `max_roots`
operations SHALL answer 413 `payload-too-large`. No operation can name the IRI another operation of
the same batch creates: that IRI is minted while the batch is written. The in-use guard reads the
stored data, not the batch: a batch that drops the last link to an aggregate of a class that refuses
deletion while referenced and deletes that aggregate SHALL answer 409 `in-use` and write nothing;
the client sends the unlinks, then the delete. The OpenAPI document SHALL show the route, its body
and its answers.

#### Scenario: a book moves between two shelves
- **GIVEN** shelf `a` naming book `b1`, and shelf `b` naming none
- **WHEN** a caller sends one batch replacing `b` to name `b1` and `a` to name none, each with its
  current version
- **THEN** the answer is 200 with two results of status 200 and their new versions, `b` names `b1`
  and `a` names none

#### Scenario: one stale version refuses all
- **GIVEN** shelves `a` and `b`, and `a` changed since the caller read it
- **WHEN** the caller sends the move with `a`'s old version as the second operation
- **THEN** the answer is 409 `conflict` with `Operation-Index` 1, and both shelves are unchanged

#### Scenario: one forbidden operation refuses all
- **GIVEN** a caller who may modify shelf `b` but not shelf `a`
- **WHEN** the caller sends the move
- **THEN** the answer is 403 with `Operation-Index` 1, and both shelves are unchanged

#### Scenario: an invalid body in one operation
- **WHEN** a caller sends three creates of books whose third has no title
- **THEN** the answer is 422 `invalid-body` with `Operation-Index` 2, and no book is created

#### Scenario: a cycle made across two operations
- **GIVEN** collections `x` and `y` of a class whose collections may hold each other, neither naming the other
- **WHEN** a caller sends one batch replacing `x` to name `y` and `y` to name `x`
- **THEN** the answer is 422 and neither collection changes

#### Scenario: one aggregate twice
- **WHEN** a caller sends a batch replacing shelf `a` twice
- **THEN** the answer is 422 `invalid-body` with `Operation-Index` 1, and `a` is unchanged

#### Scenario: unlink and delete in one batch
- **GIVEN** a shelf `h` naming an author that nothing else refers to, `Author` refusing deletion
  while referenced
- **WHEN** a caller sends one batch replacing `h` to name none, then deleting the author
- **THEN** the answer is 409 `in-use` naming `h`, and `h` and the author are unchanged

#### Scenario: unlink, then delete
- **GIVEN** the same shelf and author
- **WHEN** the caller sends the replace of `h` as one request, then the author's delete
- **THEN** both succeed and the author is gone

#### Scenario: too many operations
- **WHEN** a caller sends one more operation than `max_roots`
- **THEN** the answer is 413 `payload-too-large` without `Operation-Index`, and nothing is written

### Requirement: Trusted code acts as a principal without a token

`kit.require_principal(tenant, principal, action)` SHALL answer an `Authorised` for `principal` on
the tenant whose IRI is `tenant`, whose `checked_target` is that IRI and whose global roles are
none, after the check `require` makes: the principal's grants and prohibitions in the tenant, read
at the call. It SHALL verify no token and SHALL trust its caller to name the principal. It SHALL
refuse as `require` does: `NotFound` when the tenant has no access record, is not active, or the
principal can see nothing of it; `Forbidden` when a Prohibition forbids `action` on the tenant or
the principal may see it but not take `action`. A role the principal holds only through a token
SHALL NOT count. Its answer SHALL be accepted by `kit.collaboration` and `kit.authorise` as the
answer of `require` is, so a collaboration opened with it lists members and collections filtered
by that principal's `read` access, as a request's does.

#### Scenario: a job reads the members of a collection as a member
- **GIVEN** a member who may read tenant T, and a collection of T that names b1 and whose rule selects b2 and b3, where a Prohibition forbids the member to read b1 and b3
- **WHEN** a job asks for the member's READ on T and reads the collection's members through a collaboration
- **THEN** it gets b2, with a hidden count of 1

#### Scenario: a job lists the collections of an aggregate
- **GIVEN** a member who may read tenant T, and an aggregate of T held by two collections the member may read
- **WHEN** a job acting as the member reads the collections of the aggregate
- **THEN** it gets both collections, with a hidden count of 0

#### Scenario: a principal who lost the tenant
- **GIVEN** a principal whose grant in tenant T was removed after its job was queued
- **WHEN** the job asks for the principal's READ on T
- **THEN** it raises `NotFound`

#### Scenario: a prohibited action
- **GIVEN** a member of tenant T on whom a Prohibition forbids `modify` on T
- **WHEN** a job asks for the member's MODIFY on T
- **THEN** it raises `Forbidden`

#### Scenario: no global role
- **GIVEN** a principal with no grant in tenant T, who reads every tenant only through a system role of its token
- **WHEN** a job asks for that principal's READ on T
- **THEN** it raises `NotFound`

### Requirement: A collaboration and a session name their tenant

`Collaboration.tenant` SHALL be the IRI of the tenant the collaboration was opened for, equal to
`caller_access.tenant` of the `Authorised` it was opened with. `Session.tenant` SHALL be the IRI of
the tenant whose database the session reads and writes, or the application IRI for an application
session. Both SHALL be read-only.

#### Scenario: the tenant of a collaboration
- **GIVEN** an `Authorised` answered by `require_aggregate` for a book of tenant T
- **WHEN** the consumer opens a collaboration with it
- **THEN** the collaboration's tenant is T

#### Scenario: the tenant of a session
- **GIVEN** a session opened by `kit.session` on tenant T
- **WHEN** the consumer reads its tenant
- **THEN** it is T, and setting it raises `AttributeError`

### Requirement: A read body goes back unchanged

For every aggregate class written by clients, and for the tenant root, the JSON body a read
answers SHALL be accepted unchanged by the generic replace with the read's `ETag` in `If-Match`,
and as the body of a `PUT` operation of a batch: its `id`, its `type` and the `id` and `type` of
its parts included. `type` SHALL stay writable: a create may name the route's class or one of its
subclasses, a replace only the class the aggregate is stored as, by the name or the IRI a read
gives, and any other `type` SHALL answer 422 `invalid-body`. The generated class of an aggregate
SHALL validate the body a read of that class answers: a top-level `type` equal to the class's name
SHALL be accepted and dropped, and any other `type` SHALL be refused, unless the class has a field
of its own named or aliased `type`.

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

### Requirement: A route serves its class's subclasses as themselves

The generic route of a class SHALL serve an aggregate stored as a descendant of that class as the
class it is stored as, the most specific class of the route's class and its descendants among its
stored types: a read, the answer of a create or a replace, a listing item and a collection's member
SHALL carry that class's `type` and slots. A listing of a class SHALL include the aggregates of its
descendants. Its filters and sort SHALL take every listable slot of the class, as the class
declares it, unless a concrete class of the family holds it as not listable (internal,
bookkeeping or an owned part), and any other slot listable on a concrete descendant that every concrete class of the
family inducing it induces as listable with the same predicate, range and multiplicity; any other
slot SHALL answer 400 `bad-query`. A filter through references SHALL take these slots on its first
hop only. An equality or contains filter SHALL never match an aggregate without a value for the
slot, `absent` SHALL match it whatever its class, and a sort SHALL place it as an aggregate with no
value. A create SHALL accept a body whose `type` names the route's class or a descendant that the
route serves (one whose most specific served root is the route's class), single or in a batch, and
SHALL mint the IRI the route reads. A create whose body, of any media type, names a descendant
served by a route of its own (among its root types, one whose most specific served root is another class) SHALL answer 422
`invalid-body` naming that route's path, and SHALL store nothing. For a route whose class has
descendants, the OpenAPI document SHALL give the create request body as `anyOf` the write forms of
the concrete classes of the family that the route serves (as "A create or replace body asks only
what the client sends" states), the replace request body as `anyOf` the write forms of every
concrete class of the family, the answers and the listing items as `anyOf` the concrete classes
of the family, and its filter and sort parameters SHALL be the family's; for any other route they
SHALL be those of its one class.

#### Scenario: a subclass read through its parent's path
- **GIVEN** a special issue, a kind of magazine with no path of its own, stored under the magazines' path with a theme
- **WHEN** a client reads it through the magazines' path
- **THEN** the body's `type` is `SpecialIssue` and it holds the theme

#### Scenario: the parent's listing
- **GIVEN** the special issue
- **WHEN** a client lists the magazines
- **THEN** the special issue is listed as a special issue and counted in the total

#### Scenario: a filter on the subclass's own slot
- **GIVEN** the special issue with the theme `snow` and a plain magazine
- **WHEN** a client lists the magazines filtered by `theme` equal to `snow`
- **THEN** only the special issue is listed

#### Scenario: absent on the subclass's own slot
- **GIVEN** the special issue with a theme and a plain magazine
- **WHEN** a client lists the magazines with `absent=theme`
- **THEN** only the plain magazine is listed

#### Scenario: a sort on the subclass's own slot
- **GIVEN** the special issue with a theme and a plain magazine
- **WHEN** a client lists the magazines sorted by `theme`
- **THEN** the plain magazine comes first

#### Scenario: the OpenAPI lists the family
- **WHEN** a client reads the OpenAPI document
- **THEN** the magazines' create body is `anyOf` `MagazineWrite` and `SpecialIssueWrite`, their answers `anyOf` `Magazine` and `SpecialIssue`, the listing takes a `theme` filter, and the books' bodies are `BookWrite` and their answers `Book`

#### Scenario: the OpenAPI create body leaves out a subclass served elsewhere
- **WHEN** a client reads the OpenAPI document
- **THEN** the shelves' create body names `ShelfWrite` and `SpecialShelfWrite` and not
  `StudyShelfWrite`, and the shelves' answers include `StudyShelf`

#### Scenario: a member of a collection
- **GIVEN** a shelf naming the special issue
- **WHEN** a client reads the shelf's members
- **THEN** the special issue is a member, as a special issue

#### Scenario: a subclass created through its parent's path
- **WHEN** a client creates a magazine with a body whose `type` names `SpecialIssue`
- **THEN** the answer is 201, the body is a special issue, and it is read back at its `Location`

#### Scenario: a subclass with a path of its own created through its parent's path
- **WHEN** a client creates a shelf with a body whose `type` names `StudyShelf`, alone or as a
  `POST` operation of a batch, or with a JSON-LD body whose root is typed both `SpecialShelf` and
  `StudyShelf`
- **THEN** the answer (or that operation's result) is 422 `invalid-body` naming `study-shelves`,
  and no shelf is stored

#### Scenario: the class's own slot stays filterable
- **GIVEN** a class whose descendant declares one of the class's own slots with another range
- **WHEN** its listing is filtered or sorted on that slot
- **THEN** the filter and the sort apply, typed by the class

#### Scenario: a slot a descendant hides is not filterable
- **GIVEN** a class whose concrete descendant holds one of the class's own slots as internal
- **WHEN** its listing is filtered on that slot
- **THEN** the answer is 400 `bad-query`

### Requirement: A replace keeps the class of the aggregate it replaces

A generic replace, through the single route or as a `PUT` operation of a batch, SHALL store the
aggregate as the class it is stored as, the most specific class of the route's class and its
descendants among its stored types. A body that names no `type` SHALL be read as that class, its
slots included. A body whose `type` names any other class SHALL answer 422 `invalid-body` and
change nothing. A route whose class has no descendant SHALL read the store no more than before.

#### Scenario: a subclass replaced without type stays the subclass
- **GIVEN** a special issue, a kind of magazine with no path of its own, stored under the magazines' path
- **WHEN** a client replaces it through the magazines' path with a body that names no `type`
- **THEN** the answer is 200 and the aggregate is still a special issue

#### Scenario: the subclass's own slot without type
- **GIVEN** the special issue
- **WHEN** a client replaces it through the magazines' path with a body that sets its `theme` and names no `type`
- **THEN** the answer is 200 and the special issue holds the new `theme`

#### Scenario: a type naming another class of the family
- **GIVEN** the special issue
- **WHEN** a client replaces it with a body whose `type` names `Magazine`
- **THEN** the answer is 422 `invalid-body` and the special issue is unchanged

#### Scenario: in a batch
- **GIVEN** the special issue
- **WHEN** a batch holds one `PUT` operation of it through the magazines' path, with a body that names no `type`
- **THEN** the answer is 200 with one result of status 200, and the aggregate is still a special issue

### Requirement: The router moves an aggregate along its workflow

For every served aggregate root whose class follows a workflow, service-written roots included,
the router SHALL serve `POST /{tenant_segment}/{t}/{rp_path}/{id}/transitions`, taking a JSON body
`TransitionRequest` (`target_state`, the name of a state, required; `comment`, optional) and a
required `If-Match`. It SHALL admit a caller who may read the aggregate, and SHALL then make the
move exactly as `Collaboration.transition` does, with its refusals, and with no write transformer
and no aggregate validator. A move SHALL answer `200` with the aggregate's document, as a read
represents it, and its `ETag`. A refusal SHALL be the problem response the other generic routes
give for the same error: `403` for a missing role of the edge or a Prohibition, `404` when the
caller sees nothing of the aggregate or the IRI holds another class, `409` for a stale version or
no such edge or state, `415` for a body that is not JSON, `422` for a body that does not fit
`TransitionRequest` or a required comment missing, `428` without `If-Match`; nothing SHALL change
on a refusal. A class under no workflow SHALL have no such route. On a parent's route, a stored
aggregate of a subclass SHALL move by the workflow its stored class follows. The OpenAPI document
SHALL describe the operation.

A class the consumer names in `install_service`'s `declined_moves` SHALL have no such route and no
such operation in the OpenAPI document; its `GET …/transitions` SHALL stay. A name that is not a
served root class under a workflow SHALL stop `install_service` with a `ValueError` naming it.

#### Scenario: a librarian sends a book to review
- **GIVEN** a book in `draft` and a caller granted `librarian`
- **WHEN** it posts `{"target_state": "in_review"}` to the book's `transitions` with the book's `ETag` in `If-Match`
- **THEN** the answer is 200 with the book in `in_review` and a new `ETag`

#### Scenario: a reviewer who may not edit accepts the book
- **GIVEN** a book in `in_review`, an edge from `in_review` to `accepted` for `reviewer`, and a
  caller granted only `reviewer`, which may read but not modify
- **WHEN** it posts `{"target_state": "accepted"}` with the book's `ETag`
- **THEN** the answer is 200 with the book in `accepted`
- **AND** the same caller's `PUT` of the book answers 403

#### Scenario: a role not on the edge
- **GIVEN** a book in `in_review`, the edge to `accepted` for `reviewer` only, and a caller
  granted only `librarian`
- **WHEN** it posts `{"target_state": "accepted"}` with the book's `ETag`
- **THEN** the answer is 403 and the book stays in `in_review`

#### Scenario: a stale version
- **GIVEN** a book moved since the caller read its `ETag`
- **WHEN** the caller posts a move with the `ETag` it read
- **THEN** the answer is 409 and the book's state is unchanged

#### Scenario: no If-Match
- **WHEN** a caller posts a move with no `If-Match`
- **THEN** the answer is 428 and nothing changes

#### Scenario: a required comment missing
- **GIVEN** a book in `in_review`, and the edge back to `draft` requires a comment
- **WHEN** a caller holding the edge's role posts `{"target_state": "draft"}` with the book's `ETag`
- **THEN** the answer is 422 and the book stays in `in_review`

#### Scenario: a subclass moved on its parent's route
- **GIVEN** a served root under a workflow, and an aggregate of a subclass of it stored through the parent's route
- **WHEN** a caller holding the edge's role posts a move to the parent's route with the aggregate's `ETag`
- **THEN** the answer is 200 with the aggregate, still of the subclass, in the target state
- **AND** the move follows the workflow the subclass follows, its own when it names one

#### Scenario: a class under no workflow
- **GIVEN** a served root whose class follows no workflow
- **WHEN** a caller posts a move to one of its aggregates, or reads its moves
- **THEN** each answer is 404 and the OpenAPI document describes neither operation for that class

#### Scenario: a declined move is not served
- **GIVEN** a service that names a class under a workflow in `declined_moves`
- **WHEN** a caller posts a move to one of its aggregates
- **THEN** the answer is 405 and the aggregate's state is unchanged
- **AND** the OpenAPI document describes no move for that class and still describes its moves' history
- **AND** a move of another class under the workflow still answers 200

#### Scenario: the consumer's own move on a declined path
- **GIVEN** a class in `declined_moves` and a consumer route `POST …/transitions` for it added after `install_service`
- **WHEN** a caller posts to it
- **THEN** the consumer's route answers

#### Scenario: a declined name that cannot be declined
- **WHEN** `declined_moves` names a class the schema does not serve, or a served class under no workflow
- **THEN** `install_service` raises `ValueError` naming it

### Requirement: The moves of an aggregate follow a comment's audience

`Collaboration.transitions`, `GET {member}/transitions` and `rpTransitions` SHALL name the comment of
a move only to a caller whose thread shows it when the moves are read. To any other caller, and to
everyone once the comment is removed, the move SHALL be listed as one made without a comment, with
its states, its time and who made it.

#### Scenario: a move whose comment is limited or removed since
- **GIVEN** a book moved with a comment, and the comment since limited to librarians, or removed
- **WHEN** a librarian and a reader ask for the book's moves
- **THEN** both are given the move, and it names the comment to whom its thread shows it only

### Requirement: The router serves an aggregate's moves

For every served aggregate root whose class follows a workflow, service-written roots included,
the router SHALL serve `GET /{tenant_segment}/{t}/{rp_path}/{id}/transitions`, answering a
`TransitionPage`: one page (`limit`, `offset`, as a listing pages) of the `Transition` records that
`Collaboration.transitions` lists for the aggregate, oldest first, each as the caller is told of it,
and `total`, the number of records before the page is cut. It SHALL admit a caller who may read the
aggregate, and SHALL refuse as the referrers route does: `400` for a query that holds anything but
`limit` and `offset` in range, `403` when the caller sees the aggregate but may not read it, `404`
when the caller sees nothing of it, or nothing of the route's class is stored at the IRI. The answer
SHALL be JSON. The OpenAPI document SHALL describe the operation.

#### Scenario: the moves of a book
- **GIVEN** a book moved from `draft` to `in_review` by p1, then to `accepted` by p2
- **WHEN** a caller who may read the book gets its `transitions`
- **THEN** the answer is 200 with two records in that order, naming p1 and p2 and the states, and `total` 2

#### Scenario: a page of the moves
- **GIVEN** the same book
- **WHEN** the caller gets its `transitions` with `limit=1&offset=1`
- **THEN** the answer holds the move to `accepted` only, and `total` 2

#### Scenario: a book never moved
- **GIVEN** a book stored in `draft` and never moved
- **WHEN** a caller who may read it gets its `transitions`
- **THEN** the answer is 200 with no record and `total` 0

#### Scenario: a sort is refused
- **WHEN** a caller gets a book's `transitions` with `sort=id`
- **THEN** the answer is 400

#### Scenario: a deleted book
- **GIVEN** a book with two moves, then deleted
- **WHEN** a caller gets its `transitions`
- **THEN** the answer is 404

### Requirement: The router serves the collections that hold an aggregate

When some aggregate class the router serves mixes in `ReferenceCollection`, for every aggregate
class it serves, service-written ones included, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/collections`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`; when no class does, no such route SHALL exist. The route SHALL take `limit` and `offset` with the listings'
bounds and SHALL answer `400 bad-query` to any other parameter. It SHALL answer, as JSON, a page
with `collections`, `total`, `limit`, `offset` and `hidden_count`. The collections SHALL be those
`Collaboration.collections_of` returns for the aggregate, less those with no stored aggregate,
ordered by IRI, each with its IRI, its class, `by_rule`, and the `rp_path` and `id` it is served at
(both or neither, as for a referrer). Its class SHALL be the most specific of the collection
classes it is stored as (one that none of the others descends from, through `is_a` or a mixin; of
two unrelated ones, the first by schema name), and its `rp_path` SHALL be that of the most specific
served class it descends from or is (of two unrelated ones, the first by schema name), the path at
which the router reads it. `by_rule` SHALL be true when the collection holds the
aggregate by its rule and does not name it, and false otherwise. `total` SHALL count the
collections listed over all pages, and `hidden_count` SHALL be the `hidden_count` of
`collections_of`; both SHALL be the same on every page of an unchanged tenant. A collection the
caller may not read SHALL NOT appear on any page. An `id` with no stored aggregate of the route's
class SHALL answer 404. The OpenAPI document SHALL show the route for every aggregate class of a
schema with collections.

#### Scenario: by name and by rule
- **GIVEN** a poetry book named by shelf s1 and selected by the rule of shelf s2, and a reader who may read all three
- **WHEN** the reader reads the book's collections
- **THEN** the page holds s1 with `by_rule` false and s2 with `by_rule` true, each with its class `Shelf`, `rp_path` `shelves` and `id`, with `total` 2 and `hidden_count` 0

#### Scenario: a collection that names and selects
- **GIVEN** a poetry book that shelf s1 names and whose rule also selects it
- **WHEN** a reader reads the book's collections
- **THEN** the page holds s1 once, with `by_rule` false

#### Scenario: a hidden holder
- **GIVEN** the poetry book of the first scenario, and a reader who may not read s2
- **WHEN** the reader reads the book's collections
- **THEN** the page holds s1 only, `hidden_count` is 1, and s2's IRI is nowhere in the answer

#### Scenario: pages keep their counts
- **GIVEN** a book held by three shelves the reader may read and one it may not
- **WHEN** the reader reads the book's collections with `limit=2&offset=2`
- **THEN** the page holds the third shelf by IRI, `total` is 3 and `hidden_count` is 1

#### Scenario: no aggregate of the route's class
- **WHEN** a reader reads the collections of an `id` under `books` that holds no book
- **THEN** the answer is 404 `not-found`

#### Scenario: a refused query
- **WHEN** a reader reads a book's collections with `sort=label`, with `by_rule=true` or with `limit=0`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a schema without collections
- **GIVEN** a service none of whose served classes mixes in `ReferenceCollection`, whether or not its schema imports `rp_collections`
- **WHEN** a reader reads a stored aggregate's collections
- **THEN** the answer is 404, and the OpenAPI document has no collections operation

#### Scenario: the contract shows the route for each served class
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** it has the collections operation under the path of every served aggregate class, with `limit` and `offset`, answering `CollectionPage`

#### Scenario: a holder of a subclass collection
- **GIVEN** the collection class `SpecialShelf`, derived from `Shelf` with no path of its own, and a book named by a special shelf
- **WHEN** a reader reads the book's collections
- **THEN** the holder's class is `SpecialShelf`, and its `rp_path` is `shelves` with its `id`

#### Scenario: a holder of a subclass collection with a path of its own
- **GIVEN** the collection class `StudyShelf`, derived from `Shelf` and served at `study-shelves`, and a book named by a study shelf
- **WHEN** a reader reads the book's collections
- **THEN** the holder's class is `StudyShelf`, and its `rp_path` is `study-shelves` with its `id`

#### Scenario: a holder stored as a class and its parent
- **GIVEN** a holder whose stored types are `Shelf` and `StudyShelf`
- **WHEN** a reader reads the collections of a book it names
- **THEN** the holder's class is `StudyShelf` and its `rp_path` is `study-shelves`

### Requirement: A write body is a bounded JSON object that sets no internal slot

A write body, plain JSON or JSON-LD, SHALL be a JSON object: a body that is not valid JSON, or not
an object, SHALL be refused as an invalid body (422), and a body holding more objects and list
values than the limit `max_document_nodes` (default 10000) SHALL be refused as too large (413
`payload-too-large`), before anything is written. A slot annotated `internal` is written by the
toolkit only: the slots a client writes, and so the slots a write transformer may set, SHALL be the
class's slots other than its internal ones, and a body that gives an internal slot a value SHALL be
refused as an invalid body naming the slot, before anything is written. A replace whose body leaves
out a slot the client does not write (the workflow state, the assignees, an activity root's
toolkit-filled slots, an internal slot) SHALL be accepted and SHALL keep that slot's stored value.

#### Scenario: a body that is not a JSON object
- **WHEN** a body `[1, 2]`, or one that is not valid JSON, is read
- **THEN** it is refused as an invalid body; the body `{"label": "x"}` is read as that object

#### Scenario: a body over the bound
- **GIVEN** `max_document_nodes` 3
- **WHEN** a body holding an object whose list holds three objects is read
- **THEN** it is refused as too large, not as an invalid body

#### Scenario: a JSON-LD body that sets an internal slot
- **GIVEN** the scan class, whose `file_key` is internal
- **WHEN** a JSON-LD create body for a scan gives `rp:fileKey` a value
- **THEN** it is refused as an invalid body naming `file_key`

#### Scenario: the slots a client writes
- **WHEN** the slots a client writes are listed for the book class and for the scan class
- **THEN** the book's hold `label`, `written_by` and `chapters`, and the scan's hold `label` and
  not `file_key`

#### Scenario: a replace without the read-only keys keeps their values
- **GIVEN** a book moved to review and assigned, a review (an activity root), and a tenant
- **WHEN** each is replaced with the body read minus its workflow state and assignees, its
  toolkit-filled slots, or its internal slots, and a changed description
- **THEN** the replace is accepted, the description changes, and the left-out slots keep their
  stored values

### Requirement: A reference in a write body names a stored aggregate of its class

A missing thing named in the URL path SHALL answer 404 `not-found`; a value in a write body that
names a missing, wrong-class or unreadable aggregate SHALL answer 422 `invalid-body` naming the
slot, and nothing SHALL be stored. This SHALL hold for every reference slot whose range is a tenant
aggregate class, including a dependent part's pointer to its whole, on the create and replace
routes and on the transaction routes. A value SHALL be valid when it is an aggregate IRI of the
writing tenant that is stored as an aggregate of the slot's range class or of a class derived from
it. The check SHALL run at the write, inside the transaction, as one batched read of all distinct
reference values of the body. A target written by the same commit SHALL count as stored, in any
order within the commit, and SHALL be checked the same way (class, tenant, nesting); a target the
same commit removes SHALL NOT count. A slot whose range is the tenant root SHALL accept the tenant
root's IRI only, never the tenant's access-record IRI. The upload routes of a file aggregate SHALL
check its document body the same way. A target read from the store SHALL still be present when the
commit lands: a target removed by a concurrent commit between the check and the commit SHALL make
the commit answer 409 `conflict`, and nothing SHALL be stored. A value that names no stored aggregate, one
of another class and one the caller may not read SHALL answer the same 422 with the same `detail`
text, so that the answer reveals no existence.

#### Scenario: a reference to a stored aggregate of the slot's class
- **GIVEN** a stored author and a slot `written_by` ranging over the author class
- **WHEN** a client creates a book whose `written_by` is that author's IRI
- **THEN** the answer is 201 and the book is stored with that reference

#### Scenario: a reference to a stored aggregate of a derived class
- **GIVEN** a stored aggregate of a class derived from a slot's range class
- **WHEN** a client creates an aggregate whose slot names it
- **THEN** the answer is 201 and the reference is stored

#### Scenario: a reference to no stored aggregate
- **GIVEN** a well-formed aggregate IRI of the tenant that no aggregate holds
- **WHEN** a client creates a book whose `written_by` is that IRI
- **THEN** the answer is 422 `invalid-body` naming `written_by`, and no book is stored

#### Scenario: a reference to an aggregate of another class
- **GIVEN** a stored book, and the slot `written_by` ranging over the author class
- **WHEN** a client creates a book whose `written_by` is that book's IRI
- **THEN** the answer is 422 `invalid-body` naming `written_by` with the same `detail` as for a missing aggregate, and nothing is stored

#### Scenario: a reference to an aggregate the caller may not read
- **GIVEN** a stored author on which the caller holds no `read`
- **WHEN** the caller creates a book whose `written_by` is that author's IRI
- **THEN** the answer is 422 `invalid-body` naming `written_by` with the same `detail` as for a missing aggregate or one of another class, and nothing is stored

#### Scenario: the access record's IRI in a slot over the tenant root
- **GIVEN** a slot whose range is the tenant root
- **WHEN** a client writes an aggregate whose slot is the tenant's access-record IRI
- **THEN** the answer is 422 `invalid-body` naming the slot, and the tenant root's own IRI in that slot is accepted

#### Scenario: a commit names an aggregate it writes
- **WHEN** one commit writes an author and a book whose `written_by` names that author, in either order
- **THEN** the commit succeeds and both are stored

#### Scenario: a transaction names an aggregate it removes
- **GIVEN** a stored author
- **WHEN** one transaction deletes that author and creates a book whose `written_by` names it
- **THEN** the answer is 422 `invalid-body` naming `written_by`, and nothing is written

#### Scenario: a target removed by a concurrent commit
- **GIVEN** a stored author
- **WHEN** a client's write names that author and another commit deletes the author after the check and before the write commits
- **THEN** the write answers 409 `conflict` and nothing of it is stored

#### Scenario: the check on every write route
- **GIVEN** a reference to no stored aggregate
- **WHEN** it is sent on a create, on a replace, in a transaction operation and in the document body of a file upload
- **THEN** each answers 422 `invalid-body` naming the slot, and nothing is stored

### Requirement: Concurrent requests never fail on the JSON-LD processor

The service SHALL call its JSON-LD processor (pyld) through one module of the library, which SHALL
run one processor call at a time in the process, so that requests served at the same time never
share the processor's caches while one of them updates them. This SHALL hold for every JSON and
JSON-LD representation, every JSON-LD request body, every JSON-LD file loaded into a graph, and
the expansion of listing filter values. No other module of the library SHALL import the
processor; the import contract `pyld-only-through-the-jsonld-module` SHALL enforce it.

#### Scenario: parallel pages of a listing all answer
- **GIVEN** a tenant holding 40 books, and a processor whose caches keep two entries
- **WHEN** a reader asks for 8 pages of 5 books at once, as plain JSON or as JSON-LD
- **THEN** every page answers 200, and the 8 pages together hold the 40 books once each

#### Scenario: parallel reads of one book all answer
- **GIVEN** the same tenant and processor
- **WHEN** a reader reads one book 16 times at once as JSON-LD
- **THEN** every read answers 200 with the same book

#### Scenario: parallel JSON-LD writes all succeed
- **GIVEN** the same tenant and processor
- **WHEN** a writer creates 8 books at once, each body written as JSON-LD
- **THEN** every create answers 201 and the tenant holds 48 books

#### Scenario: a module that imports the processor itself
- **GIVEN** a module of the library other than the JSON-LD module that imports pyld
- **WHEN** the architecture check runs
- **THEN** it fails naming the contract `pyld-only-through-the-jsonld-module`

### Requirement: The router serves a tenant's prefix declarations

When the schema imports `rp_prefixes`, the router SHALL serve `GET` and `POST
/{tenant_segment}/{t}/rp-prefixes` and `PUT` and `DELETE /{tenant_segment}/{t}/rp-prefixes/{id}`;
when it does not, none of these routes SHALL exist. `GET` SHALL need `read` on the tenant and answer
every declaration with its id, prefix, namespace and version, sorted by prefix, unpaged. `POST`,
`PUT` and `DELETE` SHALL need `modify` on the tenant. `POST` SHALL answer 201 with the entry and its
`ETag`; `PUT` and `DELETE` SHALL need `If-Match`, answering 428 without it and 409 when it names
another version. A rule of form SHALL answer `422 invalid-prefix-declaration` and a held prefix
`409 prefix-taken`, each a problem whose JSON key `field` names the field, with a detail naming the
value sent. A body of another media type than JSON SHALL answer 415; a JSON body that does not
parse, lacks a field or has another SHALL answer `422 invalid-body`; an `id` that
is not a declaration of the tenant SHALL answer 404. Each listed entry SHALL carry the `id` its
`PUT` and `DELETE` paths take. The OpenAPI document and the served TypeScript SHALL carry the body, the entry,
the list and the problem.

#### Scenario: create then list
- **GIVEN** a member allowed to modify the tenant
- **WHEN** the member creates `epo` for `http://data.europa.eu/a4g/ontology#` and lists the declarations
- **THEN** the create answers 201 with a version, and the list holds `epo` with that version

#### Scenario: a refused field
- **GIVEN** a member allowed to modify the tenant
- **WHEN** the member creates `ex` for `example.org/`
- **THEN** the answer is 422 `invalid-prefix-declaration` with `field` `namespace_iri`

#### Scenario: replace and delete need the current version
- **GIVEN** a declaration at version v1 that was replaced since, now at v2
- **WHEN** a member deletes it without `If-Match`, then with v1, then with v2
- **THEN** the answers are 428, 409 and 204

#### Scenario: no module, no route
- **GIVEN** a schema that does not import `rp_prefixes`
- **WHEN** a reader lists the tenant's prefix declarations
- **THEN** the answer is 404 and the OpenAPI document has no prefix operation

### Requirement: A consumer rule learns that a hidden aggregate refers to the root it guards

The reader an aggregate validator, a delete validator or a write transformer receives SHALL answer,
through `any_hidden_referrer(cls, slot)`, whether at least one aggregate of the root class `cls` or
of a class derived from it, in the write's tenant, that the writer may not read, states the IRI of
the root the reader guards (the root being written, or being removed) as a value of its own slot
`slot`. It SHALL take no value from the rule, and SHALL answer only `True` or `False`: no IRI, no
number. It SHALL answer `False` when the write has no caller (every aggregate is readable). It SHALL
read the store as committed and record no version or absence guard. For an aggregate validator and
a delete validator it SHALL leave out a root the transaction removed earlier, and SHALL judge a root
the transaction added or replaced earlier as the store holds it; for a write transformer it SHALL
judge every aggregate as the store holds it. A
dotted slot SHALL raise `BadQuery`, and a slot whose type does not take an IRI as text SHALL raise
`BadQuery` naming the slot and the class, each before any query; a `cls` that is no aggregate root
with a path SHALL raise `ValueError`, and a slot the class does not have SHALL raise `BadQuery`, as
`find` does. `find`'s answers SHALL NOT change.

#### Scenario: a hidden aggregate refers to the root
- **GIVEN** a stored `Book` the writer may not read, standing on shelf `s1`, and a rule for `Shelf` that refuses when `reader.find(Book, shelf=new.id)` is not empty or `reader.any_hidden_referrer(Book, "shelf")` is true
- **WHEN** the writer replaces shelf `s1`
- **THEN** the rule refuses and the shelf is unchanged

#### Scenario: only readable referrers
- **GIVEN** a stored `Book` the writer may read, standing on shelf `s1`, and no other book on it
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")` during a replace of `s1`
- **THEN** it answers `False`, and `reader.find(Book, shelf=new.id)` answers that book

#### Scenario: a hidden referrer by another slot or of another class
- **GIVEN** a stored aggregate the writer may not read that refers to shelf `s1` through another slot than `shelf`, or that is not a `Book`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")` during a replace of `s1`
- **THEN** it answers `False`

#### Scenario: a hidden referrer of a derived class
- **GIVEN** a stored `SpecialIssue` (a `Magazine`) the writer may not read, whose `description` is the IRI of shelf `s1`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Magazine, "description")` during a replace of `s1`
- **THEN** it answers `True`

#### Scenario: a referrer changed earlier in the same unit of work
- **GIVEN** a unit of work that replaces the readable book `b1`, either moving it onto shelf `s1` or renaming it while it stands on `s1`, then replaces `s1`
- **WHEN** the shelf's rule calls `reader.find(Book, shelf=new.id)` and `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** neither reports `b1`: `find` leaves out a root the unit of work changed, and `b1` is not hidden

#### Scenario: a write with no caller
- **GIVEN** a stored `Book` standing on shelf `s1`, and a unit of work with no caller that replaces `s1`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** it answers `False`

#### Scenario: the hidden referrer was removed in the same transaction
- **GIVEN** a unit of work that removes the hidden `Book` standing on shelf `s1`, then replaces `s1`
- **WHEN** the shelf's rule calls `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** it answers `False`

#### Scenario: a delete rule
- **GIVEN** a stored `Book` the writer may not read, standing on shelf `s1`
- **WHEN** a delete rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")` during the removal of `s1`
- **THEN** it answers `True`

#### Scenario: a slot that cannot hold the root
- **WHEN** a rule calls `reader.any_hidden_referrer(Book, "published")` on a date slot, or `reader.any_hidden_referrer(Book, "shelf.label")`
- **THEN** it raises `BadQuery`, before any query

#### Scenario: no caller still refuses an unknown slot
- **GIVEN** a unit of work with no caller that replaces shelf `s1`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "no_such_slot")`
- **THEN** it raises `BadQuery`, as `find` does

### Requirement: A create or replace body asks only what the client sends

The OpenAPI document SHALL declare the JSON body of the generic create and replace of a served class
as the write form `<Class>Write` of the class (for a class with subclasses served at its path,
`anyOf` the write forms of the family), and every answer as the class itself; a class with no write
form (one of another target's schemas) SHALL keep its class as its body. The write forms are those
"A class names the slots its writes derive" (`rp-generation`) generates; what a derived slot leaves
out is proven there, on the generated forms. The service SHALL refuse to start, naming the class
and the slots, when a class written through the generic routes has derived slots and no write
transformer applies to it. What a write accepts, refuses and stores SHALL NOT change.

#### Scenario: a class without derived slots
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** the create and replace bodies of `books` name `BookWrite`, which requires `label` and not `id`, its `chapters` items name `ChapterWrite`, which does not require `id`, and the read, create and replace answers name `Book`, which requires both

#### Scenario: a family's bodies
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** the create and replace bodies of `magazines` are `anyOf` `MagazineWrite` and `SpecialIssueWrite`

#### Scenario: a derived slot with no transformer
- **GIVEN** a schema whose `Book` carries `rp_derived: label`
- **WHEN** the service starts with no write transformer that applies to `Book`
- **THEN** it refuses to start, naming `Book` and `label`

### Requirement: A route that repeats a toolkit route stops the start

When the service starts, a route registered after `install_service` whose method and path (its
parameter names aside) equal those of a route the toolkit mounted SHALL stop the start with a
`ValueError` naming the method and the path, before any database is created or migrated. Routes
registered before `install_service`, routes with another method, and mounted applications SHALL
not stop it.

#### Scenario: a later route repeats the move
- **GIVEN** a service that declines no move, and a consumer route `POST …/transitions` of a class under a workflow, added after `install_service` with other parameter names
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming `POST`, the path and `declined_moves`
- **AND** no database was created

#### Scenario: a later included router repeats the move
- **GIVEN** a consumer router holding `POST …/transitions` of a class under a workflow, included after `install_service`
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming `POST` and the path

#### Scenario: a later route repeats another generic route
- **GIVEN** a consumer route `PUT` on an aggregate's member path, added after `install_service`
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming `PUT` and the path

#### Scenario: routes that do not clash
- **GIVEN** a later `PATCH` on an aggregate's member path, a later `GET` on a path the toolkit does not serve, and a mounted application
- **WHEN** the service starts
- **THEN** it starts

#### Scenario: an earlier route keeps overriding
- **GIVEN** a consumer route `POST …/transitions` registered before `install_service`
- **WHEN** the service starts and a caller posts to it
- **THEN** it starts and the consumer's route answers

#### Scenario: a prefix
- **GIVEN** a service installed with `prefix="/api"` and a later clashing route under `/api`
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming the full path

### Requirement: A listing answers summaries on request

A listing SHALL accept `fields`, a comma-separated list of slots, and SHALL then answer each item
as a summary (capability `rp-catalogue`) whose summary slots are exactly those named; `fields`
with no slot SHALL give the class's summary slots. Filters, sort, paging, `total` and access SHALL
be those of the same listing without `fields`. `created` and `modified` SHALL be accepted as
"A listing sorts by an aggregate's creation and modification times" states. Any other slot the
class's listing does not take (an owned part, an internal or bookkeeping slot, or an unknown name)
SHALL answer `400 bad-query` naming it, as a filter on it does; `fields` given more than once SHALL
answer `400 bad-query`. A summary listing SHALL be answered as JSON only (or as the NDJSON
stream); any other `Accept`, JSON-LD included, SHALL answer 406. Its items' keys SHALL follow a
write's answer (`WriteResult`): `iri` the IRI, `type` the class name, `id` the path segment.
`fields` SHALL be a reserved parameter name, as `sort`, `limit`,
`offset` and `absent` are.

#### Scenario: a page of book summaries with two slots
- **GIVEN** three books
- **WHEN** books are listed with `fields=isbn,written_by&limit=2`
- **THEN** the page holds two summaries, each with `iri`, `type`, `label`, `rp_path`, `id`,
  `isbn` and `written_by` and no other slot, and the total is 3

#### Scenario: the class's own summary slots
- **GIVEN** `Loan` marks `lends` and `description` as summary slots
- **WHEN** loans are listed with `fields=`
- **THEN** each item is a summary with `lends` and `description` beside its identity

#### Scenario: the default summary of a class that marks none
- **GIVEN** `Book`, which marks no summary slot
- **WHEN** books are listed with `fields=`
- **THEN** each item holds `iri`, `type`, `label`, `rp_path` and `id`, and no other slot

#### Scenario: summaries in JSON-LD
- **WHEN** books are listed with `fields=isbn` and `Accept: application/ld+json`
- **THEN** the answer is 406 `not-acceptable`

#### Scenario: a nested part
- **WHEN** books are listed with `fields=chapters`
- **THEN** the answer is 400 `bad-query` naming `chapters`

#### Scenario: an unknown slot
- **WHEN** books are listed with `fields=isbn,colour`
- **THEN** the answer is 400 `bad-query` naming `colour`

#### Scenario: a bookkeeping slot other than the stamps
- **WHEN** books are listed with `fields=creator`
- **THEN** the answer is 400 `bad-query` naming `creator`

#### Scenario: fields given twice
- **WHEN** books are listed with `fields=isbn&fields=written_by`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a subclass's own slot
- **GIVEN** a special issue with the theme `snow` and a plain magazine
- **WHEN** magazines are listed with `fields=theme`
- **THEN** the special issue's summary holds `theme` `snow`, and the plain magazine's holds no
  `theme`

### Requirement: A listing takes any of several IRIs

A listing SHALL accept the repeatable parameter `id=<iri>` and SHALL then answer only the
aggregates at those IRIs, the values ORed, combined with every other filter as filters combine,
paged and counted like any listing, as "Many aggregates are read by IRI" (capability
`rp-catalogue`) states. An IRI that names no aggregate of the listing, or one the caller may not
read, SHALL be left out and not counted. A value that is not an IRI, and more than 50 distinct
values, SHALL answer `400 bad-query`. `id` SHALL be a reserved parameter name.

#### Scenario: three books by IRI
- **GIVEN** books b1, b2 and b3 in IRI order, and book b4
- **WHEN** books are listed with `id=<b3>&id=<b1>&id=<b2>`
- **THEN** the page holds b1, b2 and b3 in that order, total 3

#### Scenario: an unknown IRI
- **WHEN** books are listed with `id=<b1>&id=<an IRI that names no aggregate>`
- **THEN** the page holds b1, total 1

#### Scenario: a hidden IRI
- **GIVEN** a caller with a read Prohibition on b2
- **WHEN** the caller lists books with `id=<b1>&id=<b2>`
- **THEN** the page holds b1, total 1, and has no `hidden_count`

#### Scenario: with another filter
- **GIVEN** b1 of genre fiction and b2 of genre poetry
- **WHEN** books are listed with `id=<b1>&id=<b2>&genre=fiction`
- **THEN** the page holds b1, total 1

#### Scenario: summaries by IRI
- **WHEN** books are listed with `id=<b1>&id=<b2>&fields=isbn`
- **THEN** the page holds the summaries of b1 and b2

#### Scenario: not an IRI
- **WHEN** books are listed with `id=dune`
- **THEN** the answer is 400 `bad-query`

#### Scenario: too many IRIs
- **WHEN** books are listed with 51 distinct `id=` values
- **THEN** the answer is 400 `bad-query`, and 50 distinct values are answered 200

### Requirement: A listing pages by cursor

A listing page that is not the last SHALL carry `next_cursor`, absent on the last page, whether the
listing is a summary listing (one given `fields`) or a full-body one. A listing SHALL accept
`cursor=<next_cursor>` and SHALL then answer the page after the one that gave it, as "A cursor
walks a listing without repeating or skipping" (capability `rp-catalogue`) states; a page reached
by cursor SHALL still answer `total` and `offset`, `total` counted as for any page. A `cursor`
given with `offset`, a cursor the service did not give, and a cursor given with other filters,
another sort, another `fields` or another class than the listing that gave it, a summary
listing's cursor given to a full-body listing or a full-body listing's cursor given to a summary
listing, or after the service's schema changed, SHALL answer `400 bad-query`. The same listing
with its parameters in another order SHALL accept the cursor. `cursor` SHALL be a reserved
parameter name.

#### Scenario: two pages by cursor
- **GIVEN** books b1 to b5 in IRI order
- **WHEN** books are listed with `fields=&limit=3`, then with
  `fields=&limit=3&cursor=<its next_cursor>`
- **THEN** the first page holds b1 to b3 and a `next_cursor`, and the second holds b4 and b5, no
  `next_cursor`, and `total` 5 and an `offset`

#### Scenario: a full-body listing has no cursor
- **GIVEN** books b1 to b5
- **WHEN** books are listed with `limit=5` and no `fields`
- **THEN** the page holds b1 to b5 as full bodies, with no `next_cursor`, as the last page

#### Scenario: a cursor on a full-body listing
- **GIVEN** books b1 to b5 in IRI order
- **WHEN** books are listed with `limit=3` and no `fields`, then with
  `limit=3&cursor=<its next_cursor>`
- **THEN** the first page holds b1 to b3 as full bodies and a `next_cursor`, and the second holds
  b4 and b5 as full bodies, no `next_cursor`, and `total` 5 and `offset` 3

#### Scenario: a cursor of the other kind of listing
- **GIVEN** a `next_cursor` from the books listed with `fields=&limit=2`, and one from the books
  listed with `limit=2`
- **WHEN** books are listed with `limit=2&cursor=<the summary listing's cursor>`, and with
  `fields=&limit=2&cursor=<the full-body listing's cursor>`
- **THEN** each answer is 400 `bad-query`

#### Scenario: a cursor with an offset
- **WHEN** books are listed with `fields=&cursor=<a next_cursor>&offset=2`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a cursor from another query
- **GIVEN** a `next_cursor` from the books listed with `fields=&genre=fiction`
- **WHEN** books are listed with `cursor=<that cursor>` and `<query>`
- **THEN** the answer is 400 `bad-query`, for each of `fields=&genre=poetry`,
  `fields=isbn&genre=fiction` and `fields=&genre=fiction&sort=label`

#### Scenario: a cursor after the schema changed
- **GIVEN** a `next_cursor` from the books listed with `fields=`, and the service restarted with a
  changed schema
- **WHEN** books are listed with `fields=&cursor=<that cursor>`
- **THEN** the answer is 400 `bad-query`

#### Scenario: the same query in another order
- **GIVEN** a `next_cursor` from the books listed with `fields=isbn&genre=fiction&limit=2`
- **WHEN** books are listed with `limit=2&genre=fiction&cursor=<that cursor>&fields=isbn`
- **THEN** the answer is 200 with the next page

#### Scenario: a made-up cursor
- **WHEN** books are listed with `fields=&cursor=abc`
- **THEN** the answer is 400 `bad-query`

### Requirement: Reserved listing parameters bind HTTP listings only

The reserved parameter names `id`, `fields`, `cursor`, `held_by`, `not_held_by` and `deep` SHALL
apply to a listing's query parameters only: `Session.find` and the reader a rule receives SHALL
still filter on a listable slot of that name.

#### Scenario: a slot named cursor
- **GIVEN** a class with a listable string slot named `cursor`, and an aggregate whose `cursor` is
  "x"
- **WHEN** a session finds that class's aggregates with `cursor="x"`
- **THEN** it returns that aggregate's IRI

### Requirement: A listing streams every match as NDJSON

A listing asked with `Accept: application/x-ndjson` SHALL answer 200 with one summary per line,
as `fields` gives it or else with the class's summary slots, for every aggregate the listing's
filters match, in the listing's order, as "The stream gives every match" (capability
`rp-catalogue`) states. The stream SHALL carry no `total` and no `hidden_count`. A stream asked
with `limit`, `offset` or `cursor` SHALL answer `400 bad-query`. A refused query or a refused
caller SHALL be answered with the listing's problem response before any line; a store failure
before the first line SHALL be answered with the listing's problem response (503 when the tenant's
database is gone), and after the first line SHALL abort the connection, with no error line. A
route that is not an aggregate listing (the tenant listing, a collection's members) SHALL answer
`Accept: application/x-ndjson` with 406. The tenant listing SHALL answer JSON to an `Accept` that
admits JSON or JSON-LD, and 406 to one that admits neither.

#### Scenario: all fiction books
- **GIVEN** 450 books, 300 of genre fiction
- **WHEN** books are listed with `genre=fiction&sort=label` and `Accept: application/x-ndjson`
- **THEN** the answer holds 300 lines, each one book summary, in label order

#### Scenario: chosen slots
- **WHEN** books are streamed with `fields=isbn`
- **THEN** each line holds the book's identity and `isbn`

#### Scenario: paging parameters
- **WHEN** books are streamed with `limit=10`, with `offset=10` or with `cursor=<a next_cursor>`
- **THEN** each answer is 400 `bad-query`, and no line is sent

#### Scenario: a bad filter
- **WHEN** books are streamed with `published~=19`
- **THEN** the answer is 400 `bad-query` with a problem response, and no line is sent

#### Scenario: an outsider
- **GIVEN** a caller with no grant in the library
- **WHEN** it streams the library's books
- **THEN** the answer is 404, and no line is sent

#### Scenario: the database is gone before the first line
- **GIVEN** a library whose database is gone
- **WHEN** a reader streams its books
- **THEN** the answer is 503 with a problem response, and no line is sent

#### Scenario: a collection's members in NDJSON
- **WHEN** a shelf's members are read with `Accept: application/x-ndjson`
- **THEN** the answer is 406 `not-acceptable`

### Requirement: The router serves a lookup across types

The router SHALL serve `GET /{tenant_segment}/{t}/rp-lookup`, under the `read` permission on the
tenant that a listing needs, taking `text`, the repeatable `type=<rp_path>` and `limit` from 1 to
200, 20 when not given, and SHALL answer, as JSON only, the `items` of the lookup (capability
`rp-catalogue`), each with `iri` (the IRI), `type` (the class name), `rp_path`, `id` (the path
segment) and `label`, with no `total` and no `hidden_count`; any other `Accept`, JSON-LD
included, SHALL answer 406. An empty or missing `text`, a `text` over 200 characters, a `type`
that is not the `rp_path` of a served type, and a `limit` out of its
range SHALL answer `400 bad-query`. A caller with no grant in the tenant SHALL be answered 404.

#### Scenario: a lookup across books and authors
- **GIVEN** a book labelled "Dune" and an author labelled "Dune Fan Club"
- **WHEN** a reader sends `rp-lookup?text=DUNE`
- **THEN** the items are the book and then the author, each with `iri`, `type`, `rp_path`, `id`
  and `label`

#### Scenario: narrowed to two types
- **GIVEN** a book, an author and a shelf, each labelled "Dune"
- **WHEN** a reader sends `rp-lookup?text=dune&type=books&type=shelves`
- **THEN** the items are the book and the shelf only

#### Scenario: an empty text
- **WHEN** a reader sends `rp-lookup?text=`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a text too long
- **WHEN** a reader sends `rp-lookup` with a `text` of 201 characters
- **THEN** the answer is 400 `bad-query`, and a `text` of 200 characters is answered 200

#### Scenario: an unknown type
- **WHEN** a reader sends `rp-lookup?text=dune&type=nosuch`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a limit out of range
- **WHEN** a reader sends `rp-lookup?text=dune&limit=201`
- **THEN** the answer is 400 `bad-query`

#### Scenario: the default limit
- **GIVEN** 30 books whose labels contain "dune"
- **WHEN** a reader sends `rp-lookup?text=dune`
- **THEN** the items are the first 20 of the ordered answer

#### Scenario: a lookup in JSON-LD
- **WHEN** a reader sends `rp-lookup?text=dune` with `Accept: application/ld+json`
- **THEN** the answer is 406 `not-acceptable`

#### Scenario: an outsider
- **GIVEN** a caller with no grant in the library
- **WHEN** it sends `rp-lookup?text=dune` to the library
- **THEN** the answer is 404

#### Scenario: a hidden match
- **GIVEN** books labelled "Dune" and "Dune Messiah", and a reader with a read Prohibition on
  "Dune Messiah"
- **WHEN** the reader sends `rp-lookup?text=dune`
- **THEN** the items hold "Dune" only, and the answer has no `hidden_count`

### Requirement: The contract shows summaries, cursors, the stream and the lookup

The OpenAPI document SHALL show, on every listing, the parameters `fields`, `id` (repeatable) and
`cursor`, the summary page with its summary item schema and `next_cursor`, and the
`application/x-ndjson` answer; the full-body page schema SHALL be unchanged, `PagePosition` plus
its own `items`, and SHALL carry `next_cursor` through `PagePosition`. It SHALL show the
`rp-lookup` route with `text`, `type` and `limit` and its answer. The contract test SHALL cover
them.

#### Scenario: the books listing in the document
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** the books listing has `fields`, `id` and `cursor` parameters, its summary page schema
  has `next_cursor`, its full-body page schema has it through `PagePosition`, and it documents an
  `application/x-ndjson` answer

#### Scenario: the lookup in the document
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** it has the lookup operation with `text`, `type` and `limit`, answering items with `iri`,
  `type`, `rp_path`, `id` and `label`

### Requirement: A caller lists the tenants it may read

The tenant listing route SHALL answer one page, ordered by tenant IRI, of the tenants the caller
may `read` under the access rules, with `total` counting every tenant the caller may read, taken
before the page is cut. A tenant the caller may not read, or a tenant being deleted, SHALL NOT
appear and SHALL NOT be counted. The route SHALL take only `limit` and `offset`: a filter, a sort
key or a `limit` or `offset` out of range SHALL be refused with a 400 `bad-query` problem.

#### Scenario: a page of the tenants, by IRI
- **GIVEN** three tenants the caller may read
- **WHEN** it lists them with `limit` 2 and `offset` 1
- **THEN** the page holds the second and third tenants by IRI, and `total` is 3

#### Scenario: an outsider sees nothing
- **GIVEN** a tenant in which the caller holds no grant, and no global role
- **WHEN** it lists the tenants
- **THEN** the page is empty and `total` is 0

#### Scenario: a global role sees every tenant
- **GIVEN** a tenant and a caller with a global role that permits `read`
- **WHEN** it lists the tenants
- **THEN** the tenant is listed

#### Scenario: a tenant being deleted is not listed
- **GIVEN** a tenant whose deletion has started
- **WHEN** its librarian lists the tenants
- **THEN** that tenant is not listed and not counted

#### Scenario: a filter or a sort is refused
- **WHEN** a caller lists the tenants with `sort=label`, `label=Ghent` or `label~=x`
- **THEN** the answer is a 400 `bad-query` problem

### Requirement: The JSON-LD context link is built from the service's base

The context URL that the `Link` header (`rel="http://www.w3.org/ns/json-ld#context"`) of a JSON
answer names SHALL be the service's configured base (`base` of its settings), then the mount path
when the service is mounted, then the context file's name. It SHALL NOT follow the request's
`Host` header.

#### Scenario: the link is the base and the context file
- **WHEN** a caller reads an aggregate as plain JSON
- **THEN** the `Link` header names `<base>context.jsonld`

#### Scenario: a mounted service
- **GIVEN** a service mounted at `/v1`
- **WHEN** a caller reads an aggregate it made there
- **THEN** the `Link` header names `<base>v1/context.jsonld`, and that URL serves the context

#### Scenario: a forged Host header
- **WHEN** a caller lists a tenant's aggregates with `Host: evil.example`
- **THEN** the `Link` header does not name `evil.example`

### Requirement: A plain JSON part is typed by the class it names

A plain JSON write SHALL read each owned part as the class its `type` names, the slot's range or
a descendant of it, and SHALL check the part's keys against that class; a part without a `type` is
the range. A part whose class, after this, is abstract (in a plain JSON or a JSON-LD body) SHALL
answer 422 `invalid-body` naming the range and its concrete classes; an abstract class SHALL never
be stored as a part's type. A `type` naming a class outside the range's family SHALL answer 422
`invalid-body`, as it does. A plain JSON read of an aggregate holding a part stored typed none of
its slot's concrete classes SHALL be refused as the `Mapper` refuses it (`StoredDataInvalid`,
500 `internal-error`); the JSON-LD and RDF forms SHALL show the stored data as it is.

#### Scenario: a part without a type over an abstract range
- **WHEN** a client creates a book with `"formats": [{"pages": 300}]`
- **THEN** the answer is 422 `invalid-body` naming `Format`, and nothing is stored

#### Scenario: an empty part over an abstract range
- **WHEN** a client creates a book with `"formats": [{}]`
- **THEN** the answer is 422 `invalid-body` naming `Format`, `DigitalFormat` and `PrintFormat`

#### Scenario: a typed part
- **WHEN** a client creates a book with `"formats": [{"type": "PrintFormat", "pages": 300}]`
- **THEN** the answer is 201 and the book read back holds a print format of 300 pages

#### Scenario: a read then a replace keeps both kinds
- **GIVEN** a book holding a print format and a digital format, and a chapter holding a note and a
  margin note
- **WHEN** a client reads the book as plain JSON and replaces it with that body
- **THEN** the answer is 200 and the book read back is unchanged: both formats (the digital
  format's checksum nested, the print format's `printed_by` an IRI), the note still a `Note`, the
  margin note still a `MarginNote` with its `margin_side`

#### Scenario: a plain JSON read of a part stored as the abstract class
- **GIVEN** a book whose print format is stored typed only `lib:Format`
- **WHEN** a client reads the book as plain JSON
- **THEN** the answer is 500 `internal-error`, and the read as JSON-LD still shows the format typed
  `Format`

#### Scenario: the refusal does not depend on the IRI policy
- **GIVEN** an IRI policy whose part template uses the part's type
- **WHEN** a client creates a book with `"formats": [{}]`
- **THEN** the answer is 422 `invalid-body` naming `Format`, `DigitalFormat` and `PrintFormat`

### Requirement: Every surface reads and writes through a checked session

The service kit SHALL offer one call that, for a verified caller and a tenant id, checks the
caller's access to the tenant once and opens a session checked for that caller. Every route of the
generic API that reads or writes aggregates for a caller SHALL use a checked session, and SHALL
keep its early check at the gate on the same policy. A surface SHALL answer an unverified caller
itself; the core SHALL never receive one. The kit SHALL give a surface that cannot use a session
the graphs the caller may not read, to leave out before paging.

#### Scenario: a surface without a route
- **GIVEN** a principal granted `reader` in a library
- **WHEN** code with no HTTP route opens the kit's checked session for it and adds a book
- **THEN** the commit is refused with `Forbidden` and no book is stored

#### Scenario: the REST answers do not change
- **GIVEN** the access scenarios of `rp-access` "Access is decided per tenant and per aggregate"
  and "Tenants without a grant stay hidden"
- **WHEN** they are run against the generic API
- **THEN** each answers as before (403, 404, 204)

### Requirement: Shape validation is a library capability

Validating a body against the generated shapes SHALL be a function of the library, outside the
API kit, that any surface calls before it stages a body; a violation SHALL raise `InvalidBody`
naming the slots. The generic API SHALL validate bodies with that function.

#### Scenario: a body without its title
- **WHEN** a book without its required title is validated by the library's function
- **THEN** `InvalidBody` is raised naming `title`

### Requirement: The router serves an aggregate's thread

For every served aggregate root class, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/comments`, answering `200` with a `ThreadPage` of the
comments `Collaboration.thread` returns for the aggregate, oldest first, paged by `limit` and
`offset`, to a caller who may read the aggregate; and
`POST /{tenant_segment}/{t}/{rp_path}/{id}/comments`, taking a JSON body `CommentRequest`
(`body_value` required; `comment_audience`, `comment_references`, `replies_to` optional), admitting
a caller the policy allows to `annotate` the aggregate before the body is read, then storing the
comment exactly as `Collaboration.comment` does, through a session checked for that caller, and
answering `201` with the stored comment. A refusal SHALL be the problem response the other generic
routes give for the same error: `403` without `annotate`, `404` when the caller sees nothing of the
aggregate or `replies_to` names no comment in its thread, `415` for a body that is not JSON, `422`
for a body that does not fit `CommentRequest`, empty text, an audience naming no defined role, or a
target written by the toolkit; nothing SHALL be stored on a refusal. A schema that does not import
the discussion module SHALL have neither route. The OpenAPI document SHALL describe both
operations.

#### Scenario: a reviewer comments on a book
- **GIVEN** a book b1 and a caller granted `reviewer`, which permits `annotate`
- **WHEN** it posts `{"body_value": "Check the dates"}` to b1's `comments`
- **THEN** the answer is 201 with the stored comment, and b1's thread lists it

#### Scenario: a reader may not comment
- **GIVEN** a book b1 and a caller granted only `reader`
- **WHEN** it posts a comment to b1's `comments`
- **THEN** the answer is 403 and nothing is stored

#### Scenario: an audience hides a comment from the thread
- **GIVEN** a comment on b1 with audience `librarian`
- **WHEN** a caller granted only `reader` reads b1's `comments`
- **THEN** the comment is not in the page, and a caller granted `librarian` sees it

### Requirement: The router serves the assignees of an aggregate under an assignable workflow

For every served aggregate root class whose workflow is assignable, the router SHALL serve
`PUT /{tenant_segment}/{t}/{rp_path}/{id}/assignees`, taking a JSON body `AssigneesRequest`
(`assigned_to`, principal IRIs, possibly empty) and a required `If-Match`, admitting a caller who
may read the aggregate, then replacing the assignees exactly as `Collaboration.assign` does, with
its refusals, and answering `200` with the aggregate's document as a read represents it and its new
`ETag`. For every served class under a workflow, it SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/assignments`, answering a page of the aggregate's
`Assignment` activities, oldest first. A refusal SHALL be: `403` when the caller may not change the
set, `404` when it sees nothing of the aggregate, `409` for a stale version, `422` for a principal
that is not an absolute IRI or an added principal who may not read the aggregate, `428` without
`If-Match`. A class under no workflow SHALL have neither route; a class under a workflow that is
not assignable SHALL have no `PUT …/assignees`. The OpenAPI document SHALL describe each operation
and SHALL say that the library decides who may change the set.

#### Scenario: a librarian assigns a reviewer
- **GIVEN** a book b1 under an assignable workflow and a caller granted `librarian`
- **WHEN** it puts `{"assigned_to": ["<reviewer>"]}` to b1's `assignees` with b1's `ETag` in `If-Match`
- **THEN** the answer is 200 with a new `ETag`, and b1's `assignments` lists one assignment naming the reviewer

#### Scenario: a stale version is refused
- **GIVEN** a book b1 changed since the caller read it
- **WHEN** the caller puts its assignees with the old `ETag`
- **THEN** the answer is 409 and the assignees are unchanged

### Requirement: The router serves a file's content

For every served aggregate root class with the `StoredFile` mixin, the router SHALL serve:
`POST /{tenant_segment}/{t}/{rp_path}`, a `multipart/form-data` body with exactly one `file` part
and one `document` part (the JSON body of the class's other slots), admitted as the generic create
admits; the service SHALL set `file_name`, `media_type`, `byte_size`, `sha256`, `uploaded`,
`uploaded_by` and `file_key` itself, check the aggregate's shapes and form as the generic create does, put the bytes in the tenant's
bucket, then create the aggregate in a session checked for the caller, its aggregate validators
applied, answering `201` with `Location` and `ETag`;
`GET …/{id}/content`, answering the stored bytes with the stored media type,
`X-Content-Type-Options: nosniff`, a `Content-Disposition` of type `attachment` naming the file as
RFC 6266 does (an ASCII `filename` and a UTF-8 `filename*`) and the aggregate's `ETag`, to a caller
who may read it;
`PUT …/{id}/content`, the same multipart body and a required `If-Match`, replacing the bytes and
the aggregate; and `DELETE …/{id}` with a required `If-Match`, removing the aggregate and the blobs
only it names. Each of the three member routes SHALL answer `404`, reading and changing nothing,
when what is stored at the IRI is not of the route's class or a class derived from it. A file name
with a control character, or longer than 255 bytes in UTF-8, SHALL be `422`; so SHALL a media type
of the file with a control character or a character above U+00FF, which no header can carry. Spaces at the end of the media type SHALL be dropped. A body over `max_file_bytes` for the file (setting, default 33554432) SHALL be
`413` with nothing stored; a `document` part naming a slot the service sets SHALL be `422` naming
it; a body that is not `multipart/form-data` SHALL be `415`. When the aggregate's write is refused,
the bytes put for it SHALL be deleted, or left for the sweep when the delete fails. Content whose
blob is missing SHALL be `404`.

#### Scenario: a scan is uploaded and read back
- **GIVEN** the file class `Scan` and a caller who may create in the tenant
- **WHEN** it posts a `file` part of 120 kB of `application/pdf` and a `document` part naming the book it scans
- **THEN** the answer is 201, the scan's `byte_size` is 122880 and its `sha256` is the bytes' digest, and its `content` answers the same bytes as `application/pdf` with `X-Content-Type-Options: nosniff`

#### Scenario: a file route on an aggregate of another class
- **GIVEN** a book b1
- **WHEN** a caller who may delete b1 sends `DELETE` to the scans route with b1's id
- **THEN** the answer is 404 and b1 is unchanged

#### Scenario: a file over the limit is refused
- **GIVEN** `max_file_bytes` of 1000
- **WHEN** a caller posts a `file` part of 1001 bytes
- **THEN** the answer is 413, and neither an aggregate nor a blob is stored

#### Scenario: the client may not set the digest
- **WHEN** a caller posts a `document` part holding `sha256`
- **THEN** the answer is 422 naming `sha256`, and nothing is stored

#### Scenario: a media type no header can carry
- **WHEN** a caller posts a `file` part whose media type holds the character U+0100
- **THEN** the answer is 422 naming the media type, and nothing is stored

#### Scenario: a media type that ends in a space
- **WHEN** a caller posts a `file` part whose `Content-Type` is `text/plain` followed by a space
- **THEN** the file's media type is `text/plain`

### Requirement: The router dumps and restores a tenant

The router SHALL serve `GET /{tenant_segment}/{t}/dump` to a caller the policy allows to
`administer` the tenant, answering `200` with the archive `ServiceKit.dump_tenant` writes, as
`application/gzip` with a `Content-Disposition` naming the tenant; and
`POST /{tenant_segment}/restore`, an `application/gzip` body of at most `max_restore_bytes`, to a
caller whose global roles meet the setting `tenant_restorer_roles` (absent: nobody; `*`: every
verified caller), checked before the body is read, restoring it as
`ServiceKit.restore_tenant` does with the caller as creator and answering `201` with the new
tenant's summary and `Location`. An optional `store` query parameter SHALL name the wired store of
the new tenant; a name that is not wired SHALL be `422`, without listing the wired names. A refused
restore SHALL leave no tenant.

#### Scenario: an administrator moves a tenant's content into a new tenant
- **GIVEN** a tenant t1 with books and a stored file, `tenant_restorer_roles` naming `restorer`, and a caller who administers t1 and holds the global role `restorer`
- **WHEN** it gets t1's `dump` and posts the bytes to `restore`
- **THEN** the answers are 200 and 201, and the new tenant holds the same aggregates and the same file content under new IRIs

#### Scenario: a caller without the restorer role may not restore
- **GIVEN** `tenant_restorer_roles` naming `restorer`, and a caller who may create tenants but holds no global role `restorer`
- **WHEN** it posts a dump to `restore`
- **THEN** the answer is 403, the body is not read, and no tenant is created

#### Scenario: restore is closed by default
- **GIVEN** a service whose settings name no `tenant_restorer_roles`
- **WHEN** any verified caller posts a dump to `restore`
- **THEN** the answer is 403 and no tenant is created

#### Scenario: a modifier may not dump
- **GIVEN** a caller who may modify t1 but not administer it
- **WHEN** it gets t1's `dump`
- **THEN** the answer is 403

### Requirement: A tenant created over HTTP may name a wired store

`POST /{tenant_segment}` SHALL accept an optional `store` in `TenantCreate`; the tenant's database
SHALL be created on that wired store, on `default` when none is named. A name that is not a wired
store SHALL be refused with `422`, without listing the wired names, and nothing SHALL be created.

#### Scenario: a tenant on a second store
- **GIVEN** a service wiring the stores `default` and `second`
- **WHEN** a caller who may create tenants posts a tenant with `"store": "second"`
- **THEN** the answer is 201 and the tenant's database is on `second`

#### Scenario: an unknown store
- **WHEN** a caller posts a tenant with `"store": "nowhere"`
- **THEN** the answer is 422 and no tenant is created

### Requirement: A consumer may decline a family of toolkit routes

`install_service` SHALL take `declined_routes`, a collection of family names among `comments`,
`assignees`, `files` and `tenant-dump`. A declined family SHALL have no route and no operation in
the OpenAPI document; a declined `files` SHALL leave a file class with no write route, as before
this family existed. A name outside the four SHALL stop `install_service` with a `ValueError`
naming it. A consumer route that repeats the method and path of a toolkit route it did not decline
SHALL stop the service at start-up, naming both.

#### Scenario: a consumer keeps its own file routes
- **GIVEN** `install_service(..., declined_routes={"files"})`
- **WHEN** a caller posts a multipart body to a file class's collection
- **THEN** no toolkit route answers it, and the OpenAPI document holds no file content operation

#### Scenario: a misspelt family
- **WHEN** `install_service` is called with `declined_routes={"comment"}`
- **THEN** it raises `ValueError` naming `comment`

### Requirement: The behaviour data is published

Beside the JSON-LD context, the service SHALL publish, without a token, the SHACL shapes it validates
with as Turtle at `shapes.ttl`, and its workflows with the served classes that follow each as JSON
at `workflows.json`; both SHALL be described in the OpenAPI document. A service installed with
`publish_behaviour=False` SHALL serve and describe neither.

#### Scenario: the shapes are read
- **WHEN** a caller without a token reads `shapes.ttl` of the toy service
- **THEN** the answer is Turtle with the same triples as the shapes the service validates with

#### Scenario: the workflows are read
- **WHEN** a caller without a token reads `workflows.json` of the toy service
- **THEN** it lists the review workflow with its states and transitions, and names the book as a
  class that follows it

#### Scenario: a deployment that keeps them closed
- **GIVEN** a service installed with `publish_behaviour=False`
- **WHEN** a caller reads `shapes.ttl` or `workflows.json`
- **THEN** the answer is 404, and the OpenAPI document lists neither

#### Scenario: a service without workflows
- **GIVEN** a service whose schema has no workflow
- **WHEN** a caller reads `workflows.json`
- **THEN** both lists are empty

### Requirement: A listing filter takes any of several values of one slot

An HTTP listing SHALL read an equality parameter sent more than once (`<slot>=<a>&<slot>=<b>`, a
path such as `written_by.label` included) as one filter matching an aggregate that holds any of
the values, combined with every other filter as filters combine, counted once in `total` and
paged like any listing. Each value SHALL be typed as a single value is; one value that is not a
value of the slot SHALL answer `400 bad-query`. More than 50 distinct values of one parameter
SHALL answer `400 bad-query`. Repeated contains (`<slot>~=`) and `absent` parameters SHALL keep
their meaning. `Session.find` with a list of values, and a collection's rule, SHALL still need
every value (capability `rp-aggregate-store`).

#### Scenario: two genres
- **GIVEN** books of genre fiction, nonfiction and poetry
- **WHEN** books are listed with `genre=fiction&genre=poetry`
- **THEN** the page holds the fiction and the poetry books, and `total` is their sum

#### Scenario: two values of a multivalued slot
- **GIVEN** "Dune" by Herbert, "Ulysses" by Joyce and Herbert, and "Emma" by Austen
- **WHEN** books are listed with `authors=Herbert&authors=Joyce`
- **THEN** the page holds "Dune" and "Ulysses" once each, total 2

#### Scenario: with another filter
- **GIVEN** the same books, "Dune" and "Ulysses" of genre fiction
- **WHEN** books are listed with `authors=Herbert&authors=Austen&genre=fiction`
- **THEN** the page holds "Dune" and "Ulysses", total 2

#### Scenario: one bad value
- **WHEN** books are listed with `published=1922-02-02&published=soon`
- **THEN** the answer is 400 `bad-query`

#### Scenario: too many values
- **WHEN** books are listed with 51 distinct `genre=` values
- **THEN** the answer is 400 `bad-query`, and 50 distinct values are answered 200

#### Scenario: find still needs every value
- **GIVEN** the same books
- **WHEN** a session finds books with `authors=["Herbert", "Joyce"]`
- **THEN** it returns "Ulysses" only

### Requirement: A listing sorts by an aggregate's creation and modification times

Every listing (full, summary, NDJSON stream, and by cursor) SHALL take the sort keys `created`,
`-created`, `modified` and `-modified`, ordering by the time the aggregate was first committed or
last committed (an aggregate never changed since its creation by its creation time), ties broken
by IRI as for any sort key. A summary listing SHALL take `created` and
`modified` in `fields` and SHALL then show each as an ISO 8601 date-time; an aggregate never
changed since its creation SHALL show no `modified`. They SHALL NOT be filter
keys: a filter on either SHALL answer `400 bad-query`. A full document, a full-body item and a
JSON-LD answer SHALL NOT carry them. When the listed class has a listable slot of the same name,
that slot SHALL be the one sorted and shown.

#### Scenario: newest first
- **GIVEN** books b1, b2 and b3 created one after another
- **WHEN** books are listed with `sort=-created`
- **THEN** the page holds b3, b2, b1

#### Scenario: last changed first
- **GIVEN** the same books, and b1 changed after b3 was created, b2 and b3 never changed
- **WHEN** books are listed with `sort=-modified`
- **THEN** the page holds b1, b3, b2

#### Scenario: shown in summaries
- **WHEN** books are listed with `fields=isbn,created&sort=created`
- **THEN** each item holds `isbn` and `created`, a date-time, in creation order

#### Scenario: never changed
- **GIVEN** a book created and never changed
- **WHEN** books are listed with `fields=modified`
- **THEN** its item has no `modified`

#### Scenario: by cursor
- **GIVEN** books b1 to b5 created one after another
- **WHEN** books are listed with `fields=&sort=-created&limit=2`, then by each `next_cursor`
- **THEN** the pages hold b5, b4; b3, b2; b1, with none repeated or skipped

#### Scenario: not a filter
- **WHEN** books are listed with `created=2026-12-06T00:00:00Z`
- **THEN** the answer is 400 `bad-query`

#### Scenario: documents unchanged
- **WHEN** books are listed with `sort=created` and no `fields`
- **THEN** no item has `created` or `modified`

### Requirement: A listing filters by the collections that hold its aggregates

When the service's schema has reference collections, every listing SHALL take
`held_by=<collection>` and `not_held_by=<collection>`, each an absolute or compact IRI given at
most once, and `deep` (`true` or `false`, default `false`). `held_by` SHALL keep only the
aggregates the collection holds, and `not_held_by` only those it does not hold, as
`Collaboration.members` returns them for the caller and the same `deep`: named or by rule, and
with `deep` those of its sub-collections; except that an imported member whose IRI the policy
does not mint, which `members` drops, is held. Both MAY be given together. They SHALL combine
with the other filters, `id`, sort, paging, `total`, `fields`, the stream and the cursor as any
filter does. A cursor SHALL stay valid when the collection's members change between two pages. A
value that is not an IRI, either given twice, `deep` with another value or without `held_by` or
`not_held_by`, a collection that is not a reference collection, and either parameter on a service
without collections SHALL answer `400 bad-query`. A collection the caller can see nothing of, or
that does not exist, SHALL answer 404, and one it may see but not read SHALL answer 403, as the
members route does.

#### Scenario: not in a collection
- **GIVEN** shelf X naming book a and holding book b by its rule, and books a, b and c
- **WHEN** books are listed with `not_held_by=<X>`
- **THEN** the page holds c only, total 1

#### Scenario: held, sorted
- **GIVEN** the same shelf and books
- **WHEN** books are listed with `held_by=<X>&sort=-label`
- **THEN** the page holds b and a, in that order, total 2

#### Scenario: with sub-collections
- **GIVEN** X naming sub-shelf Y, which names book c
- **WHEN** books are listed with `not_held_by=<X>&deep=true`, then with `not_held_by=<X>`
- **THEN** the first page holds no book, and the second holds c

#### Scenario: a hidden member
- **GIVEN** X naming books a and b, and a caller who may not read b
- **WHEN** the caller lists books with `held_by=<X>`
- **THEN** the page holds a, total 1

#### Scenario: a cursor across a change of membership
- **GIVEN** a `next_cursor` from books listed with `fields=&not_held_by=<X>&limit=1`
- **WHEN** a book is added to X, then books are listed with the same query and that cursor
- **THEN** the answer is 200 with the next page

#### Scenario: deep alone
- **WHEN** books are listed with `deep=true`
- **THEN** the answer is 400 `bad-query`

#### Scenario: not a collection
- **WHEN** books are listed with `held_by=<a book>`
- **THEN** the answer is 400 `bad-query`

#### Scenario: an unknown collection
- **WHEN** books are listed with `held_by=<an IRI that names nothing>`
- **THEN** the answer is 404

### Requirement: A generic write reads the aggregate once

A generic create or replace SHALL open one tenant session for the request and, for a replace,
SHALL read the aggregate's graph once before the write, using that read for the class check, the
write transformers, the statements the caller may not read and the values the service keeps; it
SHALL read the graph once more to answer. A batch of the transaction route SHALL open one tenant
session for its planning and its commit. Its answers and refusals SHALL be those it gave before. A
weak or multi-tag `If-Match`, and a write to the tenant's root, MAY open their own session as
before.

#### Scenario: a replace of a class with a descendant and a write transformer
- **GIVEN** a stored aggregate whose class has a descendant and a write transformer
- **WHEN** a client replaces it at the version it read
- **THEN** one tenant session was opened, the aggregate's graph was read once before the write and
  once after, and the answer is the stored aggregate with its new version

#### Scenario: a create with a write transformer
- **GIVEN** a class with a write transformer
- **WHEN** a client creates an aggregate of it
- **THEN** one tenant session was opened

#### Scenario: an aggregate of another class
- **GIVEN** a stored aggregate of one class, and a path served for a class with a descendant
- **WHEN** a client replaces the aggregate through that path
- **THEN** the answer is 404 after one read, and nothing was written

#### Scenario: a replace by a caller with hidden slots
- **GIVEN** a stored aggregate with a slot the caller may not read
- **WHEN** the caller replaces it at the version it read
- **THEN** one tenant session was opened, the aggregate's graph was read once before the write, and
  the hidden slot is kept as before

#### Scenario: a batch of writes
- **GIVEN** a batch of one create and two replaces of a class with a write transformer
- **WHEN** a client sends it to the transaction route
- **THEN** one tenant session was opened for the batch, and each replaced aggregate was read once
  while the batch was planned

### Requirement: The router serves a search across types

The router SHALL serve `GET /{tenant_segment}/{t}/rp-search`, under the `read` permission on the
tenant that a listing needs, taking `text`, the repeatable `type=<rp_path>`, `lang`, `limit` from 1
to 200 (20 when not given) and `offset` from 0 (0 when not given), and SHALL answer, as JSON only,
the `items` of the search (capability `rp-catalogue`), each with `iri`, `type`, `rp_path`, `id`
and `label`, and `next_offset` when a further match follows, with no `total` and no
`hidden_count`.

#### Scenario: a search across books and pamphlets
- **GIVEN** a book labelled "Dune" whose description is "The desert planet", and a pamphlet
  labelled "Planets" whose description is "a desert guide"
- **WHEN** a reader sends `rp-search?text=desert%20planet`
- **THEN** the items are the book and then the pamphlet, each with `iri`, `type`, `rp_path`, `id`
  and `label`, and no `next_offset`

### Requirement: The search route refuses a bad query

An empty or missing `text`, a `text` of white space only or over 200 characters, more than 8
distinct words, a `type` that is not the `rp_path` of a served type, a `lang` that is not a
language tag, a `limit` or `offset` that is not an integer in its range, and `offset + limit` over
1,000 SHALL answer `400 bad-query`.

#### Scenario: a window too deep
- **WHEN** a reader sends `rp-search?text=desert&offset=990&limit=20`
- **THEN** the answer is 400 `bad-query`

#### Scenario: not a language tag
- **WHEN** a reader sends `rp-search?text=desert&lang=en_GB`
- **THEN** the answer is 400 `bad-query`

### Requirement: The search route answers JSON, and only to a caller with a grant

Any `Accept` other than JSON, JSON-LD included, SHALL answer 406. A caller with no grant in the
tenant SHALL be answered 404.

#### Scenario: JSON only
- **WHEN** a reader sends `rp-search?text=desert` with `Accept: application/ld+json`
- **THEN** the answer is 406

### Requirement: Each operation of the OpenAPI document states what the caller needs

Every operation of the service's OpenAPI document SHALL have a `description` that starts with one
sentence `Needs: <what>.`, naming what the caller must hold (`nothing`, `a token`, a global role of
the service's tenant creator or restorer roles, or an action on the tenant or on the aggregate),
followed, where the route's code checks more than its gate, by what that code checks. The sentence
SHALL be built from the same value that builds the route's access check, so the two cannot
disagree. An operation served on some roots only SHALL add one sentence `Served on <which roots>.`
Text the description held before SHALL follow these sentences unchanged, but for a clause that
stated the need, which the `Needs:` sentence replaces.
No path, parameter, schema or status SHALL change for this.

#### Scenario: reading one aggregate
- **GIVEN** the toy service is served
- **WHEN** a client reads `/openapi.json`
- **THEN** the operation `GET` on a book's path has a description starting `Needs: read on it.`

#### Scenario: a route on some roots only
- **GIVEN** the toy service is served
- **WHEN** a client reads the `GET` operation of a shelf's `members` path
- **THEN** its description is `Needs: read on it. Served on the classes that mix in ReferenceCollection.`

#### Scenario: the stated need is the checked need
- **GIVEN** every route of the toy service
- **WHEN** each operation's `Needs:` sentence is compared with the action its access check requires
- **THEN** they are the same for every operation

#### Scenario: a listing keeps its filter text
- **GIVEN** the toy service is served
- **WHEN** a client reads the `GET` operation of the books listing
- **THEN** its description starts with the `Needs:` sentence and then holds the filter text it held before

### Requirement: The router serves taking and dropping an aggregate

For every served aggregate root class whose workflow is assignable, the router SHALL serve
`POST /{tenant_segment}/{t}/{rp_path}/{id}/assignees/self` and
`DELETE /{tenant_segment}/{t}/{rp_path}/{id}/assignees/self`, with no body, admitting a caller who
may read the aggregate, adding (`POST`) or removing (`DELETE`) the caller as `rp-workflow`'s
caller-relative assignment does, and answering as `PUT …/assignees` answers: `200` with the
aggregate's document negotiated on `Accept` and its `ETag`. `If-Match` SHALL NOT be read. A
refusal SHALL be the `PUT`'s: `403`, `404`, `406`, and `409` after a second lost race. Declining
the `assignees` family SHALL decline both routes. The OpenAPI document SHALL describe both
operations.

#### Scenario: a reviewer takes a book in one request
- **GIVEN** a book b1 in `in_review` assigned to p2, and a caller granted `reviewer` on an edge leaving `in_review`
- **WHEN** it posts to b1's `assignees/self` without `If-Match`
- **THEN** the answer is 200 with b1's document and a new `ETag`, and b1's assignees are p2 and the caller

#### Scenario: taking twice keeps the version
- **GIVEN** the caller already assigned to b1 at version v8
- **WHEN** it posts to b1's `assignees/self` again
- **THEN** the answer is 200 with `ETag` v8, and b1's `assignments` gained no record

#### Scenario: declined with its family
- **GIVEN** `install_service(..., declined_routes={"assignees"})`
- **WHEN** a caller posts to a book's `assignees/self`
- **THEN** no toolkit route answers it, and the OpenAPI document holds no `assignees/self` operation

### Requirement: The router serves the principals a tenant may assign

When at least one served class follows an assignable workflow, the router SHALL serve
`GET /{tenant_segment}/{t}/rp-assignable` to a caller who may read the tenant, answering `200`
with an `AssignablePage` (`principals`, `total`, `limit`, `offset`) of the list `rp-workflow`
defines, paged by `limit` and `offset`; each item SHALL carry `principal`, `tenant_roles` and, when
known, `display_name`, and no other key. A query key other than `limit` and `offset`, or one out of
range, SHALL be `400`. Declining the `assignees` family SHALL decline the route.

#### Scenario: a screen lists who it may assign
- **GIVEN** a tenant granting p1 `reviewer` and p2 `librarian`, and an identity port naming p1 "Ada"
- **WHEN** a reader of the tenant gets `rp-assignable`
- **THEN** the answer is 200, p1 with `display_name` "Ada" and `tenant_roles` `reviewer`, then p2 with `tenant_roles` `librarian`, and no item has an `email`

#### Scenario: a kit without an identity
- **GIVEN** a kit built without an identity
- **WHEN** a reader of the tenant gets `rp-assignable`
- **THEN** the answer is 200 and no item has a `display_name`

### Requirement: The router serves a thread by its target's IRI

When the thread routes are served, the router SHALL serve
`GET /{tenant_segment}/{t}/rp-comments?target=<iri>` and
`POST /{tenant_segment}/{t}/rp-comments?target=<iri>`, checking `read` (`GET`) or `annotate`
(`POST`, before the body is read) on the target, then answering exactly as the thread routes of
the target's own path answer, with the page fields `rp-discussion` defines; a `POST` SHALL answer
`201` with `Location` set to the target's own `comments` path. A missing or repeated `target` SHALL
be `400`; a `target` refused as `rp-discussion` says SHALL be `404` with one problem body for every
cause. Declining the `comments` family SHALL decline both routes.

#### Scenario: post by IRI, read on the path
- **GIVEN** a book b1 and a caller granted `reviewer`, which permits `annotate`
- **WHEN** it posts `{"body_value": "Check the dates"}` to `rp-comments?target=<b1's IRI>`
- **THEN** the answer is 201 with `Location` b1's `comments` path, and b1's own thread lists the comment

#### Scenario: no annotate, no body read
- **GIVEN** a caller granted only `reader` on b1
- **WHEN** it posts a body over `max_body_bytes` to `rp-comments?target=<b1's IRI>`
- **THEN** the answer is 403 and nothing is stored

#### Scenario: a target outside the tenant
- **WHEN** a caller reads `rp-comments?target=<an IRI of another tenant>`
- **THEN** the answer is 404 with the same body as for an IRI of the tenant that names nothing

### Requirement: The thread page names its authors and roles over HTTP

`ThreadPage` SHALL carry `authors` (items of `PersonName`: `principal`, optional `display_name`),
`audience_roles` and `caller_roles`, set as `rp-discussion` defines, on every thread route. The
OpenAPI document SHALL describe them.

#### Scenario: the page over HTTP
- **GIVEN** a comment on b1 by p1, whom the identity port names "Ada", and a caller granted `reviewer`
- **WHEN** the caller gets b1's `comments`
- **THEN** the page's `authors` is p1 named "Ada", and its `caller_roles` is `reviewer`

### Requirement: A consumer may decline the file routes of named classes

`install_service` SHALL take `declined_file_classes`, a collection of names of served root classes
with the `StoredFile` mixin (DEC-2). A named class SHALL have none of the toolkit's file routes
(upload, content read, content replace, document change, delete) and no OpenAPI operation for them;
its read and listing routes SHALL stay; every other file class SHALL keep the toolkit's file routes.
A name that is no such class SHALL stop `install_service` with a `ValueError` naming it, and so SHALL
any name while `declined_routes` holds `files`. A consumer route on a declined class's file path
SHALL be served; one on a file path the toolkit serves SHALL stop the start-up naming
`declined_file_classes`.

#### Scenario: one class declined, the others served
- **GIVEN** two `StoredFile` classes and a service that declines the file routes of the first
- **WHEN** the service starts
- **THEN** it serves no upload route on the first class and the toolkit's file routes on the second

#### Scenario: the consumer serves the declined class
- **GIVEN** the first class declined and a consumer route for its upload added after `install_service`
- **WHEN** a caller posts to the first class's collection
- **THEN** the consumer route answers, and the service started without error

#### Scenario: a name that is no file class
- **WHEN** `install_service` is called with `declined_file_classes` naming a class without the `StoredFile` mixin
- **THEN** it raises `ValueError` naming the class

#### Scenario: a class declined twice over
- **WHEN** `install_service` is called with `declined_file_classes` and `declined_routes={"files"}`
- **THEN** it raises `ValueError`

### Requirement: A file's document is changed without its bytes

For every served file class whose file routes are not declined, the router SHALL serve `PUT
/{tenant_segment}/{t}/{rp_path}/{id}` to a caller who may `modify` the aggregate, a JSON body that is the document itself, as the
`document` part of an upload holds it, with a required `If-Match` (DEC-5); no other route SHALL take that method and path,
the generic replace being never served on a file class. It SHALL replace the aggregate's document, keep the
stored bytes and the values the service set (`file_name`, `media_type`, `byte_size`, `sha256`,
`uploaded`, `uploaded_by`, `file_key`) and the loaded graphs, run the aggregate validators, and answer
`200` with the document and its new `ETag`. A body that is not JSON SHALL be `415`; a document naming
a slot the service sets `422`; a stale version `409`; no `If-Match` `428`; an IRI holding another
class `404`, changing nothing.

#### Scenario: the title of a scan is changed
- **GIVEN** a stored scan and its `ETag`
- **WHEN** a caller who may modify it puts its document with a new title
- **THEN** the answer is 200 with a new `ETag`, and its content and `sha256` are unchanged

#### Scenario: the digest may not be replaced
- **WHEN** a caller puts a scan's document holding `sha256`
- **THEN** the answer is 422 naming `sha256`, and nothing changed

#### Scenario: a stale document change
- **GIVEN** a scan changed since the caller read it
- **WHEN** the caller puts its document with the old `ETag`
- **THEN** the answer is 409 and nothing changed

#### Scenario: a declined class has no document change
- **GIVEN** a service that declines the file routes of the first of two file classes
- **WHEN** the service starts
- **THEN** it serves no `PUT` on a member of the first class, and serves it on the second

### Requirement: The toolkit finds its own routes by identity

At start-up the service SHALL locate the toolkit's routes in the application's route list by
identity, never by equality, when it checks and lifts the consumer's routes.

#### Scenario: an equal consumer route
- **GIVEN** a consumer route equal to the toolkit's first route, added before `install_service`
- **WHEN** the service starts
- **THEN** the consumer route keeps its place and the routes lifted go before the toolkit's own first route

### Requirement: The kit's in-process write is the transaction route's write

`ServiceKit.write_all` and the transaction route SHALL apply their planned writes through one
shared call of the aggregates' `write_all`, with the same guard and readable referrers. A
replace or delete in `write_all` of an aggregate the caller may not see SHALL raise `NotFound`, as
the transaction route answers `404` for it, and SHALL change nothing.

#### Scenario: a replace of an aggregate the caller cannot see
- **GIVEN** a book id with no graph, which the caller cannot therefore see (a caller who enters the tenant but reads no book does not exist: a tenant grant covers every book)
- **WHEN** a consumer's code replaces it through `write_all` for that caller
- **THEN** it raises `NotFound`, as the transaction route answers 404 for the same operation, and the book is unchanged

### Requirement: The dump names its file as a download does

The dump route SHALL send a `Content-Disposition` of type `attachment` built as the content route
builds it: an ASCII `filename` and a UTF-8 `filename*`, naming `<tenant>.tar.gz`.

#### Scenario: the dump's header is built by the shared helper
- **WHEN** a caller who administers the tenant `t1` gets its dump
- **THEN** its `Content-Disposition` equals what the content route's helper builds for `t1.tar.gz`

### Requirement: The dump and restore routes release their buffers

The dump route SHALL close its buffer when the answer is never sent, and the restore route SHALL
write the request body into its buffer outside the event loop's thread. A dump that the tenant's
deletion overtakes SHALL be `409` with nothing sent.

#### Scenario: a dump nobody reads
- **WHEN** a dump's answer is dropped before its first chunk is sent
- **THEN** its buffer is closed

#### Scenario: a restore body copied off the event loop
- **WHEN** a restore body of three chunks is posted
- **THEN** no chunk is written to the buffer on the event loop's thread

#### Scenario: a restore names its store
- **WHEN** a restore is called with no store, then with the store `second`
- **THEN** the first goes to the default store and the second to `second`

#### Scenario: a dump overtaken by the tenant's deletion
- **GIVEN** a tenant being deleted
- **WHEN** a caller who may administer it gets its dump
- **THEN** the answer is 409

### Requirement: A listing matches a text in any of several string slots

An aggregate listing SHALL take `q=<text>` with `q_in=<slot>,<slot>`: it keeps the roots whose
value in any named slot contains the text, case-insensitively, combined with the other filters by
AND, counted once in `total`, paged and sorted like any filter (DEC-2). `q_in` SHALL take its names
comma-separated or repeated. Each name SHALL be a listable string slot of the listed class, one
that takes `<slot>~`; any other name, a path, an empty or repeated `q`, or `q` or `q_in` sent alone
SHALL answer `400 bad-query`, naming the slot when a slot is at fault (D-4, Q-1). A `q_in` slot the
caller may not read SHALL be refused as a filter on it is. A cursor SHALL page only the listing of
the same `q` and `q_in`. The OpenAPI document SHALL show `q` and `q_in` on the listing of each class
that has a `<slot>~` parameter, `q_in` listing exactly those slots.

#### Scenario: one box over a name and a file name
- **GIVEN** A named `x` in file `f1` and B named `f-y` in file `f2`
- **WHEN** the listing is asked for `q=f` over both slots
- **THEN** it lists A and B with `total` 2

#### Scenario: one slot only
- **GIVEN** the same two roots
- **WHEN** the listing is asked for `q=f` over the name slot only
- **THEN** it lists B with `total` 1

#### Scenario: both forms of q_in
- **GIVEN** the same two roots
- **WHEN** the listing is asked for `q=f&q_in=name,file` and for `q=f&q_in=name&q_in=file`
- **THEN** both answers list A and B with `total` 2

#### Scenario: a match in both slots counts once
- **GIVEN** C named `f-z` in file `f3`
- **WHEN** the listing is asked for `q=f` over both slots
- **THEN** C is listed once and counted once

#### Scenario: sorted and paged
- **GIVEN** A and B as above
- **WHEN** the listing is asked for `q=f` over both slots with `sort=name&limit=1`
- **THEN** the page holds B only (`f-y` sorts before `x`) and `total` is 2

#### Scenario: a slot that cannot be searched
- **GIVEN** a listing of a class
- **WHEN** `q_in` names a slot the class does not list as a string, or a path through a reference
- **THEN** the answer is 400 `bad-query` naming the slot

#### Scenario: a q or q_in that cannot be read
- **WHEN** the listing is asked for `q=` with `q_in`, `q` twice, `q` without `q_in`, or `q_in`
  without `q`
- **THEN** the answer is 400 `bad-query`

#### Scenario: a slot the caller may not read
- **GIVEN** a caller who may not read the file slot
- **WHEN** the caller lists with `q=f` over the name and file slots
- **THEN** the listing is refused as a filter on the file slot is

#### Scenario: a cursor of another search
- **GIVEN** a cursor from the listing with `q=f` over both slots
- **WHEN** it is sent with `q=g` over the same slots
- **THEN** the answer is 400 `bad-query`

#### Scenario: the OpenAPI document offers the filter
- **WHEN** the OpenAPI document is read
- **THEN** a listing whose class has `<slot>~` parameters shows `q` and `q_in`, `q_in` naming
  exactly those slots, and a listing whose class has none shows neither

### Requirement: The generic delete takes the marked dependents along

The generic delete of a root SHALL remove the dependents that name it through a slot marked
`rp_delete_with_referenced` (capability `rp-reverse-references`) and answer 204. A caller without
the right to delete one of them SHALL get 403 `forbidden` naming no aggregate; a referrer that does
not go with the root SHALL give 409 `in-use` naming only the referrers the caller may read; a
removal above `max_roots` SHALL answer 413 `payload-too-large`. Each refusal SHALL leave every
aggregate as it was. The OpenAPI document SHALL list the 413 on the delete route of each class a
marked slot ranges over.

#### Scenario: the 413 of a swept delete is documented
- **WHEN** the toy's OpenAPI document is read
- **THEN** the DELETE of `/auditors/{id}` lists the 413 answer

#### Scenario: the route deletes an auditor with its results
- **GIVEN** a result of audit A1 whose marked `checked_by` names auditor X, and nothing else
  referring to X
- **WHEN** a caller with delete on X and on the result deletes X through the generic router
- **THEN** the answer is 204, X and the result are gone, and A1 remains

#### Scenario: the route refuses without the right on a result
- **GIVEN** the same result, and a caller holding delete on X only
- **WHEN** it deletes X through the generic router
- **THEN** the answer is 403 with the problem type ending `problems/forbidden`, and X and the
  result remain

#### Scenario: the route refuses for an unmarked referrer
- **GIVEN** the same result, and audit A2 whose `led_by` names X
- **WHEN** a caller deletes X through the generic router
- **THEN** the answer is 409 `in-use` naming A2 only, and X and the result remain

### Requirement: An aggregate's history is served in PROV-O

The service SHALL answer `GET {member}/history` on every served root class, under the aggregate's
read rule, with the activities that generated or invalidated a version of that aggregate, each as
the most specific activity class the schema knows and holding only that aggregate's generations and
invalidations, oldest first, ties by IRI, paged by `limit` (1 to 200, default 50) and `offset`
(default 0), with the next page's offset whenever the page was filled to `limit` before an
unreadable activity was left out. An activity that generated another resource only, such as the post of a comment, SHALL
NOT be listed. An absent aggregate SHALL be answered 404, a limit or offset out of range, or any other query parameter, 400.

#### Scenario: who changed a book
- **GIVEN** a book that was added, then approved by a transition, then commented on
- **WHEN** a reader asks for its history
- **THEN** the answer lists the addition and the approval, oldest first, each naming who did it,
  and not the comment's post

#### Scenario: a history request refused
- **WHEN** a reader asks for the history of <member> with <query>
- **THEN** the answer is <status>

  | member | query | status |
  |---|---|---|
  | a book that does not exist | no query | 404 |
  | a book | a limit of 201 | 400 |
  | a book | an offset of -1 | 400 |

### Requirement: An aggregate's history follows a comment's audience

When a command posted a comment that no thread shows the caller, or answers one, or a slot of it,
`used_resource` included, names one, whichever commit stored it, `GET {member}/history` and `rpHistory`
SHALL list the activity as a plain `Activity` without the command's own slots. No thread shows a
comment no longer stored. A workflow move SHALL then be listed as one made without a comment. A page
that tells of no comment and names no other aggregate SHALL cost no store query for this.

#### Scenario: a comment saved with a book
- **GIVEN** a commit that replaced a book and posted a comment or a reply, or whose command names a
  comment it changed
- **WHEN** a librarian and a reader ask for the book's history
- **THEN** a caller whose thread shows the comment is given the command, and any other the book's
  change as an `Activity`

#### Scenario: a command that names a comment stored before
- **GIVEN** a comment for librarians, and a later commit that replaced a book and whose command names
  the comment in `used_resource` or a slot of its own
- **WHEN** a librarian and a reader ask for the book's history
- **THEN** the librarian is given the command, and the reader the book's change as an `Activity`

#### Scenario: a command that names a record deleted since
- **GIVEN** a commit that replaced a book, whose command names in a slot of its own a record deleted since
- **WHEN** anyone asks for the book's history
- **THEN** the book's change is listed as an `Activity` when the record was a comment, else as the command

#### Scenario: a comment saved with a book, then deleted
- **GIVEN** a commit that replaced a book and posted a comment for everyone, and the comment deleted since
- **WHEN** anyone asks for the book's history
- **THEN** the book's change is listed as an `Activity`

#### Scenario: a move whose comment is limited or removed since
- **GIVEN** a book moved with a comment, and the comment since limited to librarians, or removed
- **WHEN** a librarian and a reader ask for the book's history
- **THEN** both are given the move, and it names the comment to whom its thread shows it only

### Requirement: The access rules default from the creator role

`install_service` SHALL take `rules` as optional. When it is left out, the rules SHALL be one role
definition: the role named by `settings.creator_role`, at tenant level, holding every action of
`Action`. Start-up SHALL log one warning that the default rules are in use. A workflow that names
another role SHALL stop start-up as `InvalidWorkflow`, naming the role.

#### Scenario: a first project with no rules
- **GIVEN** settings with `creator_role` `librarian` and `tenant_creator_roles` naming the
  caller's global role, and `install_service` called without `rules`
- **WHEN** a caller creates a tenant and reads and writes an aggregate in it
- **THEN** each succeeds, and one warning about the default rules is logged at start-up

#### Scenario: a project that passes its own
- **GIVEN** `rules` given
- **WHEN** the service starts
- **THEN** the given rules are used and no warning is logged

### Requirement: A collection filter is joined inside the listing query

A `held_by` or `not_held_by` listing SHALL join in its query the visible `dct:hasPart` and the
rule of each collection it reads. Its query text SHALL name no member but, with `deep=true`, the
collections the walk enters. A collection whose `dct:hasPart` holds a literal MAY resolve its
members first. Pages, order, `total` and cursor SHALL be those of the members resolved first,
except that an imported member whose IRI the policy does not mint, which the member list drops,
is held by the join. A collection filter SHALL not show or count an aggregate the caller may
not read.

#### Scenario: a plain shelf is joined
- **GIVEN** shelf X naming books a and b, and books a, b and c
- **WHEN** books are listed with `held_by=<X>`, then with `not_held_by=<X>`
- **THEN** the first page holds a and b, total 2, the second holds c, total 1, and no query the
  store was asked holds the IRI of a, b or c

#### Scenario: the join answers as the member list
- **GIVEN** shelf X naming books a, b and c, and a caller with a read Prohibition on b
- **WHEN** the caller lists books with `held_by=<X>&limit=1`, following the cursors to the last
  page, once with the join and once with the members resolved first
- **THEN** both walks hold a and c, in the same order, total 2, and b's IRI is nowhere in either

#### Scenario: a ruled shelf is joined
- **GIVEN** shelf X naming book d, whose rule is class `Book` with `genre` equal to `poetry`;
  books a and b of genre `poetry` and c of genre `prose`; a caller with a read Prohibition on b
- **WHEN** the caller lists books with `held_by=<X>`, then with `not_held_by=<X>`
- **THEN** the first page holds a and d, total 2, the second holds c, total 1, and no query the
  store was asked holds the IRI of a, b, c or d

#### Scenario: a deep listing names only the collections it enters
- **GIVEN** nesting shelf X naming book a and shelf Y, shelf Y naming book b and shelf X, and
  book c on no shelf
- **WHEN** books are listed with `held_by=<X>&deep=true`, then with `not_held_by=<X>&deep=true`
- **THEN** the first page holds a and b, total 2, the second holds c, total 1, and no query the
  store was asked holds the IRI of a, b or c

#### Scenario: a deep listing of collections
- **GIVEN** nesting shelf X naming book a and shelf Y; bookcase P, a collection of shelves,
  naming shelf X; and shelf Z on no shelf or bookcase
- **WHEN** shelves are listed with `held_by=<X>&deep=true`, then with
  `not_held_by=<X>&deep=true`, then with `held_by=<P>&deep=true`
- **THEN** the first page is empty, total 0; the second holds X, Y and Z, total 3; the third
  holds X, total 1, as Y is the structure of X

### Requirement: A referrers page builds only its own items

The router SHALL read and judge every referrer of the aggregate, as `Collaboration.referrers`
does, and SHALL build the items of the referrers page (class, `referrer_rp_path` and
`referrer_id`) only for the referrers of that page. The page SHALL equal the same slice of the
whole answer, and `total` and `hidden_count` SHALL stay those of the whole answer.

#### Scenario: a middle page
- **GIVEN** an author referred to by six books the reader may read and one it may not
- **WHEN** the reader reads the author's referrers with `limit=2&offset=2`
- **THEN** the page holds the third and fourth books of `Collaboration.referrers`, `total` is 6,
  `hidden_count` is 1, and only those two referrers were located

### Requirement: A consumer's own model keeps its schema in the document

When a consumer's own route uses a class with the name of a component the service publishes, and
the service does not publish that class itself, the OpenAPI document SHALL list the class under its
module-qualified name and the consumer's route SHALL refer to it so. The service's component, the
toolkit routes' references to it and those written by hand SHALL be unchanged. The service SHALL NOT
rename a generated class, a toolkit class or a registered refusal problem for its name.

#### Scenario: a model named like a toolkit component
- **GIVEN** a consumer's route that answers its own class `Problem` of the module `shop.routes`, with the field `mine`
- **WHEN** the OpenAPI document is built
- **THEN** the route refers to the component `shop__routes__Problem`, which has `mine`, and `Problem` is the toolkit's

#### Scenario: a route that answers a generated class
- **GIVEN** a consumer's route that answers the generated class `Book`
- **WHEN** the OpenAPI document is built
- **THEN** the route refers to the component `Book`, and no second component describes it

### Requirement: A listing bounds its contains texts

A listing over HTTP SHALL take at most `limits.max_contains` contains texts (50 by default), counted
over all its slots with repeats included, and SHALL answer more with `400 bad-query`. The MCP tool
`list_aggregates` SHALL refuse the same with that problem.

#### Scenario: too many texts
- **WHEN** books are listed with 25 `label~=` texts and 26 `isbn~=` texts
- **THEN** the answer is 400 `bad-query`, and 25 of each are answered 200

### Requirement: A page with names says who asks and whether the names were read

`AssignablePage` and `ThreadPage` SHALL carry `caller`, the principal of who asks, on every page, and
`names_read`. `names_read` SHALL be `false` when no identity is wired or the provider is unavailable,
and `true` otherwise, also when no principal on the page can be named; the answer SHALL be `200` in
each case.

#### Scenario: the caller is not on the page
- **GIVEN** a caller who may read the tenant and is not among the assignable principals
- **WHEN** it gets `rp-assignable`, and the comments of a book it did not comment on
- **THEN** the `caller` of each page is its principal, and neither page lists it

#### Scenario: the provider is down or not wired
- **GIVEN** an identity port that is unavailable, or a kit built without one
- **WHEN** a reader gets `rp-assignable`, and the comments of a book
- **THEN** each answer is 200 with `names_read` false

#### Scenario: a principal the provider does not name
- **GIVEN** an identity port that answers and does not name the principals of a page
- **WHEN** a reader gets the page
- **THEN** `names_read` is true, and no principal has a `display_name`

#### Scenario: a page with nobody to name
- **GIVEN** an identity port that is wired
- **WHEN** a reader gets a page past the last principal or comment
- **THEN** `names_read` is true, and the port is not called
