## ADDED Requirements

### Requirement: A container session removes the stacks of dead runs

The testkit's container fixtures SHALL name each session's compose project
`rp-test-<boot>-<ns>-<pid>-<id>`, where `boot` identifies the kernel's boot, `ns` the PID
namespace and `pid` the creating process. Before a session starts its first container, it SHALL
remove, with their containers, volumes and networks, the `rp-test-` projects whose `boot` and
`ns` both equal its own and whose process is no longer alive, and the projects named
`rp-test-<8 hex>` whose oldest container was created more than 6 hours earlier. It SHALL NOT
remove a project of another boot or PID namespace, or of a live process. Each Docker call SHALL
stop after 30 seconds. When Docker is absent, a call times out or fails, the session SHALL report
it on stderr, naming the project where there is one, skip the removal and go on.

#### Scenario: a killed run's stack
- **GIVEN** a stack of this boot and PID namespace whose process was killed
- **WHEN** a container session starts
- **THEN** that stack, its volumes and its networks are removed before the session's own stack starts

#### Scenario: stacks that stay
- **GIVEN** a stack of this boot and namespace whose process is alive, a stack of another PID
  namespace (a container sharing the host's network and Docker socket), and a stack of an earlier boot
- **WHEN** a container session starts
- **THEN** all three stay

#### Scenario: a stack of the earlier naming
- **GIVEN** a stack `rp-test-1a2b3c4d` whose oldest container was created 15 hours ago and one
  created 10 minutes ago
- **WHEN** a container session starts
- **THEN** the first is removed and the second stays

#### Scenario: Docker absent or refusing
- **GIVEN** no `docker` on the path, or removing a dead stack fails or takes more than 30 seconds
- **WHEN** a container session starts
- **THEN** stderr names the stack (or the stacks) and the reason, and the session's tests run
