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
- **THEN** the rule does not refuse (the unique key, if declared, decides)

#### Scenario: the question is about the guarded root only
- **GIVEN** a reader built for the write of shelf `s1`
- **WHEN** a rule calls `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** the answer is about references to `s1`, and the call takes no IRI or value that would ask about another

### Requirement: Creating a tenant is closed until the consumer names who may

`POST /{tenant_segment}` SHALL be decided before the handler, from the caller's global roles in the
token and the setting `tenant_creator_roles` alone. A caller whose token carries a role named in
the setting SHALL be allowed; the value `*` SHALL allow any verified caller. With the setting empty,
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
