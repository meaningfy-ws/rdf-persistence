## MODIFIED Requirements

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

## ADDED Requirements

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
