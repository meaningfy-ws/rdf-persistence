## MODIFIED Requirements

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
