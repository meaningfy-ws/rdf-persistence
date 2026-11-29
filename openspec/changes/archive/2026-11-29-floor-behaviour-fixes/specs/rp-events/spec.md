## ADDED Requirements

### Requirement: The hub tells who follows a tenant and what they have not taken

`EventHub.followers(tenant)` SHALL return the number of streams subscribed to `tenant` now, and
`EventHub.backlog(tenant)` the number of activities offered to those streams that they have not
taken yet, summed over them; both SHALL be 0 for a tenant no stream follows, SHALL count no other
tenant, and SHALL change nothing. A test SHALL be able to wait on either through the testkit's
`wait_until_async`, reaching the hub as `ServiceKit.hub`, without reading the hub's private state.

#### Scenario: a stream follows
- **GIVEN** a reader's stream on tenant `t` opened and subscribed
- **WHEN** a test reads `kit.hub.followers(t)`
- **THEN** it is 1, and `followers` of another tenant is 0

#### Scenario: the stream leaves
- **GIVEN** the stream of the scenario above
- **WHEN** it has returned its events and left
- **THEN** `followers(t)` is 0

#### Scenario: offered and not taken
- **GIVEN** one follower of `t` whose stream has not read yet
- **WHEN** two activities of `t` are offered
- **THEN** `backlog(t)` is 2, and it is 0 once the stream has taken both

#### Scenario: a closed queue
- **GIVEN** one follower of `t` whose queue holds 2 activities and is full
- **WHEN** a third activity is offered
- **THEN** the follower is closed, and `followers(t)` and `backlog(t)` are 0
