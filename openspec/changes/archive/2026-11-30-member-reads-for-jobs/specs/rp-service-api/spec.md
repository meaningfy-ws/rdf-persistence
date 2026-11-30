## ADDED Requirements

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
