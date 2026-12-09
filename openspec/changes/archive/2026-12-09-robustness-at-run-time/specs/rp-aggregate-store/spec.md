## ADDED Requirements

### Requirement: An HTTP adapter tries a connection again

An HTTP adapter of the toolkit (the SPARQL store, the identity provider, the JWKS client) built
without a transport of the caller's SHALL try to open a connection up to `max_attempts` times in
all before it raises its unavailable error, and SHALL NOT send again a request that reached the
server. It SHALL keep the proxies the environment names; a request that goes through a proxy MAY
go without the retry. An adapter built with a transport SHALL use that transport as given.

#### Scenario: an environment proxy is kept
- **GIVEN** `HTTPS_PROXY` set and an HTTP adapter built with no transport
- **WHEN** its client is made
- **THEN** a request to an `https` address goes through the proxy

#### Scenario: the attempts follow the setting
- **GIVEN** an HTTP adapter built with no transport and `max_attempts` 3
- **WHEN** its client is made
- **THEN** its transport retries a failed connection 2 times

#### Scenario: a store that stays unreachable
- **GIVEN** a store adapter with no transport, `max_attempts` 2, whose address refuses connections
- **WHEN** a query is sent
- **THEN** the store's unavailable error is raised

#### Scenario: a request that reached the server is not sent again
- **GIVEN** an HTTP adapter built with a transport that times out reading the answer
- **WHEN** a request is sent
- **THEN** the unavailable error is raised and the transport was called once
