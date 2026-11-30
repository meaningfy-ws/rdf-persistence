## MODIFIED Requirements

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

