## MODIFIED Requirements

### Requirement: An assignee may read the aggregate

Every principal that an assignment adds SHALL be one who may `read` the aggregate by the tenant's
stored grants and prohibitions (a tenant grant, a grant on the aggregate, no Prohibition of
`read`); a token role of another principal SHALL NOT count, since the toolkit cannot see it,
while a caller that adds itself is checked with its own token roles. An
assignment that adds any other principal SHALL be refused, naming it, and nothing SHALL change.
A principal already assigned SHALL NOT be checked again by an assignment that keeps it. A
principal that reads only through a token role and took the work itself SHALL be released by the
next release, which counts no token role.

#### Scenario: an outsider
- **GIVEN** p9 with no grant in the library
- **WHEN** an editor assigns a book to p1 and p9
- **THEN** the assignment is refused, names p9, and the assignees are unchanged

#### Scenario: a reader through a token role only
- **GIVEN** g1, who reads the library only through a system role of its token, and holds no grant
- **WHEN** an editor assigns a book to g1
- **THEN** the assignment is refused and names g1

#### Scenario: a token-role reader who took the work is released
- **GIVEN** a book assigned to g1, who reads it only through a role of its token
- **WHEN** the assignees of the tenant are released
- **THEN** the book has no assignee, and its last assignment released g1

#### Scenario: a kept principal is not checked again
- **GIVEN** a book assigned to p1, who may no longer read it, and p2 who may
- **WHEN** an editor assigns the book to p1 and p2
- **THEN** the book is assigned to p1 and p2, and the assignment added p2 only

### Requirement: Losing read access releases an assignment

After the grants of a tenant are replaced through `ServiceKit.set_grants` (which the toolkit's
grants route calls), and after a start-up that applied a migration's `grant_roles` to the system
database (then for every active tenant not set aside, once the tenants are migrated), the toolkit
SHALL remove, from each aggregate of the tenant under a workflow, assignable or no longer, every
assignee who may no longer read it by the tenant's grants, and SHALL record each such change as an
`Assignment` whose agent is the caller who replaced the grants, or the toolkit at start-up. The
release SHALL follow the grant change and SHALL NOT undo it when it fails. A root that loses a
race SHALL be tried once more; a root that still conflicts, whose key another aggregate claims, that
a write guard, a validator (`InvalidBody` or a validation error) or a rule refuses, that holds an
IRI the policy refuses, or whose stored data cannot be decoded, SHALL be logged naming it and SHALL NOT stop the release of the others; a root deleted
meanwhile SHALL be skipped. Any other failure SHALL stop the release of the tenant and SHALL be
logged once at ERROR with its traceback, the grants kept. The release SHALL consider every
assignment of a root under a workflow in the tenant, so a release a failure interrupted is
completed by the next grant change. Assignees of a root under no workflow are the application's and
SHALL NOT be touched. A tenant that is not `active` SHALL be left as it is. `Tenancy.set_grants`
called directly SHALL release nothing. The release SHALL be reachable only through `ServiceKit`:
no collaboration call SHALL take an access record to release by.

#### Scenario: a member leaves
- **GIVEN** a book assigned to p1 and p2, and p1 reads the library only through its tenant grant
- **WHEN** an administrator replaces the grants without p1's
- **THEN** the book is assigned to p2 only, and its last assignment, by the administrator, removed p1

#### Scenario: access kept another way
- **GIVEN** a book assigned to p1, who holds a tenant grant and a grant on the book
- **WHEN** an administrator removes p1's tenant grant only
- **THEN** the book is still assigned to p1

#### Scenario: a member removed by the application's own code
- **GIVEN** a book assigned to p1 and p2
- **WHEN** the application replaces the grants without p1's through `ServiceKit.set_grants`
- **THEN** the book is assigned to p2 only

#### Scenario: a role dropped by a migration
- **GIVEN** a book assigned to p1, who reads the library only through the role `guest`
- **WHEN** the service starts with a migration whose `grant_roles` drops `guest`
- **THEN** the book has no assignee, and its last assignment, by the toolkit, released p1

#### Scenario: a root that keeps conflicting
- **GIVEN** books b1 and b2 assigned to p1, who lost read access, and b1 changed by another writer
  at each of two tries
- **WHEN** the release runs
- **THEN** b2 is released, b1 is kept, and one warning names b1

#### Scenario: the store goes away during the release
- **GIVEN** a tenant whose database is gone
- **WHEN** an administrator replaces the grants
- **THEN** the grants are replaced, one ERROR record carries the traceback, and no warning per
  root is written

#### Scenario: a workflow no longer assignable
- **GIVEN** a book assigned to p1 while its workflow was assignable, and the workflow is no longer
- **WHEN** p1 loses read access
- **THEN** the book has no assignee

### Requirement: A person's queue is one listing

The generic listing of a type under an assignable workflow SHALL filter on the assignees:
`?assigned_to=<principal IRI>` SHALL return the aggregates that the principal is one of the
assignees of, and only those the caller may read, in the page and in the total.

#### Scenario: my work
- **GIVEN** book b1 assigned to p1 and p2, b2 assigned to p2, b3 assigned to no one
- **WHEN** a caller lists books with `assigned_to=<p2>`
- **THEN** the page holds b1 and b2, and the total is 2

#### Scenario: someone's work the caller may partly read
- **GIVEN** books b1 and b2 assigned to p2, and a caller who may read b2 but not b1
- **WHEN** the caller lists books with `assigned_to=<p2>`
- **THEN** the page holds b2 only, and the total is 1
