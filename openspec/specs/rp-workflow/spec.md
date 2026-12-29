# rp-workflow Specification

## Purpose
Review workflows defined in files: the state of an aggregate is owned by the toolkit, changes only
by a transition a role on the edge permits, and every move leaves a record.

## Requirements

### Requirement: A workflow is defined in a file and validated

The toolkit SHALL load a workflow definition from a YAML file naming its states, its initial
state and its transitions, each transition with a source state, a target state, the roles
allowed to make it and whether a comment is required. The file SHALL be validated against a model
generated from the metamodel; a definition whose initial state or a transition names an undefined
state, or whose transition names a role the role definitions do not define or names no role,
or that lists a state twice, or whose identifier the toolkit cannot turn into state IRIs (it is
not an absolute IRI, holds a character an IRI may not, or ends with a slash or a hash), or that
shares its identifier or its name with another workflow, or that cannot be read as YAML, SHALL
be refused when loaded, before any request is served, naming the file and the element.

#### Scenario: a review workflow
- **GIVEN** a file with states `draft`, `in_review`, `accepted`, initial `draft`, and a transition
  `draft` to `in_review` for `librarian`
- **WHEN** the service starts with it
- **THEN** the workflow is available to the classes that name it

#### Scenario: an undefined state
- **WHEN** a file has a transition to `archived`, a state it does not list
- **THEN** loading is refused and names the transition

### Requirement: The toolkit owns the current state of an aggregate under a workflow

An aggregate class whose schema names a workflow SHALL carry a current state (`adms:status`), set
to the workflow's initial state when the aggregate is first stored and readable like any slot. A
state is identified by an IRI: the workflow's IRI, a slash and the state's name. It is meant as
a concept of the scheme the workflow's IRI names; the toolkit stores the IRI and no statement
about it. A plain write that changes the state SHALL be refused and change nothing; only a
transition changes it. A plain write SHALL NOT change the state by changing the class either:
an aggregate of a class under a workflow SHALL keep a class under that workflow, an aggregate
that takes such a class SHALL hold no state, and a write that types an aggregate with classes
under two workflows SHALL be refused. An aggregate stored before its class named the workflow
SHALL have no state until its first transition, which SHALL start from the initial state. An
aggregate of a class under no workflow is not the toolkit's to guard: what it states with
`adms:status` is the application's.

#### Scenario: a write that hides the class
- **GIVEN** a stored book in `accepted`
- **WHEN** a session replaces the book with triples that name no class, or a class under no workflow
- **THEN** the replace is refused and the book stays an accepted book

#### Scenario: a new book starts in draft
- **WHEN** a session stores a new book whose class follows the review workflow
- **THEN** reading the book gives the state `draft` (the IRI `<review workflow IRI>/draft`)

#### Scenario: a plain write cannot skip review
- **GIVEN** a stored book in `draft`
- **WHEN** a session replaces the book with the state `accepted`
- **THEN** the replace is refused and the book stays in `draft`

### Requirement: Only defined and permitted transitions happen

`collaboration.transition(iri, to, if_version, comment)` SHALL move the aggregate to `to` only if
the workflow defines a transition from its current state to `to`, the session's principal holds
one of that transition's roles on the tenant or the aggregate, or as a role of its token that
the role definitions define at system level, a comment that is not blank is given when the
transition requires one, no Prohibition of `modify` applies to the principal on the aggregate
or the tenant, no Prohibition of `annotate` applies when a comment is given, and the aggregate
still has the version token `if_version` the caller read. Otherwise it SHALL be refused, with
the reason, and nothing SHALL change. A transition asked at a version token that is no longer
the aggregate's SHALL be refused as a conflict by a caller who may read the aggregate and is not prohibited,
whatever the workflow, the roles or the comment would say. A blank comment
is no comment.

#### Scenario: an allowed transition
- **GIVEN** a book in `draft` and a principal granted `librarian`
- **WHEN** it moves the book to `in_review`
- **THEN** the book's state is `in_review`

#### Scenario: an undefined transition
- **GIVEN** a book in `draft`
- **WHEN** a `librarian` moves it to `accepted` and no transition `draft` to `accepted` exists
- **THEN** the transition is refused and the book stays in `draft`

#### Scenario: a role not on the transition
- **GIVEN** a book in `draft` and a principal granted only `reader`
- **WHEN** it moves the book to `in_review`
- **THEN** the transition is refused and the book stays in `draft`

#### Scenario: a required comment is missing
- **GIVEN** a transition `in_review` to `draft` that requires a comment
- **WHEN** a `librarian` makes it without a comment
- **THEN** the transition is refused

### Requirement: Every transition is recorded as provenance

Every transition SHALL be recorded, in the same update as the state change, as a `Transition`
activity (a `prov:Activity`) in the tenant's provenance graph, naming the aggregate, the source and
target states, the principal, the time and the comment if any. A collaboration SHALL list an
aggregate's transitions oldest first. A plain write of the aggregate SHALL leave its transition
records unchanged. A listed transition SHALL be an activity that used the aggregate and generated a
version of it, and SHALL carry only the generations and invalidations of that aggregate; a record
of a consumer's subclass SHALL be returned as a `Transition`. Deleting the aggregate SHALL keep them
in the provenance graph; no collaboration call SHALL return the transitions of an aggregate that is
no longer stored, while a session, which checks no access, MAY read every activity of the
provenance graph with `activities`.

#### Scenario: the history of a book
- **GIVEN** a book moved from `draft` to `in_review` by p1 with comment "ready", then to
  `accepted` by p2
- **WHEN** a session lists the book's transitions
- **THEN** it gets two records in that order, with agents p1 and p2, their times and the comment

#### Scenario: the history outlives the book
- **GIVEN** a book with two transitions
- **WHEN** the book is deleted
- **THEN** the provenance graph still holds the two transition activities, and its comments are gone

### Requirement: An assignable workflow gives its aggregates assignees

A workflow file MAY say `assignable: true` (absent: false), and an edge MAY say
`clears_assignees: true` (absent: false). A file whose edge clears the assignees of a workflow
that is not assignable SHALL be refused when loaded, naming the file and the edge. An aggregate
under an assignable workflow SHALL hold zero or more assignees (`rp:assignedTo`, the IRIs of
principals), readable like any slot; a new aggregate SHALL hold none. The toolkit SHALL own them as
it owns the state: a plain write that adds, removes or changes an assignee SHALL be refused and
change nothing; a replace that names no assignee SHALL keep the stored ones; an add that names one
SHALL be refused. Under a workflow that is not assignable, a plain write that adds an assignee
SHALL be refused; assignees stored while the workflow was assignable SHALL be kept and readable
until an assignment to the empty set or a release removes them.

#### Scenario: a new book has no assignee
- **GIVEN** the review workflow with `assignable: true`
- **WHEN** a session stores a new book
- **THEN** reading the book gives no assignee

#### Scenario: a plain write cannot reassign
- **GIVEN** a book assigned to p1
- **WHEN** a session replaces the book naming p2 as its assignee
- **THEN** the replace is refused and the book is still assigned to p1

#### Scenario: a replace that omits the assignees keeps them
- **GIVEN** a book assigned to p1
- **WHEN** a session replaces the book's title with triples that name no assignee
- **THEN** the title changes and the book is still assigned to p1

#### Scenario: a clearing edge on a workflow that is not assignable
- **WHEN** a workflow file without `assignable: true` has an edge with `clears_assignees: true`
- **THEN** loading is refused and names the edge

### Requirement: Whoever may modify an aggregate sets its assignees; a mover takes it for itself

`collaboration.assign(iri, principals, if_version)` SHALL replace the assignees of `iri` with the
set `principals` (an empty set unassigns everyone) and return the new version, only if: the
aggregate is under a workflow that is assignable, or under a workflow and `principals` is
empty; the caller may read it and
no Prohibition of `modify` applies to the caller on the aggregate or the tenant; it still has the
version token `if_version` the caller read (checked next, a conflict that hides every refusal
below, as for a transition); and either the caller may `modify` the aggregate, a role that holds only
for its assignees included, or the set differs
from the stored one only by the caller itself and either removes it or the caller holds a role
on an edge leaving the aggregate's current state. Otherwise it SHALL be refused, with the
reason, and nothing SHALL change. A set equal to the stored one SHALL change nothing, record
nothing and return the version held.

#### Scenario: an editor assigns two people
- **GIVEN** a book in `draft` and a caller who may modify it
- **WHEN** it assigns the book to p1 and p2
- **THEN** reading the book gives the assignees p1 and p2

#### Scenario: a reviewer takes the work
- **GIVEN** a book in `in_review`, an edge from `in_review` to `accepted` for `reviewer`, and a
  caller granted `reviewer` that may read and annotate but not modify
- **WHEN** it adds itself to the book's assignees, and later removes itself
- **THEN** the book is assigned to it, and then no longer

#### Scenario: an assignee drops finished work
- **GIVEN** a book in `accepted`, from which no edge leaves, assigned to a reviewer without `modify`
- **WHEN** the reviewer removes itself from the book's assignees
- **THEN** the book is no longer assigned to it

#### Scenario: a reviewer cannot assign someone else
- **GIVEN** the same reviewer
- **WHEN** it assigns the book to p2
- **THEN** the assignment is refused and the assignees are unchanged

#### Scenario: an assignee whose role lets it modify assigns someone else
- **GIVEN** a role that allows `modify` and holds only for assignees, and p1 and p2 who both hold it
- **WHEN** p1, an assignee of the book, adds p2 to its assignees and later removes p2
- **THEN** both changes are stored, while the same change by a holder who is not assigned is refused

#### Scenario: a reader without a role on the edges
- **GIVEN** a caller granted only `reader`
- **WHEN** it adds itself to the book's assignees
- **THEN** the assignment is refused

#### Scenario: a stale version
- **GIVEN** a book whose version changed after the caller read it
- **WHEN** the caller assigns it at the version it read
- **THEN** the assignment is refused as a conflict and nothing changes

#### Scenario: a workflow that is not assignable
- **WHEN** a caller who may modify a book under a workflow without `assignable: true` assigns it
  to p1
- **THEN** the assignment is refused and nothing changes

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

### Requirement: An edge may clear the assignees

A transition along an edge with `clears_assignees: true` SHALL remove every assignee of the
aggregate in the same update that changes its state, and its `Transition` record SHALL name the
principals it released. Any other transition SHALL leave the assignees unchanged.

#### Scenario: acceptance releases the reviewer
- **GIVEN** a book in `in_review` assigned to p1, and an edge to `accepted` with
  `clears_assignees: true`
- **WHEN** a reviewer moves the book to `accepted`
- **THEN** the book has no assignee, and its last transition names p1 as released

### Requirement: Every assignment change is recorded as provenance

Every assignment that changes the assignees SHALL be recorded, in the same update as the change,
as an `Assignment` activity (a `prov:Activity`) in the tenant's provenance graph, naming the
aggregate, the principals added, the principals removed, the agent and the time.
`collaboration.assignments(iri)` SHALL list them oldest first to a caller who may read `iri`, as
`transitions` lists moves; they SHALL be kept when the aggregate is deleted, and no collaboration
call SHALL return them for an aggregate no longer stored.

#### Scenario: the history of an assignment
- **GIVEN** a book assigned to p1 by e1, then to p1 and p2 by e2
- **WHEN** a session lists the book's assignments
- **THEN** it gets two records in that order: e1 added p1; e2 added p2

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

### Requirement: A service takes workflows already loaded

`ServiceKit` and `install_service` SHALL accept as `workflows` either the paths of the workflow
files or a `Workflows` the consumer built. A given `Workflows` SHALL be checked against the
service's schema and role definitions, and SHALL then be `kit.workflows`, the same object. The
check SHALL raise `InvalidWorkflow`, before the service is built, when a workflow names a role the
service's role definitions lack, or when a class of the schema, by name or by class IRI, follows
another workflow, or none, than the given `Workflows` says; the message SHALL name the role or the
class. `service_view` SHALL
be importable from `rdf_persistence`.

#### Scenario: a rule and the kit share one Workflows
- **GIVEN** a `Workflows` built from the service's workflow files over `service_view(schema)`, and a write rule that holds its workflow for a class
- **WHEN** the service is built with that `Workflows`
- **THEN** `kit.workflows` is that object, and the rule refuses a write by the state the kit's transitions set

#### Scenario: a Workflows over another schema
- **GIVEN** a `Workflows` built over a schema in which a class of the service's schema follows no workflow
- **WHEN** the service is built with it
- **THEN** it raises `InvalidWorkflow` naming the class

#### Scenario: a Workflows with a role the service lacks
- **GIVEN** a `Workflows` built with role definitions that define a role the service's definitions lack, and a transition permitted to that role
- **WHEN** the service is built with it
- **THEN** it raises `InvalidWorkflow` naming the role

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
