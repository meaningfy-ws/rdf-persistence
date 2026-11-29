## MODIFIED Requirements

### Requirement: The toolkit's own work is traced

The toolkit SHALL open an INTERNAL span named `rp.<area>.<action>` around each commit that sends a
request, each migration run, database and applied migration, the start-up sweep, each live-tenant
sweep, each relay round and each tenant database in it, each message-bus handler and observer
call, and each release of a tenant's assignees. Span names SHALL NOT contain identifiers;
identifiers SHALL be attributes. The span of a release of assignees SHALL be named
`rp.assignees.release`, SHALL carry `rp.tenant.id`, and SHALL end with status ERROR and
`error.type` when the release stops on a failure or leaves any aggregate unreleased.

#### Scenario: one request, one trace
- **GIVEN** an application with a tracer provider and an observer of `Activity`
- **WHEN** a book is committed
- **THEN** the commit span, its store spans and the observer's span share one trace

#### Scenario: a relay round
- **GIVEN** two active tenants with pending activities
- **WHEN** the relay runs one round
- **THEN** one `rp.relay.round` span holds one `rp.relay.database` span per tenant, each naming its tenant in `rp.tenant.id`

#### Scenario: a release that leaves an aggregate
- **GIVEN** an application with a tracer provider, and a book whose release a validator refuses
- **WHEN** an administrator replaces the grants so that its assignee loses read access
- **THEN** one `rp.assignees.release` span names the tenant in `rp.tenant.id`, has status ERROR, and its `error.type` ends in `InvalidBody`

#### Scenario: a release that leaves nothing
- **GIVEN** an application with a tracer provider
- **WHEN** a release of assignees releases every assignee it should
- **THEN** its `rp.assignees.release` span has no ERROR status
