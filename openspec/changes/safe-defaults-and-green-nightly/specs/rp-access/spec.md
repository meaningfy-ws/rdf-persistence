## ADDED Requirements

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
