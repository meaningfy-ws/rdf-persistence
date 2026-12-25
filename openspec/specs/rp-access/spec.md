# rp-access Specification

## Purpose
Who may do what: access decided per tenant and per aggregate, tenants without a grant kept hidden, commenting and tenant deletion as acts of their own, and application data decided by global roles.

## Requirements

### Requirement: Access is decided per tenant and per aggregate

Before every handler, the access check SHALL decide the route's action for the caller from: global
roles in the token that the rules allow, Prohibitions, the caller's Permissions on the tenant and on
the aggregate's scope (`graph_iri(root)`), and the role definitions. Denial SHALL win, and anything
not permitted SHALL be denied.

#### Scenario: a reader may not modify
- **WHEN** a principal granted `reader` in a library sends a modify on one of its books
- **THEN** the answer is 403 and the book is unchanged

#### Scenario: a permission on one aggregate only
- **WHEN** a principal holds a Permission to modify one book and no tenant grant beyond `reader`
- **THEN** it may modify that book and no other

### Requirement: Tenants without a grant stay hidden

The check SHALL answer 404 to a caller with no tenant grant, no permission on the requested
aggregate and no global role the rules allow, and to any caller of a tenant that is not `active`.

#### Scenario: an outsider
- **WHEN** a principal with no grant in a library reads one of its books
- **THEN** the answer is 404

#### Scenario: a tenant being deleted
- **WHEN** a librarian reads a book of a library whose access record is `deleting`
- **THEN** the answer is 404

### Requirement: Deleting a tenant is an administrative act

`DELETE /{tenant_segment}/{t}` SHALL require the `administer` action on the tenant. Deleting an
aggregate of the tenant SHALL keep requiring `delete`. A role that holds `delete` without
`administer` SHALL be able to delete the tenant's aggregates and SHALL NOT be able to delete the
tenant.

#### Scenario: a member deletes an aggregate
- **GIVEN** a caller whose tenant role permits `[read, modify, delete]` and not `administer`
- **WHEN** it deletes an aggregate of the tenant with a current `If-Match`
- **THEN** the answer is 204 and the aggregate is gone

#### Scenario: a member tries to delete the tenant
- **GIVEN** the same caller
- **WHEN** it calls `DELETE` on the tenant
- **THEN** the answer is 403, and the tenant, its database and its bucket remain

#### Scenario: a Prohibition of delete no longer guards the tenant
- **GIVEN** a caller who holds `administer` and a Prohibition of `delete` on the tenant
- **WHEN** it calls `DELETE` on the tenant with a current `If-Match`
- **THEN** the tenant is deleted; a Prohibition of `administer` is what stops it

#### Scenario: an owner deletes the tenant
- **GIVEN** a caller whose tenant role permits `administer`
- **WHEN** it calls `DELETE` on the tenant with a current `If-Match`
- **THEN** the tenant is deleted as before

### Requirement: Commenting is its own action

The access model SHALL include the action `annotate` (`odrl:annotate`), granted and prohibited
like the other actions, through role definitions or direct permissions. `annotate` SHALL NOT imply
`modify`, and `modify` SHALL NOT imply `annotate`. Role definitions that do not name `annotate`
SHALL keep their meaning.

#### Scenario: a reviewer role
- **GIVEN** a role definition `reviewer` at tenant level with actions `read` and `annotate`
- **WHEN** a principal granted `reviewer` comments on a book and then sends a modify on it
- **THEN** the comment is stored and the modify is refused

### Requirement: Application data is decided by global roles

The access check for application data SHALL decide an action from the caller's global roles in the
token that the rules allow and the role definitions at level `system` alone. Any permitted
action SHALL imply `read`. Anything not permitted SHALL be denied with `Forbidden`, never with
`NotFound`; tenant grants and prohibitions SHALL never be read for an action on application data.
A role at level `system` permits its actions in every tenant as well: there is no role level for
application data alone.

#### Scenario: a global role permits
- **GIVEN** role definitions where the global role `app-editor` permits `[read, modify]` at level `system`
- **WHEN** a caller whose token carries `app-editor` modifies an application aggregate
- **THEN** the change is allowed

#### Scenario: a tenant owner is not an application editor
- **GIVEN** a caller with the `owner` role on a tenant and no global role
- **WHEN** it modifies an application aggregate
- **THEN** the check answers `Forbidden` and nothing is written

### Requirement: The role definitions file is read as UTF-8 and refused whole when it cannot be

`load_role_definitions` SHALL read the role definitions file as UTF-8 whatever the host's locale.
A file that cannot be read, holds bytes that are not UTF-8, is not YAML, is nested too deeply, gives
a key twice in one entry, or is not a list of valid definitions SHALL be refused with
`InvalidRoleDefinition` naming the file, never with another exception.

#### Scenario: a non-ASCII role
- **GIVEN** a UTF-8 roles file defining the role `rédacteur`, read on a host whose locale encoding is
  not UTF-8
- **WHEN** it is loaded
- **THEN** the definition's role is `rédacteur`

#### Scenario: bytes that are not UTF-8
- **GIVEN** a roles file holding the byte `0xff`
- **WHEN** it is loaded
- **THEN** it is refused with `InvalidRoleDefinition` naming the file

#### Scenario: a key given twice
- **GIVEN** a roles file whose entry gives `role` twice
- **WHEN** it is loaded
- **THEN** it is refused with `InvalidRoleDefinition` naming the file

### Requirement: Start-up reports grants that name undefined roles

Once the shared databases are migrated, start-up SHALL log a warning for each tenant whose grants
name a role that the role definitions do not define at the grant's level, naming the tenant and
the roles, and for each tenant where no grant gives the `administer` action. It SHALL NOT stop
start-up, also when the report cannot read the store or a record does not decode.

#### Scenario: a stale grant
- **GIVEN** a tenant whose grants name `reader`, which the role definitions no longer define
- **WHEN** the service starts
- **THEN** a warning names the tenant and `reader`, and the service serves requests

#### Scenario: a tenant nobody administers
- **GIVEN** a tenant whose grants give no one the `administer` action
- **WHEN** the service starts
- **THEN** a warning names the tenant

### Requirement: A caller learns the roles it holds on an aggregate

`Collaboration.roles_held(iri)` SHALL return the role names the caller holds on the aggregate
`iri` by the same rule the comment audience and the workflow transitions use: its role grants in
scope and its token roles defined at system level. A caller who may not read `iri` SHALL be
refused as reading the thread is. Every generic read that sends `Allowed-Actions` SHALL send
`Held-Roles`, the same names sorted and comma-separated, empty when none is held. A role
definition whose name holds a comma SHALL be refused when the roles file is loaded, so the
header is never ambiguous.

#### Scenario: a role name with a comma
- **WHEN** a roles file defines a role named `a,b`
- **THEN** loading it is refused, naming the entry and the role

#### Scenario: roles held decide the audience
- **GIVEN** a caller and a comment on an aggregate with audience `R`
- **WHEN** the caller asks for its roles held on that aggregate
- **THEN** the comment is in the caller's thread exactly when `R` and those roles share a name

#### Scenario: the header
- **GIVEN** a caller granted `editor` on the tenant and `reader` on one book
- **WHEN** the caller reads that book
- **THEN** the response carries `Held-Roles: editor,reader`

### Requirement: A write rule learns of hidden aggregates only what refers to its own root

A consumer rule's reader SHALL keep every answer that takes a value (`find`, `classes_of`,
`aggregate`) blind to the aggregates the writer may not read. The one answer about hidden aggregates
SHALL be whether an aggregate of a class and slot the rule names refers to the root the rule
guards; the writer SHALL NOT be able to choose the IRI or value it is asked about, and no IRI,
number, class or slot of a hidden aggregate SHALL be given to the rule.

#### Scenario: a value probe stays blind
- **GIVEN** a stored `Book` with isbn `v` that the writer may not read, and a rule for `Book` that refuses when `reader.find(Book, isbn=new.isbn)` is not empty
- **WHEN** the writer creates a `Book` with isbn `v`
- **THEN** the rule does not refuse (the unique key, if declared, decides). A tenant-wide unique key that refuses the write reveals that some hidden aggregate holds `v`, never which one

#### Scenario: the question is about the guarded root only
- **GIVEN** a reader built for the write of shelf `s1`
- **WHEN** a rule calls `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** the answer is about references to `s1`, and the call takes no IRI or value that would ask about another

### Requirement: Creating a tenant is closed until the consumer names who may

`POST /{tenant_segment}` SHALL be decided before the handler, from the caller's global roles in the
token, the setting `tenant_creator_roles` and, for a caller whose token names a service agent, the
agent's ceiling in the policy file alone. A caller whose token carries a role named in
the setting SHALL be allowed; the value `*` SHALL allow any verified caller. A caller acting through
a service agent SHALL be allowed only when its user is allowed and the policy lists `modify` in the
agent's ceiling; an agent the policy does not name SHALL be refused. With the setting empty,
its default, every creation SHALL be refused. A refusal SHALL be 403 with no detail, and nothing
SHALL be created: no database, no bucket, no access record. An unverified caller SHALL get 401 as
on every route. Tenant grants, Prohibitions and the role definitions SHALL NOT be read for this
decision. The consumer's root validators SHALL run only after the caller is allowed. The service
kit SHALL offer the same check to a consumer's own route that creates a tenant, such as a restore.

#### Scenario: nobody creates a tenant by default
- **GIVEN** a service whose settings leave `tenant_creator_roles` empty
- **WHEN** a verified caller with any global roles creates a library
- **THEN** the answer is 403, and no database, bucket or access record exists for it

#### Scenario: a caller with a creator role
- **GIVEN** `tenant_creator_roles` is `[founder]`
- **WHEN** a caller whose token carries `founder` creates a library
- **THEN** the library is created and the caller holds the creator role in it

#### Scenario: a caller without a creator role
- **GIVEN** `tenant_creator_roles` is `[founder]`
- **WHEN** a caller whose token carries only `app-editor` creates a library
- **THEN** the answer is 403 and nothing is created

#### Scenario: creation opened on purpose
- **GIVEN** `tenant_creator_roles` is `[*]`
- **WHEN** a verified caller with no global role creates a library
- **THEN** the library is created

#### Scenario: a restore route uses the same rule
- **GIVEN** `tenant_creator_roles` is `[founder]` and a consumer route that checks the caller with the kit's tenant-creation check before `restore_tenant`
- **WHEN** a caller without `founder` calls that route
- **THEN** the check refuses with `Forbidden` and `restore_tenant` is not called

#### Scenario: an agent the policy does not name cannot create a tenant
- **GIVEN** `tenant_creator_roles` is `[founder]`, and a token carrying `founder` whose agent the policy does not name
- **WHEN** the agent creates a library
- **THEN** the answer is 403 and nothing is created

#### Scenario: an agent whose ceiling lacks modify cannot create a tenant
- **GIVEN** `tenant_creator_roles` is `[founder]`, and an agent whose ceiling lists `read` only, acting for a caller whose token carries `founder`
- **WHEN** the agent creates a library
- **THEN** the answer is 403 and nothing is created

#### Scenario: an agent whose ceiling lists modify may create a tenant
- **GIVEN** `tenant_creator_roles` is `[founder]`, and an agent whose ceiling lists `modify`, acting for a caller whose token carries `founder`
- **WHEN** the agent creates a library
- **THEN** the library is created

### Requirement: Access is checked below every surface

One policy object SHALL make every access decision, for the REST gate and for a session opened for
a caller. A session opened for a caller SHALL refuse a read naming an aggregate the caller may not
read, SHALL leave out of every listing, before paging, the aggregates a Prohibition of `read`
hides, and SHALL refuse a commit, before anything is written, unless the caller may `modify` the
tenant for each root it creates, `modify` each root it replaces and `delete` each root it removes.
A part a removal cascades to needs no grant of its own, but SHALL still be refused where an explicit
Prohibition of `delete` covers it, the refusal naming no hidden IRI. A listing, or a lookup by
text, SHALL be refused to a caller who may not read the tenant. Refusals SHALL follow the order of "Access is decided per
tenant and per aggregate" (`NotFound` for what the caller cannot see, `Forbidden` otherwise). A
message-bus handler and a unit of work SHALL work through the caller's checked session. A session
opened without a caller SHALL be system reach, named so in its documentation and its trace. The
toolkit's own verbs (comment, move, assign) SHALL decide with their own rule on the same policy
before they write. Observers of a stored activity SHALL run with today's reach, never checked as
the caller whose commit they observe.

#### Scenario: a handler acting for a reader cannot create
- **GIVEN** a principal granted `reader` in a library, and a message-bus handler run for it
- **WHEN** the handler adds a book through its unit of work
- **THEN** the commit is refused with `Forbidden` and no book is stored

#### Scenario: a listing through a checked session
- **GIVEN** an editor of a library with a Prohibition of `read` on book b1, and books b1, b2, b3
- **WHEN** a session opened for the editor lists the books, one per page
- **THEN** the pages hold b2 and b3 only, and the total is 2

#### Scenario: a cascade under a Prohibition
- **GIVEN** an editor with a Prohibition of `delete` on comment c1, a dependent record of book b1
- **WHEN** a session opened for the editor removes b1
- **THEN** the commit is refused with `Forbidden`, and b1 and c1 remain

#### Scenario: a reviewer still comments
- **GIVEN** a principal granted a tenant role with actions `read` and `annotate`
- **WHEN** it comments on a book through a session opened for it
- **THEN** the comment is stored, and a modify of the book through the same session is refused

#### Scenario: a command an observer queues runs checked
- **GIVEN** a principal granted `read` and `annotate`, and an observer of its comments that queues a
  command with `Work.send`
- **WHEN** the principal comments on a book
- **THEN** the queued command runs through the principal's checked session, outside the observer's
  trusted block

#### Scenario: system reach
- **GIVEN** a session opened with no caller
- **WHEN** it reads a book under a Prohibition of `read` for the principal it acts for
- **THEN** the book is read, and the session's trace names its reach `system`

### Requirement: One policy file holds the roles and the agents

The role definitions file SHALL be read as the policy file. A file holding a list SHALL mean the
role definitions alone, as before. A file holding a mapping SHALL accept the keys `roles` (role
definitions) and `agents` (each an agent IRI with the actions it may take for a user) and nothing
else. A role definition MAY carry `relation: assignee`; such a role SHALL NOT permit `read`. A
file that breaks these rules SHALL be refused whole with `InvalidRoleDefinition` naming the file.

#### Scenario: today's file
- **GIVEN** a roles file holding a list of role definitions
- **WHEN** the service starts with it
- **THEN** every role keeps its meaning and no agent may act for a user

#### Scenario: a relation role that reads
- **WHEN** a policy file defines a role with `relation: assignee` and the action `read`
- **THEN** it is refused with `InvalidRoleDefinition` naming the file and the role

### Requirement: A service agent acts with at most its user's rights

A caller whose token names an agent in its `act` claim SHALL be allowed an action only when the
user named by the token's subject is allowed it and the policy's entry for the agent lists it (any
listed action implying `read`). An agent the policy does not name SHALL be refused with
`Forbidden`. What the user cannot see SHALL stay `NotFound`. A malformed `act` claim, or one naming
a chain of agents, SHALL be refused as an invalid token.

#### Scenario: an agent limited to reading
- **GIVEN** an editor of a library, and an agent whose policy entry lists `read`
- **WHEN** the agent, acting for the editor, reads a book and then replaces it
- **THEN** the read succeeds and the replace is refused with `Forbidden`

#### Scenario: an agent the policy does not name
- **WHEN** an agent absent from the policy, acting for an editor, reads a book
- **THEN** the read is refused with `Forbidden`

#### Scenario: never more than the user
- **GIVEN** an agent whose entry lists `read` and `modify`, acting for a principal granted `reader`
- **WHEN** it replaces a book
- **THEN** the replace is refused with `Forbidden`

### Requirement: A role may hold only for the aggregate's assignees

A role definition with `relation: assignee` SHALL count for a caller on an aggregate only while the
caller is one of that aggregate's assignees, for every action it permits, for the roles a workflow
edge names and for the roles held a read reports.

#### Scenario: only the assignee approves
- **GIVEN** a tenant role `reviewer` with `relation: assignee`, granted to principals p1 and p2, and
  a workflow edge to `approved` naming `reviewer`
- **WHEN** p1, assigned to book b1, and p2, not assigned, each move b1 to `approved`
- **THEN** p1's move succeeds and p2's is refused with `Forbidden`

#### Scenario: roles held name the condition
- **GIVEN** the same role, and p2 not assigned to b1
- **WHEN** p2 reads b1
- **THEN** `Held-Roles` does not name `reviewer`

### Requirement: Protected slots are declared in the policy file

A deployment's policy file SHALL declare a protected slot by class and slot, with the roles that
may read it and the roles that may modify it; a slot no rule names SHALL be decided by aggregate
access alone. The kit SHALL refuse to start with a rule on an unknown class or slot, on the
identifier, on a unique-key slot, or naming an undefined role.

#### Scenario: a rule on a unique-key slot
- **GIVEN** a policy file protecting the book's `isbn`, a slot of its unique key
- **WHEN** the kit is installed
- **THEN** it refuses to start, naming the class and the slot

### Requirement: Protected slots are hidden from callers without access

A session opened for a caller SHALL leave out of every aggregate it returns the triples of a slot
the caller may not read, and the owned parts reached only through it, for every surface and every
format (plain JSON, JSON-LD, Turtle, full listings, summaries, lookup, members, referrers). The
aggregate decision SHALL run first: a slot rule never changes a 404 or a 403 the aggregate gives.

#### Scenario: a reader cannot see a protected slot
- **GIVEN** the toy library protects the book's `published` so only a cataloguer reads it, and a stored book with `published` set
- **WHEN** a reader gets the book as JSON, as JSON-LD and as Turtle, through REST and through a checked session
- **THEN** no representation holds the slot or its value, and a cataloguer's representation holds it

#### Scenario: a hidden slot takes its owned parts with it
- **GIVEN** the chapter's `notes` are readable only by a librarian, and a chapter of a stored book holds a note
- **WHEN** a reader gets the book as Turtle
- **THEN** neither the link to the note nor any statement about the note is present

#### Scenario: a filter would reveal a protected value
- **GIVEN** the same protected `published`
- **WHEN** a reader lists books filtered on, or sorted by, `published`
- **THEN** the request is refused as a bad query and reveals no value

#### Scenario: a membership rule on a protected slot
- **GIVEN** the same protected `published`
- **WHEN** any caller writes a reference collection whose membership rule filters on `published`
- **THEN** the write is refused as an invalid body

#### Scenario: a referrer through a protected slot
- **GIVEN** a book that refers to another through a slot the reader may not read
- **WHEN** the reader asks for the other book's referrers
- **THEN** that referrer is not listed

### Requirement: Writes keep hidden slots and refuse changes to frozen ones

On a replace, a session opened for a caller SHALL decide access to the aggregate first, SHALL keep
the stored values of the slots the caller may not read, and SHALL refuse a body that names such a
slot or drops a stored part holding one. A commit SHALL be refused, writing nothing,
when it adds, changes or removes a slot the caller may not modify, whatever surface or handler made
it.

#### Scenario: a replace without the hidden slot keeps it
- **GIVEN** a caller who may modify the book but may not read `published`, and a stored book with
  `published` set
- **WHEN** the caller replaces the book with a body without `published`
- **THEN** the write succeeds and the stored `published` is unchanged

#### Scenario: a caller without access changes a protected slot
- **GIVEN** the same cataloguer
- **WHEN** the cataloguer replaces the book with a new value in `published`
- **THEN** the write is refused and the stored book is unchanged

#### Scenario: a handler drops a hidden slot
- **GIVEN** a message-bus handler running for a caller who may not read the chapter's `notes`
- **WHEN** it replaces the book without the notes and without completing the body first
- **THEN** the commit is refused and nothing is written

### Requirement: Accepted disclosures are stated

The version (ETag) of an aggregate SHALL be the same for every caller, so a change to a hidden slot
changes the version a reader sees; refusing a filter, a sort or a field on a protected slot SHALL
reveal that the slot exists and never its value. Both SHALL be stated in the access documentation.

#### Scenario: the same version for every reader
- **GIVEN** a stored book with `published` set
- **WHEN** a reader and a cataloguer get it
- **THEN** both receive the same ETag
