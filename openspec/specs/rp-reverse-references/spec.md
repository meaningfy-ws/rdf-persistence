# rp-reverse-references Specification

## Purpose
Listing the aggregates of a tenant that reference a given one, where what the caller may not read
is counted and never named.

## Requirements

### Requirement: A session lists the referrers of a resource

A collaboration SHALL return (a collaboration is the access-aware service the kit opens over a
session for an authorised caller), through `referrers(iri)`, every aggregate of the tenant whose stored triples refer
to `iri`, each with the referrer's IRI, its class and the slot that refers, read across the
aggregate graphs of the tenant database by the toolkit. The link that makes a comment depend on
`iri` (its target) SHALL NOT count: a comment is deleted with `iri`. Activity records, a
transition's among them, are not aggregates and SHALL NOT be listed; a transition record stored
before this change (`rp:TransitionRecord`) is an ordinary aggregate and SHALL be listed like any
other. The caller SHALL need `read` on `iri`. A referrer that refers by
several slots SHALL be listed once per slot. A referrer stored with several types SHALL be listed
once per slot, as the most specific of the schema classes among its types (of unrelated ones, the
first by name), and counted once in `total`. The call SHALL accept an optional class and an
optional slot that narrow the result. An IRI the IRI policy does not mint for the tenant SHALL be
refused as invalid; an IRI nothing refers to SHALL give an empty result.

#### Scenario: two books on the same shelf
- **GIVEN** two books whose `shelf` slot refers to shelf s, and a third book on another shelf
- **WHEN** a session lists the referrers of s
- **THEN** it gets exactly the two books, each with class `Book` and slot `shelf`

#### Scenario: narrowed by slot
- **GIVEN** a book whose `sequel_of` refers to book b and a note whose `about` refers to book b
- **WHEN** a session lists the referrers of b with slot `sequel_of`
- **THEN** it gets only the book

#### Scenario: an unused resource
- **WHEN** a session lists the referrers of a shelf that no aggregate refers to
- **THEN** it gets an empty list and a hidden count of zero

#### Scenario: a referrer stored with two types
- **GIVEN** a shelf stored with the types `Shelf` and `StudyShelf` whose members name book b
- **WHEN** a session lists the referrers of b
- **THEN** the shelf is listed once, with class `StudyShelf`, at the `study-shelves` path, and the
  total is 1

### Requirement: Referrers the caller may not read are counted, not listed

The result SHALL list only referrers the caller may `read`, as the access check decides for the
session's principal, and SHALL report the number of the other referring aggregates (each counted
once, whatever its slots) as a hidden count, without their IRIs, classes or slots. The hidden
count SHALL be the same whatever class or slot the call narrows by, so that narrowing cannot
reveal the class or slot of a hidden referrer. A comment is
readable as a referrer only when the caller may read its target and would see it in the
target's thread or, for one of another class (`rp-discussion`), by its audience.

#### Scenario: a hidden referrer
- **GIVEN** two books on shelf s, and a principal holding `read` on only one of them
- **WHEN** that principal lists the referrers of s
- **THEN** it gets the one book it may read and a hidden count of one

#### Scenario: narrowing does not change the hidden count
- **GIVEN** two books on shelf s, and a principal holding `read` on only one of them
- **WHEN** that principal lists the referrers of s narrowed to a class or slot the hidden book does not have
- **THEN** it gets no hidden book's class or slot, and the hidden count is still one

### Requirement: A class may refuse deletion while referenced

A class annotated `rp_on_referenced_delete: refuse` SHALL have the generic delete and
`session.remove` refuse to delete an aggregate that other aggregates reference, inside the delete's
transaction, with `409` problem `in-use` (`InUse` in-process) naming the readable referrers and
counting the unreadable ones. A class without the annotation SHALL behave as before. An aggregate
whose root has no `rdf:type` SHALL NOT count as a referrer, whether the store's guard or the
commit's check of the links it adds judges it. The `InUse` message SHALL read
`<iri> is still referred to` for one refused root and `<iri>, <iri> are still referred to` for
several, the roots sorted; a refusal veiled for a hidden cascaded part SHALL say
`a dependent part of it is` for one root and `a dependent part of each is` for several.

#### Scenario: a referenced aggregate
- **GIVEN** `Author` annotated `refuse` and a `Book` referring to it
- **WHEN** a caller deletes the author
- **THEN** the answer is 409 `in-use` naming the book, and the author remains

#### Scenario: only an unreadable referrer
- **GIVEN** the only referrer is unreadable to the caller
- **WHEN** the caller deletes
- **THEN** the answer is 409 with `hidden_count: 1` and no referrer named

#### Scenario: no referrer
- **WHEN** an unreferenced author is deleted
- **THEN** the answer is 204

#### Scenario: a cascade over a referenced member
- **GIVEN** a collection of `Author`s naming an author that a `Book` refers to
- **WHEN** a caller deletes the collection with its members (`delete_cascade`)
- **THEN** `InUse` names the author and the book, and neither the collection nor any member is deleted

#### Scenario: a cascade whose only referrers go with it
- **GIVEN** a collection of `Author`s naming an author that nothing else refers to
- **WHEN** a caller deletes the collection with its members
- **THEN** the collection and the author are deleted

#### Scenario: opt-in only
- **GIVEN** a class without the annotation and a referrer
- **WHEN** it is deleted
- **THEN** it is deleted as before

#### Scenario: an untyped root added in the same commit
- **GIVEN** `Author` annotated `refuse` and a stored author A
- **WHEN** one transaction removes A and adds a root with no `rdf:type` whose graph links to A
- **THEN** the commit is not refused with `InUse`, as a later commit adding that root would not be

#### Scenario: a typed root added in the same commit
- **GIVEN** `Author` annotated `refuse` and a stored author A
- **WHEN** one transaction removes A and adds a `Book` linking to A
- **THEN** `InUse` is raised naming A, and nothing is sent

#### Scenario: the message agrees in number
- **GIVEN** `Author` annotated `refuse`, authors A1 and A2, and a `Book` referring to both
- **WHEN** one transaction removes A1 and A2
- **THEN** the `InUse` message reads `A1, A2 are still referred to`; removing A1 alone reads `A1 is still referred to`

### Requirement: A marked dependent goes with the root it references

When a dependent class's reference slot carries `rp_delete_with_referenced: true` (DEC-1), a
delete of a root that slot names SHALL remove, in the same transaction and under the caller's
access, every dependent that names it, with its loaded graphs and its own dependent parts, before
the referrer guard judges the root (DEC-2). It SHALL do so whether or not the root's class carries
`rp_on_referenced_delete`. Each such dependent SHALL need the caller's right to delete it. Nothing
SHALL be removed when the delete is refused, and the refusal SHALL name only the referrers that do
not go with the root. A dependent that names the root through a marked slot and is written after
the delete read the dependents, or in the same commit, SHALL make the delete fail with `Conflict`.
A marked dependent is not one of the records a remove drops (`dependent_records`): it is an
aggregate removed with its version check, loaded graphs, dependent parts and delete rules.

#### Scenario: the records go with B
- **GIVEN** a dependent record of A that references B through a marked slot, and B's class refuses
  a referenced delete
- **WHEN** B is deleted through the generic DELETE route
- **THEN** the record and its loaded graph are removed in the same transaction and B is deleted

#### Scenario: another referrer still refuses
- **GIVEN** B is also referenced by a root that is not marked to go with it
- **WHEN** B is deleted
- **THEN** the delete is refused naming only that root, and no record is removed

#### Scenario: a record the caller may not delete
- **GIVEN** the caller may not delete one of the marked records
- **WHEN** B is deleted
- **THEN** the delete is refused and nothing is removed

#### Scenario: a root that does not refuse
- **GIVEN** a record that references B through a marked slot, and B's class without
  `rp_on_referenced_delete`
- **WHEN** B is deleted
- **THEN** the record is removed with B

#### Scenario: a record naming two roots
- **GIVEN** a record whose multivalued marked slot names B1 and B2
- **WHEN** B1 is deleted
- **THEN** the record is removed, and B2 remains

#### Scenario: a record written after the read
- **GIVEN** a record naming B through a marked slot, committed after the delete of B read B's
  records and before it is applied
- **WHEN** the delete of B is applied
- **THEN** it fails with `Conflict` naming B, and nothing is removed

#### Scenario: a record written in the same commit
- **WHEN** one transaction removes B and adds a record naming B through a marked slot
- **THEN** the commit is refused with `Conflict` naming the record and B, and nothing is sent

### Requirement: A refused removal is diagnosed in two reads

When a commit removes several roots of classes that refuse deletion while referenced, the
diagnosis SHALL ask the store two reads, whatever the number of removed roots: one that names the
removed roots still referred to from outside the removed set, and one that reads the referrers of
the first of them in IRI order. The `InUse` it raises SHALL be the one raised before: every
still-referenced root, and the referrers and counts of the first.

#### Scenario: three refused roots
- **GIVEN** `Author` annotated `refuse`, authors A1, A2 and A3, and a `Book` referring to all three
- **WHEN** one transaction removes A1, A2 and A3
- **THEN** the diagnosis asks the store exactly two reads, and `InUse` names A1, A2 and A3, with
  the referrers and counts of A1
