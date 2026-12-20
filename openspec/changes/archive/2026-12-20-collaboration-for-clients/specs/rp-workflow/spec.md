## ADDED Requirements

### Requirement: A caller takes or drops an aggregate in one request

The `assignees` family SHALL serve `POST {member}/assignees/self` and `DELETE {member}/assignees/self`.
They add or remove the caller in the aggregate's assignee set, need no `If-Match`, write nothing
when the set already holds (or lacks) the caller, and are decided by `Collaboration.assign` as
`PUT {member}/assignees` is. Declining the `assignees` family SHALL decline them too (DEC-1).

#### Scenario: take work without reading the set
- **GIVEN** an assignable aggregate whose set holds another principal
- **WHEN** a caller who may be assigned posts to `assignees/self` without `If-Match`
- **THEN** the set holds both principals and the answer is the `PUT`'s answer

#### Scenario: taking twice writes once
- **GIVEN** the caller is already assigned
- **WHEN** it posts to `assignees/self` again
- **THEN** the answer succeeds and no new version is written

#### Scenario: a caller who may not be assigned
- **GIVEN** a caller whose roles do not allow the assignment
- **WHEN** it posts to `assignees/self`
- **THEN** it is refused as the `PUT` refuses it, and nothing is stored

#### Scenario: drop work without reading the set
- **GIVEN** an aggregate assigned to the caller and another principal
- **WHEN** the caller sends `DELETE` to `assignees/self` without `If-Match`
- **THEN** the set holds only the other principal

#### Scenario: a write between the read and the store
- **GIVEN** another write stores a new version of the aggregate after the take has read it
- **WHEN** the take stores its set
- **THEN** it reads the aggregate again, stores the caller added to the new set, and answers success
- **AND** when a second write wins again, the answer is a conflict and nothing of the take is stored

### Requirement: A tenant lists the principals who may be assigned

The service kit SHALL list, for a caller who may read the tenant, each principal that is the
assignee of a grant on the tenant itself and may read the tenant, sorted by principal IRI, each
with the names of the roles of its grants on the tenant, sorted, and the display name the identity
port gives (`rp-identity`). A principal with only aggregate-level grants, or a prohibition of
`read` on the tenant, SHALL NOT be listed. When the identity port is not wired, is unavailable or
does not know the principal, the principal SHALL be listed without a display name. No email SHALL
be part of the list (DEC-2).

#### Scenario: the granted people with their names
- **GIVEN** a tenant granting p1 `reviewer`, p2 `librarian` and `reviewer`, and p3 `reader` on one book only, and an identity port naming p1 "Ada"
- **WHEN** a reader of the tenant lists the assignable principals
- **THEN** the list is p1 with roles `reviewer` and name "Ada", then p2 with roles `librarian`, `reviewer` and no name, and p3 is not in it

#### Scenario: a prohibited reader is not listed
- **GIVEN** p1 granted `reviewer` on the tenant and prohibited `read` there
- **WHEN** the assignable principals are listed
- **THEN** p1 is not in the list

#### Scenario: the identity provider is down
- **GIVEN** an identity port that is unavailable
- **WHEN** the assignable principals are listed
- **THEN** the list is answered, with the same principals and roles and no display name
