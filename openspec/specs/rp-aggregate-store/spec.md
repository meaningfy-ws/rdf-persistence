# rp-aggregate-store Specification

## Purpose
How aggregates are stored as RDF: one named graph per aggregate at a derived IRI, versioned and atomic commits through a unit of work, SPARQL never built from raw input, loaded graphs, unique keys across a tenant, and whole-database export and import.

## Requirements

### Requirement: One named graph per aggregate, at a derived IRI

The session SHALL store each aggregate (its root and owned parts) in one named graph whose IRI is
`graph_iri(root)`, derived from the root's IRI by one function, and SHALL never use the root's IRI
as a graph name. A tenant's root object SHALL live in the tenant's designated `meta` graph; the
session SHALL treat an IRI as its tenant root when its text equals the tenant IRI, whether either
is given as a string or as an rdflib `URIRef`.

#### Scenario: graph name
- **WHEN** a book with IRI `<b>` is committed
- **THEN** its triples are in the graph `graph_iri(<b>)` and no graph is named `<b>`

#### Scenario: URIRef tenant, string IRI
- **GIVEN** a session opened with the tenant IRI as a `URIRef`
- **WHEN** the tenant root is written and read with the IRI as a `str`
- **THEN** it is stored in the tenant's `meta` graph and the registry holds no `Aggregate` entry
  for it (and the same with the types swapped)

### Requirement: Stale writes are refused

A commit SHALL write in one guarded update that succeeds only if the stored version token of
every aggregate it replaces or removes equals the one the caller read, and SHALL confirm the
outcome with an `ASK` for the new tokens. A guard that does not match SHALL raise a conflict and
change nothing. A replace SHALL compare the version the caller read with the stored one before the
write guards run (the workflow's kept state and the consumer's aggregate rules), so a stale replace
is a conflict and never a rule's refusal (RFC 9110 §13.2.2, #708).

#### Scenario: two editors
- **WHEN** two sessions read version v7 of a book and both commit
- **THEN** the first commit stores a new version token and the second raises a conflict, and the
  stored book is the first one's

#### Scenario: a stale replace meets a rule that would refuse
- **WHEN** a client replaces a book with `If-Match` of a version since replaced, and a consumer rule
  reading the stored book would refuse the write
- **THEN** the answer is 409 `conflict`, the rule does not run, and the stored book is unchanged

### Requirement: SPARQL is never built by concatenating input

Every value that reaches a SPARQL query or update SHALL pass through one escaping or binding
function. A literal SHALL be read back by the store as exactly the string it was given, whatever
characters it holds.

#### Scenario: an injection attempt
- **WHEN** a filter value contains `"} ; DROP ALL ; #`
- **THEN** the query matches no book and the store is unchanged

#### Scenario: a control character followed by hex digits
- **WHEN** a literal holds a control character followed by hex digits, such as `"\x1f0000"`
- **THEN** it is stored and read back unchanged

### Requirement: RDF files load into a graph of their own

Graph loading SHALL parse a Turtle, RDF/XML, N-Triples or JSON-LD file, refuse it with the parser's
message if it does not parse, and otherwise put it into a new named graph owned by an aggregate.
Each format SHALL be named by its media type in the model. A JSON-LD file SHALL be read the way a
JSON-LD body is: a context that is not inline SHALL be refused without being fetched, and a file
whose content names a graph, or holds a relative IRI it gives no base for, SHALL be refused rather
than loaded in part.

#### Scenario: a broken file
- **WHEN** a Turtle file with a syntax error is loaded
- **THEN** loading fails with the parser's message and no graph is created

#### Scenario: a JSON-LD file that names a graph
- **WHEN** a JSON-LD file whose content sits in a graph with its own `@id` is loaded
- **THEN** loading fails saying a loaded file holds one graph, and no graph is created

#### Scenario: a JSON-LD file with a relative IRI
- **WHEN** a JSON-LD file whose node has the `@id` `book1` and no `@base` is loaded
- **THEN** loading fails saying the document must use absolute IRIs, and no graph is created

#### Scenario: a JSON-LD file with a remote context
- **WHEN** a JSON-LD file whose `@context` is a URL is loaded
- **THEN** loading fails, nothing is fetched, and no graph is created

### Requirement: A loaded graph can be read back

A session SHALL return, through `loaded_graph(iri, graph_iri)`, the triples of a graph loaded for
the aggregate `iri`, read from the store. A graph IRI that is not loaded for that aggregate SHALL
be reported as not found. The read SHALL be gated like any read of the aggregate: the session
checks no permission, and a consumer route checks `read` with `require_aggregate` before opening it.

#### Scenario: the loaded triples come back
- **GIVEN** an aggregate with a graph loaded from Turtle and committed with it
- **WHEN** the session reads that loaded graph
- **THEN** it holds exactly the triples that were loaded

#### Scenario: a graph of another aggregate
- **GIVEN** two aggregates, each with a loaded graph
- **WHEN** the session reads the first aggregate with the second one's graph IRI
- **THEN** it raises not found

#### Scenario: a caller without read
- **GIVEN** a principal with no `read` on the aggregate
- **WHEN** a consumer route checks `read` on the aggregate with `require_aggregate` before reading its loaded graph
- **THEN** the caller is refused and no session is opened

### Requirement: A session finds aggregates by slot values

A session SHALL return, through `find(cls, **equals)`, the IRIs of the tenant's aggregates of class
`cls` whose slots equal the given values; for a multivalued slot every given value SHALL be
present. A value given as `Contains(text=<text>)` SHALL instead match a case-insensitive
substring of a string-ranged slot, as a listing's `<slot>~=<text>` does. It SHALL never return
aggregates of another tenant or another class, and SHALL raise a clear error for a name that is
not a slot of `cls`, and for a `Contains` on a slot that holds no text or with an empty text.

#### Scenario: one match
- **GIVEN** two `Scan` aggregates in a tenant, one with `file_name` "a" and one with "b"
- **WHEN** the session finds scans with `file_name="a"`
- **THEN** it returns exactly the first scan's IRI

#### Scenario: other tenants and classes stay out
- **GIVEN** a `Scan` with `file_name` "a" in another tenant, and a `Book` with a slot valued "a"
- **WHEN** the session finds scans with `file_name="a"`
- **THEN** neither is returned

#### Scenario: an unknown slot
- **WHEN** the session finds scans with `colour="red"`
- **THEN** it raises an error naming `colour` and `Scan`

#### Scenario: a substring in any case
- **GIVEN** books labelled "Dune" and "Emma"
- **WHEN** the session finds books with `label=Contains(text="DUNE")`
- **THEN** it returns exactly the IRI of "Dune"

#### Scenario: a substring of a slot that holds no text
- **WHEN** the session finds books with `published=Contains(text="19")`
- **THEN** it raises a bad-query error

### Requirement: An aggregate's loaded graphs can be listed

A session SHALL return, through `loaded_graphs(iri)`, the IRIs of the graphs registered as loaded
for the aggregate `iri`, sorted by IRI, read from the store's registry. An aggregate with no loaded
graph SHALL give an empty list; an aggregate that does not exist SHALL be reported as not found; an
IRI the IRI policy does not mint for the tenant SHALL be refused as invalid. The session SHALL check
no permission; a consumer route checks `read` with `require_aggregate` before opening it.

#### Scenario: a later session finds the loaded graph
- **GIVEN** an aggregate committed with one loaded graph
- **WHEN** a new session lists the aggregate's loaded graphs
- **THEN** it gets exactly that graph's IRI, and `loaded_graph` reads it with that IRI

#### Scenario: the graph was replaced
- **GIVEN** an aggregate with a loaded graph, replaced with a list naming only a new loaded graph
- **WHEN** the session lists its loaded graphs
- **THEN** only the new graph's IRI is listed

#### Scenario: no loaded graph
- **GIVEN** an aggregate committed without loaded graphs
- **WHEN** the session lists its loaded graphs
- **THEN** the list is empty

#### Scenario: the aggregate was removed
- **GIVEN** an aggregate with a loaded graph that was then removed
- **WHEN** the session lists its loaded graphs
- **THEN** it raises not found

#### Scenario: an IRI the policy does not mint
- **WHEN** the session lists the loaded graphs of an IRI outside the tenant's policy
- **THEN** it raises invalid IRI and sends no query

### Requirement: The tenant root's loaded graphs are registered

A graph loaded for the tenant root and named in a commit of the root SHALL be registered like a
graph loaded for any aggregate: `loaded_graph(T, g)` SHALL read it, `loaded_graphs(T)` SHALL list
it, a later write of the root that does not name the loaded graphs SHALL keep them, and a replace
that lists other loaded graphs SHALL empty the ones it drops. The tenant root SHALL get no
`Aggregate` registry entry and SHALL appear in no listing.

#### Scenario: a root load comes back
- **GIVEN** a tenant whose root was committed with a graph loaded from Turtle
- **WHEN** a new session lists and reads the root's loaded graphs
- **THEN** it gets exactly that graph's IRI and exactly the loaded triples

#### Scenario: a rename keeps the root's loaded graph
- **GIVEN** a tenant root committed with one loaded graph
- **WHEN** the tenant is renamed
- **THEN** the root still lists that loaded graph and it still holds its triples

#### Scenario: a replace that drops a root load empties it
- **GIVEN** a tenant root committed with one loaded graph
- **WHEN** the root is replaced with an empty list of loaded graphs
- **THEN** the root lists no loaded graph and the graph holds no triple

### Requirement: A store exports and imports a whole database as N-Quads

The `Store` port SHALL export every named graph of a database as N-Quads in one read, and SHALL
import N-Quads into an existing database, adding the quads to their named graphs. Both SHALL raise
`DatabaseGone` for a database that does not exist. The store conformance suite SHALL prove both on
every adapter and on the fake.

#### Scenario: a round trip between two databases
- **GIVEN** a database with triples in two named graphs, one object a literal with a language tag and one a typed literal
- **WHEN** it is exported and the N-Quads are imported into an empty database
- **THEN** both graphs in the second database hold exactly the same triples

#### Scenario: a database that does not exist
- **WHEN** a dropped database is exported
- **THEN** the store raises `DatabaseGone`

### Requirement: Several aggregates of one tenant commit atomically

A session SHALL offer a transaction that collects adds, replaces and removes of aggregates of its
tenant and sends them as one update request. The request SHALL apply every change only if every
guard holds (each replaced or removed aggregate still has the version token given, each added
aggregate has no graph), and otherwise SHALL change nothing. The outcome SHALL be confirmed by one
`ASK`. A refused transaction SHALL raise a conflict that lists, sorted, the root IRIs found
conflicting by one read after the refusal; the list is a diagnosis and MAY be incomplete or empty.
The conflict's message SHALL name roots in words and SHALL NOT contain a graph IRI or a version
token. A transaction of removes only, whose aggregates another writer already removed, SHALL
succeed. A transaction SHALL refuse the same aggregate twice before sending anything, and SHALL
refuse any change after its block has ended. A store SHALL apply one update request of several
operations entirely or not at all; the store conformance suite SHALL prove it on every adapter.

#### Scenario: one root changed meanwhile
- **GIVEN** stored books A and B read by one unit of work
- **WHEN** A is changed by the unit of work, B is changed by another session meanwhile, and the
  unit of work commits A and B
- **THEN** a conflict naming B is raised and neither A nor B is changed in the store

#### Scenario: adds and a remove together
- **GIVEN** a unit of work adding three new books and removing a stored one
- **WHEN** it commits
- **THEN** the store holds the three books with new version tokens and not the removed one

#### Scenario: an add over an existing root
- **GIVEN** a transaction that replaces book A and adds book B, which already exists
- **WHEN** it is sent
- **THEN** a conflict naming B is raised and A keeps its old version

#### Scenario: the store fails during the request
- **GIVEN** a transaction of several changes
- **WHEN** the store fails before answering the update
- **THEN** the store error is raised and no change is visible (one request, one store transaction)

#### Scenario: a root twice
- **WHEN** a transaction is given book A twice
- **THEN** it is refused before any request is sent

#### Scenario: a conflict a person can read
- **GIVEN** a transaction that replaces book B, which another session changed meanwhile
- **WHEN** it is sent
- **THEN** the conflict lists B's IRI, and its message says B was changed by someone else since it
  was read, with no graph IRI and no version token

#### Scenario: removing what is already removed
- **GIVEN** a transaction that only removes book B, which another session removed meanwhile
- **WHEN** it is sent
- **THEN** it succeeds and nothing is written

#### Scenario: a request that fails part-way
- **GIVEN** an update request of two operations whose second fails when the store runs it
- **WHEN** it is sent to the fake store or to Fuseki
- **THEN** the request fails and the first operation is not applied

### Requirement: The unit of work removes roots and exposes version tokens

A unit of work SHALL remove a root it read, in the same atomic commit as its other changes. It
SHALL return, through `version(iri)`, the version token of a root it read or committed: the token
read, and after a commit the new one. Asking for a root it has neither read nor committed SHALL
raise a lookup error naming it. It SHALL take a root out of its pending changes through
`discard(iri)`, so the next commit neither writes nor removes that root: a new root is forgotten,
a root it read stays held at the version read; a root it does not hold SHALL raise a lookup error.

#### Scenario: record the version that was used
- **GIVEN** a stored book
- **WHEN** a unit of work gets the book and asks for its version
- **THEN** it gets the token `Session.get_graph` returns and the generic API sends as `ETag`

#### Scenario: after a commit
- **GIVEN** a unit of work that got a book, changed it and committed
- **WHEN** it asks for the book's version
- **THEN** it gets the new token, different from the one it read

#### Scenario: remove with the others
- **GIVEN** a unit of work that read books A and B, changed A and removed B
- **WHEN** it commits and A had changed meanwhile
- **THEN** a conflict names A, and B is still stored

#### Scenario: leave the clashing root out and commit the rest
- **GIVEN** a unit of work adding three new books, one of which already exists with other content
- **WHEN** its batch-mode commit raises a conflict, it discards the roots the conflict lists, and
  commits again
- **THEN** the other two books are stored and the existing book is unchanged

### Requirement: A commit has a size limit and an explicit batch mode

A unit of work SHALL refuse, before reading or writing, a commit of more roots than its limit
(500 by default), and SHALL refuse a limit below 1 when it is created. An HTTP route that meets
the limit SHALL answer 413 `payload-too-large`. With batch mode it SHALL commit in batches of at
most the limit, each batch atomic, and SHALL state that the whole is not atomic. A batch that
fails SHALL raise its error with its type and fields unchanged, saying how many batches were
committed, and the roots not yet committed SHALL stay pending so the same unit of work can retry.
Re-running the same changes in batch mode after an interruption SHALL end in the same stored state
for added roots whose own IRI and whose parts' IRIs are the same on every run: an added root that
already exists with the same triples, bookkeeping excluded, counts as committed.

#### Scenario: over the limit
- **GIVEN** a unit of work with a limit of 2 and three new books
- **WHEN** it commits without batch mode
- **THEN** it is refused with an error naming the limit, and nothing is written

#### Scenario: a batch fails and the same unit of work retries
- **GIVEN** a limit of 2 and a batch holding a book already stored as it would be written and a
  book that clashes with a stored one
- **WHEN** the batch-mode commit raises a conflict, the clashing stored book is removed, and the
  same unit of work commits in batch mode again
- **THEN** the conflict said how many batches were committed, and the retry writes only the book
  that clashed

#### Scenario: batches re-run after an interruption
- **GIVEN** three new books, a limit of 2, and a first batch-mode commit interrupted after its
  first batch
- **WHEN** a new unit of work adds the same three books and commits in batch mode
- **THEN** the store holds the three books once each

### Requirement: Unique keys hold across the aggregates of a tenant

When a schema declares a unique key on an aggregate root with the scope `tenant`, a commit SHALL be
refused if, once applied, two aggregates of that type in the same tenant would hold equal values
for every slot of the key. The check SHALL be part of the commit's one guarded update, so that of
two concurrent writes with the same key at most one succeeds, and a refused commit SHALL change
nothing. Values are equal when they are the same RDF term, after an `xsd:string` literal is read as the plain literal of the same text. For a key
without `consider_nulls_inequal: false`, an aggregate with a key slot absent SHALL claim nothing
and SHALL never conflict. For a key with `consider_nulls_inequal: false`, an absent slot SHALL
count as one value, equal only to another absence and never to a present value (an empty string
included), guarded in the same update as the present values; a key value equal to the toolkit's
absent marker SHALL be refused as an invalid body. Aggregates of other types, subclasses included, and
of other tenants SHALL never conflict. A refusal SHALL be a key conflict, told apart from a
version conflict, naming the roots of the commit whose key clashed. Like a version conflict's
roots, the kind of the refusal and its roots are a diagnosis read after the refusal: it can miss a
root or name one too many, and a clash whose holder is gone by then is reported as a lost race.

#### Scenario: two concurrent creates with the same key
- **GIVEN** the toy library declares a key on the book's ISBN and an active library tenant
- **WHEN** two sessions create two books with the same ISBN at the same time
- **THEN** exactly one commit succeeds, the other is refused as a key conflict, and the tenant
  holds one book with that ISBN

#### Scenario: a replace keeps its own key
- **GIVEN** a stored book holding an ISBN
- **WHEN** a session replaces that book without changing the ISBN
- **THEN** the commit succeeds

#### Scenario: a replace takes another aggregate's key
- **GIVEN** two stored books with different ISBNs
- **WHEN** a session replaces the second book with the first book's ISBN
- **THEN** the commit is refused as a key conflict naming the second book, and both books are
  unchanged

#### Scenario: a removed aggregate frees its key
- **GIVEN** a stored book holding an ISBN
- **WHEN** it is removed and a new book with the same ISBN is added
- **THEN** the add succeeds

#### Scenario: one commit moves a key and removes its holder
- **GIVEN** a stored book A holding an ISBN
- **WHEN** one unit of work removes A and adds a book B with A's ISBN
- **THEN** the commit succeeds

#### Scenario: two changes of one commit claim one key
- **WHEN** one unit of work adds two books with the same ISBN and commits
- **THEN** a key conflict naming both is raised before any request is sent

#### Scenario: absent keys never conflict
- **GIVEN** the key on the book's ISBN, without `consider_nulls_inequal: false`
- **WHEN** two books without an ISBN are added
- **THEN** both commits succeed

#### Scenario: concurrent creates with the slot absent
- **GIVEN** the key `title_subtitle` on `[title, subtitle]` with `consider_nulls_inequal: false`
- **WHEN** two concurrent creates of "Dune" with no subtitle run
- **THEN** exactly one succeeds and the other raises `KeyConflict`

#### Scenario: a present value differs
- **GIVEN** the key `title_subtitle` with `consider_nulls_inequal: false`, and "Dune" with no
  subtitle stored
- **WHEN** "Dune" / "Messiah" is created
- **THEN** it is accepted

#### Scenario: an empty value is not an absence
- **GIVEN** the key `title_subtitle` with `consider_nulls_inequal: false`, and "Dune" with no
  subtitle stored
- **WHEN** "Dune" with the subtitle `""` is created
- **THEN** it is accepted

#### Scenario: a key without the option behaves as before
- **GIVEN** the key `title_subtitle` on `[title, subtitle]` without `consider_nulls_inequal: false`,
  and "Dune" with no subtitle stored
- **WHEN** another "Dune" with no subtitle is created
- **THEN** it is accepted, and, as before this change, the absent slot claims nothing and no key guard is sent for it

#### Scenario: the same key in two tenants
- **GIVEN** two active library tenants
- **WHEN** each adds a book with the same ISBN
- **THEN** both commits succeed

#### Scenario: a version conflict is not a key conflict
- **GIVEN** a stored book read at a version, then changed by another session
- **WHEN** the first session replaces it with another book's ISBN
- **THEN** a version conflict is raised, not a key conflict

### Requirement: Existing key duplicates can be reported

A session SHALL report, for each declared key, the key values its tenant's aggregates already
repeat and the roots that hold each, without changing anything. For a key with
`consider_nulls_inequal: false`, aggregates that share an absent slot SHALL be reported, the
absence shown as the toolkit's absent marker IRI.

#### Scenario: a key declared over duplicates
- **GIVEN** a tenant holding two books with the same ISBN, stored before the key was declared
- **WHEN** an operator asks a session of that tenant for its key duplicates
- **THEN** the report names the key, the ISBN and both books, and the store is unchanged

#### Scenario: duplicates that share an absence
- **GIVEN** the key `title_subtitle` with `consider_nulls_inequal: false`, and two stored "Dune"
  books with no subtitle
- **WHEN** an operator asks for the key duplicates
- **THEN** the report names the key, the values "Dune" and the absent marker IRI, and both books

### Requirement: A session finds aggregates without a value for a slot

`Session.find(cls, slot=None)` SHALL return the aggregates of `cls` that have no value for `slot`,
combined with the other filters as any filter is. `None` inside a list, or with another value for
the same slot, SHALL raise `ValueError`.

#### Scenario: absence
- **GIVEN** two stored aggregates of a class, one with `slot` set and one without
- **WHEN** the session finds with `slot=None`
- **THEN** it returns only the second's IRI

#### Scenario: absence with another filter
- **GIVEN** the same two aggregates
- **WHEN** the session finds with `slot=None` and the second's label
- **THEN** it returns only the second's IRI

#### Scenario: absence and a value together
- **WHEN** the session finds with `slot=[None, "x"]`
- **THEN** `ValueError` is raised

### Requirement: find filters through references

`Session.find` SHALL accept a keyword whose name is a path, `<reference>.<slot>`, with the same
meaning and refusals as a listing's path filter. On a session opened with no caller it SHALL
ignore prohibitions as it does for every filter; on a session opened for a caller it SHALL leave
out, before it pages, every aggregate a Prohibition of `read` hides from the caller.

#### Scenario: a dotted keyword
- **GIVEN** a book written by an author labelled "Frank Herbert"
- **WHEN** a service calls `find(Book, **{"written_by.label": "Frank Herbert"})`
- **THEN** the book's IRI is returned

#### Scenario: a hidden book through a caller's session
- **GIVEN** two books written by "Frank Herbert", one under a Prohibition of `read` for the caller
- **WHEN** a session opened for the caller calls `find(Book, **{"written_by.label": "Frank Herbert"})`
- **THEN** only the other book's IRI is returned

### Requirement: A dependent part is written only while its whole exists

An add or a replace of a dependent part SHALL check, in the same update request as the write, that
its whole exists and is of the class the pointer ranges over (or a subclass). Otherwise the write
SHALL raise `NotFound` naming the whole, and nothing SHALL be written; this holds also when the
whole is removed after the check and before the write's request is applied. A whole added or
replaced in the same transaction SHALL be judged by the triples collected for it. A part SHALL
hold at most one pointer value, exactly one when the pointer slot is required, and never its own
IRI (`InvalidBody` otherwise). A part with no pointer value stands alone, as a root of its own: it
SHALL be written with no whole check. A replace that changes the pointer, from one whole to
another, from none to one or from one to none, SHALL raise `Conflict` naming the slot, and nothing
SHALL be written. A part write SHALL NOT read, guard or change the whole's version token.

#### Scenario: the whole is there
- **GIVEN** a stored audit A1
- **WHEN** a session adds result R1 pointing at A1
- **THEN** R1 is stored and A1 keeps its version

#### Scenario: the whole is gone
- **GIVEN** audit A1 deleted
- **WHEN** a session adds result R1 pointing at A1
- **THEN** `NotFound` names A1 and R1 has no graph

#### Scenario: the whole is deleted while the part is being written
- **GIVEN** a session that has checked A1 exists and is about to send R1's add
- **WHEN** another session deletes A1 before R1's request is applied
- **THEN** `NotFound` names A1 and R1 has no graph

#### Scenario: a pointer to an aggregate of another class
- **WHEN** a session adds result R1 pointing at a book
- **THEN** `NotFound` names the book and nothing is written

#### Scenario: the pointer is fixed
- **GIVEN** stored result R1 pointing at A1, and audit A2
- **WHEN** R1 is replaced pointing at A2
- **THEN** `Conflict` names `of_audit` and R1 is unchanged

#### Scenario: a part with no whole
- **GIVEN** `of_audit` optional
- **WHEN** a session adds result R1 with no `of_audit`
- **THEN** R1 is stored and no whole is read

#### Scenario: a required pointer left empty
- **GIVEN** `of_audit` required
- **WHEN** a session adds result R1 with no `of_audit`
- **THEN** `InvalidBody` is raised and R1 has no graph

#### Scenario: the pointer cannot be added later
- **GIVEN** `of_audit` optional, stored result R1 with no `of_audit`, and stored audit A1
- **WHEN** R1 is replaced pointing at A1
- **THEN** `Conflict` names `of_audit` and R1 is unchanged

#### Scenario: parallel parts
- **GIVEN** a stored audit A1
- **WHEN** two sessions add results R1 and R2 of A1 at the same time
- **THEN** both are stored and neither is a conflict

### Requirement: Deleting a whole deletes its dependent parts

Removing an aggregate SHALL remove, in the same update request, every dependent part that points at
it, transitively, each with its loaded graphs, registry entries and dependent records, all or
nothing, whatever path removes it (session, transaction, unit of work). The parts SHALL be counted
before anything is written, each aggregate once: when the transaction's roots and the parts exceed
`max_roots`, it SHALL raise `CommitTooLarge` whose message gives the limit and not the number of
parts. A part added or replaced in the same transaction as the removal of its whole, whether the
caller removes that whole or the cascade reaches it, SHALL raise `Conflict` naming both, nothing
sent; the checks a commit makes of its own links to removed roots SHALL include the cascaded ones.
A part written, changed or removed after the parts were read and before the removal is applied
SHALL make the removal a `Conflict` naming the whole; a caller retries it. A part of a class annotated `rp_on_referenced_delete: refuse`
that an aggregate outside the cascade refers to SHALL refuse the whole removal with `InUse`; the
pointers of the cascade's own parts SHALL NOT count. The commit SHALL record one activity with one
invalidation per removed aggregate. An error SHALL name a cascaded part only when the caller may
read it. A unit of work committed in batches SHALL cascade each batch within its own limit, as one
transaction: a batch that fails SHALL raise its own error, its message saying how many batches were
committed before it, and SHALL leave the earlier batches committed. A part with no pointer value
SHALL be reached by no cascade.

#### Scenario: a whole with parts on two levels
- **GIVEN** audit A1 with results R1 and R2, R1 with finding F1 and a loaded graph L1
- **WHEN** A1 is removed
- **THEN** A1, R1, R2, F1 and L1 are gone, in one request, and one `Remove` activity holds four
  invalidations

#### Scenario: a standalone part keeps out of the cascade
- **GIVEN** `of_audit` optional, result R1 with no `of_audit`, and result R2 of audit A1
- **WHEN** A1 is removed
- **THEN** R2 is gone and R1 remains

#### Scenario: above the limit
- **GIVEN** `max_roots` 3 and audit A1 with three results
- **WHEN** A1 is removed
- **THEN** `CommitTooLarge` gives the limit 3 and nothing is removed

#### Scenario: a refusing part referred to from outside
- **GIVEN** finding F1 of A1, `AuditFinding` annotated `refuse`, and audit A2 citing F1
- **WHEN** A1 is removed
- **THEN** `InUse` is raised and A1, its results and F1 remain

#### Scenario: a part written during the delete
- **GIVEN** the removal of A1 has read its parts
- **WHEN** another session adds R3 of A1 before the removal is applied
- **THEN** the removal is a `Conflict` naming A1 and nothing is removed

#### Scenario: a unit of work that removes a whole and one of its parts
- **GIVEN** `max_roots` 4
- **WHEN** a unit of work removes A1 and R2 and commits
- **THEN** A1, R1, R2 and F1 are removed once each, and the commit is not too large

#### Scenario: a part added under a whole the cascade reaches
- **WHEN** a transaction removes A1 and adds finding F9 of R1
- **THEN** `Conflict` names F9 and R1, and nothing is sent

#### Scenario: a link to a part the cascade removes
- **GIVEN** `AuditFinding` annotated `refuse`
- **WHEN** a transaction removes A1 and adds audit A2 citing F1
- **THEN** `InUse` is raised and nothing is sent

#### Scenario: a later batch whose cascade is too large
- **GIVEN** `max_roots` 2, audits A1 and A2 without results, and audit A3 with results R1 and R2
- **WHEN** a unit of work removes A1, A2 and A3 and commits in batches
- **THEN** `CommitTooLarge` gives the limit 2 and says 1 of 2 batches was committed before it
- **AND** A1 and A2 are removed, and A3, R1 and R2 remain

#### Scenario: a part written in a batch after its whole's batch
- **GIVEN** `max_roots` 1 and audit A1
- **WHEN** a unit of work removes A1, then adds result R3 of A1, and commits in batches
- **THEN** `NotFound` names A1 and says 1 of 2 batches was committed before it
- **AND** A1 is removed and R3 is not stored

### Requirement: A value maps to and from a graph

The `Mapper` SHALL write an object of a class with no identifier slot (a value) to a graph through
`value_to_graph(obj, root)`, rooted at the IRI `root` the caller names, and SHALL read it back
through `value_from_graph(cls, graph, root)` from that IRI. The root SHALL be required and SHALL be
an IRI: a blank node or no root SHALL be refused, and the reader SHALL NOT search the graph for a
root. A slot that is owned, or whose range class has no identifier slot, SHALL be written as a
nested node and read back as an object; an enum value SHALL be written as its meaning IRI when it
has one; any other slot SHALL be written as the aggregate path writes it. An absent multivalued
slot SHALL be read as an empty list. A list SHALL NOT keep its order: the reader SHALL return the
same order on every read of the same triples. Both calls SHALL refuse a class with an identifier
slot and a class outside the mapper's schema. `value_to_graph` SHALL be the only supported producer
of a graph `value_from_graph` reads. A value written so and loaded as a graph of an aggregate SHALL
read back, through the session's `loaded_graph`, as an object equal to the one written.

#### Scenario: a value round-trips at its named root
- **GIVEN** a loan check with the status `overdue` and the findings `a` and `b`
- **WHEN** it is written at the IRI `https://example.org/checks/1` and read back from that IRI
- **THEN** the object read equals the check

#### Scenario: two values in one graph
- **GIVEN** one graph holding two loan checks, each written at its own IRI
- **WHEN** each is read back from its IRI
- **THEN** each object read equals the check written at that IRI

#### Scenario: an empty list comes back empty
- **GIVEN** a loan check with no findings, given as an empty list
- **WHEN** it is written and read back
- **THEN** its findings are an empty list

#### Scenario: a list comes back in one order
- **GIVEN** a loan check with the findings `b` and `a`
- **WHEN** it is written and read back twice
- **THEN** both reads hold the findings `a` and `b`, in that order

#### Scenario: a root that is not an IRI
- **WHEN** a loan check is written or read with a blank node, or no root, as its root
- **THEN** the call is refused, saying the root must be an IRI

#### Scenario: a root the graph does not hold
- **WHEN** a loan check is read from a graph at an IRI the graph says nothing about
- **THEN** the read is refused, naming the IRI

#### Scenario: a class with an identifier
- **WHEN** a book is written or read as a value
- **THEN** the call is refused, naming the aggregate call to use

#### Scenario: a value in a loaded graph
- **GIVEN** a loan check written to a graph at a named IRI, loaded for a book and committed with it
- **WHEN** a new session reads that loaded graph and the check is read from it at that IRI
- **THEN** the object read equals the check

### Requirement: A write guard's context checks what it is given

A transaction SHALL hand each write guard a context whose `rely_on` and `rely_on_absent` add
guards to the transaction's commit. A context built outside a transaction SHALL NOT accept an
absence guard it cannot check: calling its default `rely_on_absent` SHALL raise a programming
error that says the context checks no absence guard, and SHALL NOT return as if the guard held.
A context built outside a transaction SHALL always be given its own `rely_on`.

#### Scenario: a context built by hand refuses an absence guard
- **GIVEN** a write guard context built outside a transaction, without `rely_on_absent`
- **WHEN** a guard calls its `rely_on_absent`
- **THEN** a programming error is raised that says the context checks no absence guard

#### Scenario: a transaction's context takes an absence guard
- **GIVEN** a transaction collecting a change
- **WHEN** a guard calls `rely_on_absent` on the context the transaction handed it
- **THEN** nothing is raised, and the commit fails with a conflict if a graph the transaction does not write then matches

### Requirement: An aggregate's slots map to and from its graph

The `Mapper` SHALL write an aggregate to its graph (`to_graph`) and read it back (`from_graph`)
slot by slot: a string slot SHALL be written as a plain literal and read back as its text, a date
slot as an `xsd:date` literal read back as a date, an integer or a boolean slot read back as a
Python `int` or `bool`, an enum slot read back as the value written, and a slot that refers to
another aggregate SHALL be read back as the IRI it holds, unchanged. A multivalued slot of literal
or IRI values SHALL NOT keep the order its values were written or added in: the reader SHALL
return them in the code-point order of their text, then of their language tag, so the same triples
read in the same order on every read. This requirement does not state the order of nested values. A graph holds a statement once, so equal values of a multivalued slot SHALL come back
as one value. An IRI read from a slot whose range is neither an IRI type nor a class SHALL be
refused as stored data that cannot be decoded (`StoredDataInvalid`), with a message that names the
class and the slot, as a language-tagged literal in such a slot is; it SHALL NOT be read as its
text (#656).

#### Scenario: each slot kind round-trips
- **GIVEN** a book with the ISBN `978-0`, published on 1965-08-01, of the genre fiction, with
  chapters numbered 1 and 2, and a shelf that nests
- **WHEN** each is written to a graph and read back
- **THEN** the ISBN is the text `978-0`, the date is 1965-08-01, the genre is the fiction value,
  the chapter numbers are the integers 1 and 2 and the shelf's `nests` is `True`
- **AND** the graph holds the ISBN as a plain literal and the date as an `xsd:date` literal

#### Scenario: a reference comes back as the IRI it holds
- **GIVEN** a book that references a shelf and a prequel, and a scan that references a book
- **WHEN** each is written and read back
- **THEN** each reference is the IRI it held

#### Scenario: a list comes back in one order
- **GIVEN** two graphs of one book, each holding the titles `"Dune"@en` and `"Dune"@fr`, added in
  opposite orders
- **WHEN** the book is read from each graph
- **THEN** both reads hold the `en` title first, then the `fr` title

#### Scenario: equal values of a list come back as one
- **GIVEN** a book whose authors are given as `Ann` and `Ann`
- **WHEN** it is written and read back
- **THEN** its authors are `Ann`, once

#### Scenario: an IRI in a string slot is refused
- **GIVEN** the graph of a book whose authors also hold the IRI `urn:x`
- **WHEN** the book is read from the graph
- **THEN** the read is refused as stored data that cannot be decoded
- **AND** the message names `Book.authors` and the IRI

### Requirement: A session opened from the schema enforces the schema's invariants

`open_schema_session` SHALL open a session whose unique keys, refusal of referenced removals,
dependent records and links of dependence are derived from the schema it is given, all enforced
unless the caller names one in `without`. The names SHALL be `keys`, `removals`,
`dependent_records` and `dependence`; any other name SHALL be refused with `ValueError` naming it,
before a session opens. The service kit SHALL give `Tenancy` the bundle's removals, dependent
records and dependence, and `Tenancy` SHALL derive the keys with the same function, so a session
the kit opens and one opened with `open_schema_session` on the same schema enforce the same
invariants. Write guards SHALL NOT be derived: the caller passes them, as to
`open_session`. `open_session` SHALL keep its signature and defaults.

#### Scenario: a duplicate key is refused
- **GIVEN** a schema whose `Book` has a tenant-scoped key on `isbn`, and a session opened with `open_schema_session` and nothing in `without`
- **WHEN** two books with one ISBN are committed
- **THEN** the commit is refused with a key conflict and nothing is written

#### Scenario: a referenced removal is refused
- **GIVEN** an author a book refers to, in a session opened with `open_schema_session`
- **WHEN** the author is removed and the session commits
- **THEN** the commit is refused with `InUse`, and the author remains

#### Scenario: an invariant switched off by name
- **GIVEN** the schema of the first scenario
- **WHEN** a session is opened with `without={"keys"}` and two books with one ISBN are committed
- **THEN** both are written

#### Scenario: an unknown name
- **WHEN** a session is opened with `without={"key"}`
- **THEN** it is refused with `ValueError` naming `key`, and no session opens

#### Scenario: the kit and the factory agree
- **GIVEN** the schema of the first scenario, a service kit built on it, and a session opened on it with `open_schema_session`
- **WHEN** each commits two books with one ISBN, and each removes an author a book refers to
- **THEN** both refuse the duplicate with a key conflict and the removal with `InUse`, and nothing is written

### Requirement: An owned part is read as the class it is stored as

The `Mapper` SHALL read an owned part, and on the value path a nested value, as the most specific
of its stored `rdf:type` classes that belong to the concrete family of the slot's range (the
range when concrete, and its concrete descendants). A part with no stored type SHALL be read as
the range when the range is concrete and has no descendant. Any other part (typed outside the
family, typed only as an abstract class, or untyped over a range with descendants) SHALL raise
`StoredDataInvalid` naming the owner class, the slot, the node, its stored types and the classes
allowed. The `Mapper` SHALL write a part with the type of its own class, as it does.

#### Scenario: both kinds round-trip
- **GIVEN** a book holding a print format of 300 pages printed by author a1, and a digital format
  with a file size and one checksum
- **WHEN** it is written to a graph and read back
- **THEN** the formats are a `PrintFormat` with 300 pages and the IRI of a1, and a `DigitalFormat`
  with its file size and its checksum

#### Scenario: a part typed only as the abstract class
- **GIVEN** a stored book whose format node is typed only `lib:Format`
- **WHEN** the book is read
- **THEN** the read raises `StoredDataInvalid` naming `Book.formats`, `lib:Format`, `PrintFormat`
  and `DigitalFormat`

#### Scenario: a part typed outside the family
- **GIVEN** a stored book whose format node is typed `lib:Note`
- **WHEN** the book is read
- **THEN** the read raises `StoredDataInvalid` naming `Book.formats` and the allowed classes

#### Scenario: a part with two types of the family
- **GIVEN** a stored chapter whose note node is typed `lib:Note` and `lib:MarginNote`
- **WHEN** the book is read
- **THEN** the note is a `MarginNote`

### Requirement: A session reaches its store through one scope

Every query, update and graph upload a session makes, from any of its parts or its transaction,
SHALL go through the session's one `SessionScope`, and only the scope SHALL build the session's
catalogue. A session module that calls the store or builds a catalogue another way SHALL fail the
developer checks, naming the module and the line.

#### Scenario: a part calls the store directly
- **GIVEN** a module of the session's parts that calls `query` on a store it holds
- **WHEN** the developer checks run
- **THEN** they fail, naming that module and line

#### Scenario: a part calls the store through the scope
- **GIVEN** a module of the session's parts that calls `query` on the session's scope
- **WHEN** the developer checks run
- **THEN** they pass

### Requirement: A session reads listings through the catalogue it is given

`open_session` and `Session` SHALL take an optional `catalogue`, a `Catalogue`; `find`,
`find_graphs` and `page` SHALL read through it, and `Session.catalogue` SHALL return it. Without
one, the session SHALL read through a `SparqlCatalogue` over its own store, database and registry,
built once per session, with the results it gave before this change.

#### Scenario: a session given a catalogue
- **GIVEN** a session opened with a catalogue that records each plan it is given
- **WHEN** `find` is called for books labelled "Dune", and `page` for a plan
- **THEN** the catalogue received one walk plan for `find` and the page plan for `page`, and the session returned what the catalogue answered

#### Scenario: a session given no catalogue
- **GIVEN** a session opened without a catalogue
- **WHEN** its `catalogue` is read twice
- **THEN** both reads give the same `SparqlCatalogue`, over the session's store, database and registry

### Requirement: An HTTP adapter tries a connection again

An HTTP adapter of the toolkit (the SPARQL store, the identity provider, the JWKS client) built
without a transport of the caller's SHALL try to open a connection up to `max_attempts` times in
all before it raises its unavailable error, and SHALL NOT send again a request that reached the
server. It SHALL keep the proxies the environment names; a request that goes through a proxy MAY
go without the retry. An adapter built with a transport SHALL use that transport as given.

#### Scenario: an environment proxy is kept
- **GIVEN** `HTTPS_PROXY` set and an HTTP adapter built with no transport
- **WHEN** its client is made
- **THEN** a request to an `https` address goes through the proxy

#### Scenario: the attempts follow the setting
- **GIVEN** an HTTP adapter built with no transport and `max_attempts` 3
- **WHEN** its client is made
- **THEN** its transport retries a failed connection 2 times

#### Scenario: a store that stays unreachable
- **GIVEN** a store adapter with no transport, `max_attempts` 2, whose address refuses connections
- **WHEN** a query is sent
- **THEN** the store's unavailable error is raised

#### Scenario: a request that reached the server is not sent again
- **GIVEN** an HTTP adapter built with a transport that times out reading the answer
- **WHEN** a request is sent
- **THEN** the unavailable error is raised and the transport was called once

### Requirement: A compact IRI in an IRI slot is expanded on write

When a unit of work whose mapper was given the generated context's expansion commits, each
value of the form `prefix:local` in a slot that holds IRIs and is neither an enum nor an
identifier, on the root and its owned parts, SHALL be expanded to the full IRI the context gives,
before any write guard or validator reads it; a value no declared prefix expands SHALL be kept as
given. The service kit's mapper SHALL be given it. A mapper built without it SHALL keep every value
as given. The string arguments of the toolkit's own verbs SHALL NOT be expanded. Data stored before
SHALL NOT be changed.

#### Scenario: values written through the kit
- **GIVEN** a schema declaring the prefix `ex` for `https://example.org/`
- **WHEN** a book is written through the service kit with the reference value <value>
- **THEN** the stored object is <stored>

  | value | stored |
  |---|---|
  | `ex:b2` | `https://example.org/b2` |
  | `zz:b2` | `zz:b2` |
  | `https://example.org/b3` | `https://example.org/b3` |

#### Scenario: a mapper without the expansion
- **WHEN** a mapper built without the expansion writes `ex:b2`
- **THEN** the stored object is the IRI `ex:b2`, as before

### Requirement: A commit that cannot be confirmed is not reported as a store fault

When a confirming read of an accepted commit fails with a store fault, the session SHALL make the
confirming reads once more, the only case in which the one `ASK` of a commit is asked twice. When
they fail with a store fault again, it SHALL raise `CommitUnconfirmed`, a `StoreUnavailable` saying
the change may be stored, and SHALL NOT hand the commit to its hook; a stored activity SHALL stay
pending for the relay. Any other error SHALL be raised as it is.

#### Scenario: a fault at one moment
- **GIVEN** a stored book at version v1 and a store that fails the first read after the next update
- **WHEN** the book is replaced
- **THEN** the commit returns the new version, the book is stored at it, and the session's hook
  receives the `Replace` activity once

#### Scenario: the store keeps failing
- **GIVEN** a stored book at version v1 and a store that fails the first two reads after the next update
- **WHEN** the book is replaced
- **THEN** the commit raises `CommitUnconfirmed`, the session's hook receives nothing, and once the
  store answers again the book is found stored at a new version with its activity pending

#### Scenario: a refused commit with a fault at one moment
- **GIVEN** a stored book that another writer replaced after it was read, and a store that fails
  the first read after the next update
- **WHEN** the book is replaced at the version read
- **THEN** the commit raises a conflict naming the book and the stored book is the other writer's

#### Scenario: over the HTTP API
- **GIVEN** a service whose store fails the first two reads after the next update
- **WHEN** a client replaces a book with `PUT` and then reads it with `GET`
- **THEN** the `PUT` is answered 503 with the problem type `unavailable`, and the `GET` shows the
  value the `PUT` sent, at a new version
