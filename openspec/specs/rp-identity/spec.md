# rp-identity Specification

## Purpose
Authentication and accounts: every request carries a valid token, and accounts are administered through the identity port.

## Requirements

### Requirement: Every request carries a valid token

The service kit SHALL accept a request only with a bearer token whose signature, issuer, audience
and expiry check against the provider's published keys (cached), whatever flow obtained it, and
SHALL answer 401 with a problem response otherwise. The toolkit SHALL offer no login endpoint.

#### Scenario: an expired token
- **WHEN** a request carries a token that expired a minute ago
- **THEN** the answer is 401 and no handler runs

#### Scenario: a service account
- **WHEN** a program sends a JWT access token obtained with the private-key JWT flow
- **THEN** the request is accepted like any other valid token

### Requirement: Accounts are administered through the identity port

The identity port SHALL find an account by exact email, list accounts, disable and re-enable an
account, grant and remove a global role, and read the display names of accounts by their ids in
one call; the Zitadel adapter SHALL implement exactly these. A display name SHALL be the name the
provider keeps for display (a person's display name, a machine account's name), never the login
name or the email; an id the provider does not know SHALL be left out of the answer. A kit built
without an identity SHALL raise `IdentityNotWired` for the read, as for the other operations; the
toolkit's thread and assignable reads SHALL answer without names instead (`rp-discussion`,
`rp-workflow`).

#### Scenario: disable an account
- **WHEN** a service account is disabled through the port
- **THEN** the provider refuses its next token request

#### Scenario: display names in one call
- **GIVEN** a person whose display name is "Ada Lovelace" and whose login name is her email, a machine account named "importer", and an id the provider does not know
- **WHEN** the display names of the three ids are read through the port
- **THEN** the answer is "Ada Lovelace" and "importer" for the first two, the third is absent, and the port was called once

### Requirement: The token verifier follows the provider's signing algorithm

The token verifier SHALL accept every asymmetric signing algorithm the deployment allows, by
default RS256, RS384, RS512, PS256, PS384, PS512, ES256, ES384, ES512 and EdDSA, and SHALL verify a
token only with a key bound to the token's algorithm. It SHALL refuse to be built when the allowed
algorithms are empty, name `none` or any HMAC (HS*) algorithm, or name an algorithm its verification
library does not implement. It SHALL tolerate a configurable clock skew, by default 30 seconds, on
the token's expiry and not-before times. It SHALL NOT use a key to verify when the key's `use` is
present and not `sig`, or its `key_ops` is present and lacks `verify`: such a key is as unknown as
one that is not published. An answer that holds no key set or cannot be read, a discovered key set
address that is no URL, or a key set with no key left to verify with, leaves the identity provider
unavailable.

#### Scenario: the provider rotates to another asymmetric key type
- **GIVEN** a deployment with the default allowed algorithms
- **WHEN** a request carries a valid token signed with ES384
- **THEN** the request is accepted

#### Scenario: a key published without its algorithm
- **GIVEN** the provider publishes an RSA key that names no algorithm
- **WHEN** a request carries a valid token signed with that key and PS256
- **THEN** the request is accepted

#### Scenario: a token whose algorithm is not its key's
- **GIVEN** the provider publishes an RSA key that names RS256
- **WHEN** a request carries a token with that key's id and the algorithm PS256
- **THEN** the answer is 401 and no handler runs

#### Scenario: a token whose key is published for encryption
- **GIVEN** the provider publishes an RSA key with `use` set to `enc`, beside a signing key
- **WHEN** a request carries a token with the encryption key's id
- **THEN** the answer is 401 and no handler runs

#### Scenario: a key set whose only key is for encryption
- **GIVEN** the provider publishes a key set whose only key has `use` set to `enc`
- **WHEN** a request carries a token with that key's id
- **THEN** the identity provider is unavailable and no handler runs

#### Scenario: an answer without a key set
- **GIVEN** the provider answers the request for its key set with a JSON object that has no `keys`
- **WHEN** a request carries a token
- **THEN** the identity provider is unavailable and no handler runs

#### Scenario: a key set nested too deeply, or at an address that is no URL
- **GIVEN** a provider whose key set is 100000 nested arrays, or whose discovery document gives `https://idp.test:abc/keys` as the key set's address
- **WHEN** a request carries a token
- **THEN** the identity provider is unavailable and no handler runs

#### Scenario: a shared-secret algorithm in the configuration
- **GIVEN** a deployment that lists HS512 among its allowed algorithms
- **WHEN** the service is built
- **THEN** building fails, naming HS512

#### Scenario: an algorithm the library does not implement yet
- **GIVEN** a deployment that lists ML-DSA-65, which the verification library does not implement
- **WHEN** the service is built
- **THEN** building fails, naming ML-DSA-65; once a toolkit release pins a library version that implements it, the same configuration builds

#### Scenario: a small clock skew
- **GIVEN** the default clock skew
- **WHEN** a request carries a token that expired 10 seconds ago by the service's clock
- **THEN** the request is accepted, and a token that expired a minute ago is refused with 401

### Requirement: A kit may be built without an identity

`ServiceKit` and `install_service` SHALL accept no `identity`. A kit built without one SHALL serve
every toolkit route and commit units of work as before, and its `kit.identity` SHALL be a
`NoIdentity`, importable from `rdf_persistence`, whose every operation raises `IdentityNotWired`
naming the operation. A route of the service that lets `IdentityNotWired` escape SHALL answer 500
with the `internal-error` problem.

#### Scenario: a worker kit commits as a member
- **GIVEN** a kit built without an identity, and a member of a tenant
- **WHEN** a unit of work commits a new aggregate in the tenant as that member
- **THEN** the commit succeeds and the aggregate is stored

#### Scenario: an identity operation on a kit without one
- **GIVEN** a kit built without an identity
- **WHEN** a consumer calls `kit.identity.list_accounts()`
- **THEN** it raises `IdentityNotWired`, whose message names `list_accounts`

#### Scenario: the fault reaches a route
- **GIVEN** a service installed without an identity and a consumer route that lists accounts
- **WHEN** the route is called
- **THEN** the answer is 500 with the `internal-error` problem
