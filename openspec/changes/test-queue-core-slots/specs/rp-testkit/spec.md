## ADDED Requirements

### Requirement: A container session removes the stacks of dead runs

The testkit's container fixtures SHALL name each session's compose project
`rp-test-<host>-<pid>-<id>`, where `host` identifies the host name and `pid` is the creating
process. Before a session starts its first container, it SHALL remove, with their volumes and
networks, the `rp-test-` projects of the same host whose process is no longer alive, and the
projects named `rp-test-<8 hex>` created more than 6 hours earlier. It SHALL NOT remove a project
of another host or of a live process. A failure to list or remove SHALL be reported on stderr
naming the project, and the session SHALL go on.

#### Scenario: a killed run's stack
- **GIVEN** a stack `rp-test-<host>-<pid>-<id>` of this host whose process was killed
- **WHEN** a container session starts
- **THEN** that stack, its volumes and its networks are removed before the session's own stack starts

#### Scenario: a live run's stack
- **GIVEN** a stack of this host whose process is alive, and a stack of another host
- **WHEN** a container session starts
- **THEN** both stay

#### Scenario: a stack of the earlier naming
- **GIVEN** a stack `rp-test-1a2b3c4d` created 15 hours ago and one created 10 minutes ago
- **WHEN** a container session starts
- **THEN** the first is removed and the second stays

#### Scenario: Docker refuses
- **GIVEN** removing a dead stack fails
- **WHEN** a container session starts
- **THEN** stderr names the stack and the reason, and the session's tests run
